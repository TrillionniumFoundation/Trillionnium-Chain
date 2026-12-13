#!/usr/bin/env python3
"""Observe ordinary test ELF files and provider inputs without executing the files.

File hashes and readelf bind this build's ordinary test files. They are not a
kernel trace of the later test process or independent remote attestation.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

import cpq1_metadata_current_v1 as migration
import check_cpq1_shards_v4 as common
import run_cpq1_shard_v4 as shard

SELF = "scripts/ci/observe_cpq1_interop_binaries_v4.py"
SCHEMA = "trnm-cpq1-ordinary-test-binary-observation-v4"
TARGETS = ("pq_openssl_native", "pq_root_v3_native")
MAX_BINARY = 512 * 1024 * 1024
require = migration.require

def identity(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns, info.st_ctime_ns, info.st_nlink)

def descriptor_hash(fd, size):
    h = hashlib.sha256()
    offset = 0
    while offset < size:
        block = os.pread(fd, min(1024 * 1024, size - offset), offset)
        require(block, "file shortened while hashing")
        h.update(block); offset += len(block)
    require(not os.pread(fd, 1, offset), "file grew while hashing")
    return h.hexdigest()

def ordinary_hash(path):
    require(path.is_absolute() and path == path.resolve(strict=True), "ordinary input path alias")
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 < before.st_size <= MAX_BINARY,
                "input must be a bounded ordinary single-link file")
        digest = descriptor_hash(fd, before.st_size)
        require(identity(before) == identity(os.fstat(fd)) == identity(path.lstat()), "file changed during observation")
        return {"path": str(path), "bytes": before.st_size, "sha256": digest}
    finally:
        os.close(fd)

def compile_artifacts(log, root, target):
    messages = [migration.strict_json(line) for line in log.decode().splitlines() if line.startswith("{")]
    rows = [m for m in messages if m.get("reason") == "compiler-artifact" and m.get("target", {}).get("name") in TARGETS and m.get("executable")]
    require(len(rows) == 2 and {m["target"]["name"] for m in rows} == set(TARGETS), "two unique compiled targets required")
    result = {}
    for row in rows:
        name = row["target"]["name"]
        require(row["target"].get("kind") == ["test"] and row.get("profile", {}).get("test") is True,
                "compiler artifact is not an integration test")
        require(row.get("manifest_path") == str(root / "trillionnium/crates/trnm-crypto-primitives/Cargo.toml")
                and row["target"].get("src_path") == str(root / ("trillionnium/crates/trnm-crypto-primitives/tests/" + name + ".rs")),
                "compiler target belongs to another source package")
        path = Path(row["executable"])
        require(path.is_absolute() and path.is_relative_to(target) and path != target
                and ".." not in path.parts, "test binary is outside this explicit Cargo target")
        result[name] = str(path)
    return result

def elf_header(raw, arch):
    require(len(raw) >= 64 and raw[:6] == b"\x7fELF\x02\x01" and raw[6] == 1,
            "ordinary test executable must be ELF64 little-endian")
    kind, machine = int.from_bytes(raw[16:18], "little"), int.from_bytes(raw[18:20], "little")
    require(kind in (2, 3) and machine == {"X64": 62, "ARM64": 183}[arch], "ELF type/machine differs from runner")
    return {"class_bits": 64, "endianness": "little", "e_type": kind, "e_machine": machine}

def needed_libraries(raw):
    names = re.findall(r"\(NEEDED\).*?\[([^\]\r\n]+)\]", raw.decode("utf-8"))
    require(not any(re.fullmatch(r"lib(?:ssl|crypto)\.so(?:\..*)?", Path(name).name) for name in names),
            "dynamic libssl/libcrypto dependency found")
    return names

def observe_binary(path, name, output, arch):
    require(path == path.resolve(strict=True), "test binary path alias")
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_mode & 0o111
                and 0 < before.st_size <= MAX_BINARY, "test binary must be a bounded ordinary executable")
        prefix = os.pread(fd, 64, 0)
        header = elf_header(prefix, arch)
        digest = descriptor_hash(fd, before.st_size)
        observations = []
        dynamic = None
        for option, suffix in (("-h", "elf-header"), ("-d", "dynamic")):
            stdout, stderr = output / (name + "." + suffix + ".stdout"), output / (name + "." + suffix + ".stderr")
            argv = ["readelf", option, "/proc/self/fd/" + str(fd)]
            with stdout.open("xb") as so, stderr.open("xb") as se:
                result = subprocess.run(argv, stdout=so, stderr=se, pass_fds=(fd,), check=False, timeout=30)
            row = {"argv": argv, "exit_code": result.returncode}
            for key, file in (("stdout", stdout), ("stderr", stderr)):
                contents = common.read_artifact(output, file.name, 1024 * 1024)
                row[key] = {"path": file.name, "bytes": len(contents), "sha256": migration.sha(contents)}
                if key == "stdout" and option == "-d":
                    dynamic = contents
            observations.append(row)
            require(result.returncode == 0, "readelf observation failed; original output retained")
        require(identity(before) == identity(os.fstat(fd)) == identity(path.lstat())
                and digest == descriptor_hash(fd, before.st_size), "test binary changed during readelf observation")
        return {"target": name, "path": str(path), "bytes": before.st_size, "sha256": digest,
                "elf": header, "elf_prefix_hex": prefix.hex(), "needed_libraries": needed_libraries(dynamic), "readelf": observations,
                "same_open_file_object_observed": True}
    finally:
        os.close(fd)

def command_argv(root, evidence, stage, commit, kind, candidate, base, runner):
    require(stage in ("before-tests", "after-tests"), "unknown binary observation stage")
    argv = ["python3", "-B", SELF, "--root", str(root), "--evidence", str(evidence),
            "--stage", stage, "--expected-commit", commit, "--kind", kind,
            "--candidate", candidate, "--runner", runner]
    if kind == "prospective-merge":
        argv += ["--base", base]
    return argv

def observe(args):
    root = args.root.absolute()
    source = migration.GitSnapshot(root)
    migration.check_execution_identity(source.commit, source.parents, args.expected_commit, args.kind, args.candidate, args.base)
    for module, path in ((sys.modules[__name__], SELF), (migration, migration.SELF), (common, common.SELF), (shard, shard.SELF)):
        migration.checked_loaded(module, source, path)
    profile, raw = migration.load_profile(root)
    require(source.read(migration.PROFILE) == raw, "profile is not actual Git input")
    shard.validate_environment(args.runner, os.environ)
    require(sys.platform == "linux", "ELF observation is a Linux-only declared lane")
    evidence = args.evidence.absolute()
    target = Path(os.environ["CARGO_TARGET_DIR"])
    require(evidence == evidence.resolve(strict=True) and not evidence.is_relative_to(root.resolve())
            and target.is_absolute() and target == target.resolve(strict=True)
            and not target.is_relative_to(root.resolve()), "evidence/target must be canonical and external")
    receipt = common.json_artifact(evidence, "commands/compile-two-integration-targets.json")
    log = common.read_artifact(evidence, "commands/compile-two-integration-targets.log", common.MAX_LOG)
    provider_meta = common.json_artifact(evidence, "provider/pq-provider/provider.json")
    provider = common.validate_provider(provider_meta, profile)
    require(provider == {key: os.environ[key] for key in shard.PROVIDER_ENV}, "observer uses another provider environment")
    argv = next(r["argv"] for r in profile["separate_interop"]["commands"] if r["label"] == "compile-two-integration-targets")
    common.validate_receipt(receipt, log, "compile-two-integration-targets", argv, source.commit, source.tree,
                            args.runner, os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"], provider,
                            source_kind=args.kind, candidate=args.candidate, base=args.base)
    require(receipt["cwd"] == str(root) and receipt["environment"]["CARGO_TARGET_DIR"] == str(target), "compiled target owner differs")
    binaries = compile_artifacts(log, root, target)
    parent = evidence / "binary-observations"
    if not parent.exists():
        parent.mkdir()
    require(parent == parent.resolve(strict=True), "binary observation parent alias")
    output = parent / args.stage
    output.mkdir(exist_ok=False)
    report = {"schema": SCHEMA, "status": "RUNNING", "stage": args.stage,
              "source_commit": source.commit, "source_tree": source.tree, "source_kind": args.kind,
              "candidate_commit": args.candidate, "base_commit": args.base if args.kind == "prospective-merge" else None,
              "runner": args.runner, "runner_arch": os.environ["RUNNER_ARCH"],
              "run_id": os.environ["GITHUB_RUN_ID"], "run_attempt": os.environ["GITHUB_RUN_ATTEMPT"],
              "cargo_target_dir": str(target), "profile_sha256": migration.sha(raw),
              "compile_log_sha256": migration.sha(log), "provider_environment": provider,
              "provider_inputs": [], "binaries": [], "test_binaries_executed_by_observer": False,
              "kernel_test_process_executable_proved": False, "independent_binary_attestation": False,
              "qualification": dict(migration.QUALIFICATION)}
    result_path = output / "report.json"
    with result_path.open("x") as stream:
        json.dump(report, stream, sort_keys=True, indent=2)
    try:
        for item in provider_meta["native_backend_inputs"]:
            actual = ordinary_hash(Path(item["path"]))
            require(actual == item, "actual provider file changed since preparation")
            report["provider_inputs"].append(actual)
        for name in TARGETS:
            report["binaries"].append(observe_binary(Path(binaries[name]), name, output, os.environ["RUNNER_ARCH"]))
            result_path.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
        require(migration.read_regular(root, migration.PROFILE) == raw == source.read(migration.PROFILE), "profile changed")
        migration.checked_loaded(sys.modules[__name__], source, SELF)
        source.unchanged()
        report["status"] = "BINARY_FILES_OBSERVED"
    except Exception as error:
        report.update(status="REFUSE", reason=str(error), error_type=type(error).__name__)
        raise
    finally:
        result_path.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    return report

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--stage", choices=("before-tests", "after-tests"), required=True)
    parser.add_argument("--expected-commit", required=True)
    parser.add_argument("--kind", choices=("head", "prospective-merge"), required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--base")
    parser.add_argument("--runner", choices=tuple(migration.RUNNERS), required=True)
    args = parser.parse_args()
    try:
        value = observe(args)
    except Exception as error:
        print(json.dumps({"schema": SCHEMA, "result": "REFUSE", "reason": str(error), "qualification": migration.QUALIFICATION}), file=sys.stderr)
        return 1
    print(json.dumps(value, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
