"""Verify frozen qualification bytes; this does not rerun native qualification."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import tarfile


def need(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def file_identity(path):
    path = Path(path)
    need(path.is_absolute() and path.resolve() == path, "noncanonical or linked file")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= 512 << 20,
         "one bounded regular file required")
    def state(value):
        return tuple(getattr(value, field) for field in (
            "st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns"))
    count = 0
    digest = hashlib.sha256()
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), "rb") as stream:
        need(state(os.fstat(stream.fileno())) == state(before), "file changed before read")
        while raw := stream.read(1 << 20):
            count += len(raw)
            digest.update(raw)
        need(state(os.fstat(stream.fileno())) == state(before), "file changed during read")
    need(state(path.lstat()) == state(before), "file changed after read")
    return {"bytes": count, "sha256": digest.hexdigest()}


def read_json(path):
    file_identity(path)
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def verify(package, repository=None):
    package = Path(package).resolve(strict=True)
    manifest = read_json(package / "manifest.json")
    need(manifest["schema"] == "trnm.executor-schedule.qualification-package.v1", "package schema differs")
    expected = {"manifest.json", "observations.tar.gz", *manifest["sidecars"]}
    need({p.name for p in package.iterdir()} == expected, "package file roster differs")
    for name, pin in manifest["sidecars"].items():
        need("/" not in name and file_identity(package / name) == pin, "sidecar identity differs: " + name)
    archive = package / "observations.tar.gz"
    need(file_identity(archive) == manifest["compressed_archive"], "compressed evidence identity differs")
    with archive.open("rb") as stream:
        header = stream.read(10)
    need(header[:4] == b"\x1f\x8b\x08\x00" and header[4:8] == bytes(4), "noncanonical gzip header")
    count, digest = 0, hashlib.sha256()
    with gzip.open(archive, "rb") as stream:
        while raw := stream.read(1 << 20):
            count += len(raw)
            need(count <= 512 << 20, "uncompressed evidence exceeds bound")
            digest.update(raw)
    need({"bytes": count, "sha256": digest.hexdigest()} == manifest["uncompressed_tar"],
         "uncompressed evidence identity differs")
    wanted = {
        "evidence/executor-qualification-r1/report.json",
        "evidence/bench-retained-report-guard-r1/report.json",
        "evidence/bench-retained-report-guard-r1/stderr.raw",
        "runtime-jobs/final-qualification/status.json",
    }
    observed, captures = [], {}
    with tarfile.open(archive, "r:gz") as bundle:
        for member in bundle:
            name = member.name
            need(PurePosixPath(name).as_posix() == name and not name.startswith("/")
                 and ".." not in name.split("/") and member.isfile(), "unsafe evidence member")
            need(name not in observed and name in manifest["members"], "unexpected or duplicate evidence member")
            need(member.mode == 0o644 and member.uid == member.gid == member.mtime == 0
                 and member.uname == member.gname == "" and not member.pax_headers, "noncanonical tar metadata")
            pin = manifest["members"][name]
            need(member.size == pin["bytes"], "evidence extent differs: " + name)
            digest, size, pieces = hashlib.sha256(), 0, []
            with bundle.extractfile(member) as stream:
                while raw := stream.read(1 << 20):
                    size += len(raw)
                    digest.update(raw)
                    if name in wanted:
                        need(size <= 2 << 20, "qualification metadata exceeds bound")
                        pieces.append(raw)
            need({"bytes": size, "sha256": digest.hexdigest()} ==
                 {key: pin[key] for key in ("bytes", "sha256")}, "evidence bytes differ: " + name)
            if name in wanted:
                captures[name] = b"".join(pieces)
            observed.append(name)
    need(observed == sorted(manifest["members"]), "complete ordered evidence roster required")
    source = read_json(package / "source-map.json")
    summary = read_json(package / "summary.json")
    report = json.loads(captures["evidence/executor-qualification-r1/report.json"])
    need(identity(captures["evidence/executor-qualification-r1/report.json"]) == summary["qualification_report"],
         "final qualification report differs")
    need(report["status"] == "PASS_STATIC_ABI_WITH_EXPLICIT_READER_HIGH_WATER_REPAIR"
         and report["source_before"] == report["source_after"] == source["publication"],
         "recorded qualification source interval differs")
    need(len(report["commands"]) == 38 and all(row["passed"] for row in report["commands"])
         and report["loader_controls"]["count"] == 18, "complete successful command roster required")
    need(report["ordinary_executor"]["default"]["passed_tests"] == 262
         and report["ordinary_executor"]["selected"]["passed_tests"] == 265
         and report["ordinary_bench"]["passed_tests"] == 15, "ordinary execution counts differ")
    need(report["native_corpus"]["cases"] == 5319 and report["cpp_cases"] == 47
         and report["classifications"] == {"EXACT_ORIGINAL_RESULT": 5074,
              "EXPLICIT_READER_HIGH_WATER_REPAIR": 181,
              "ORIGINAL_PANIC_NATIVE_TYPED_VERSION_REFUSAL": 27}, "differential counts differ")
    need(not any(report[key] for key in ("whole_executor_crate_native", "whole_chain_native", "production_activation")),
         "scope exceeds the recorded qualification")
    status = json.loads(captures["runtime-jobs/final-qualification/status.json"])
    need(status["state"] == "succeeded" and status["exit_code"] == 0
         and status["output_complete"] and status["output_durable"], "authoritative final job did not complete")
    guard = json.loads(captures["evidence/bench-retained-report-guard-r1/report.json"])
    need(guard["returncode"] == 101 and guard["refused_original_executor_source_extent"]
         and b"profile report source extent" in captures["evidence/bench-retained-report-guard-r1/stderr.raw"],
         "actual retained formatter refusal missing")
    if repository is not None:
        repository = Path(repository).resolve(strict=True)
        for name, pin in source["publication"]["sources"].items():
            need(file_identity(repository / name) == pin, "current source differs: " + name)
            mode = format(stat.S_IMODE((repository / name).lstat().st_mode), "04o")
            need(mode == source["publication"]["source_modes"][name], "current source mode differs: " + name)
        for name, pin in source["publication"]["outputs"].items():
            need(file_identity(repository / name) == pin, "current native publication differs: " + name)
    return {"status": "VERIFIED_RECORDED_EVIDENCE", "members": len(observed),
            "current_sources_match": repository is not None, "native_execution_reperformed": False,
            "whole_chain_native": False, "production_activation": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(Path(__file__).parent, args.repository), sort_keys=True))
