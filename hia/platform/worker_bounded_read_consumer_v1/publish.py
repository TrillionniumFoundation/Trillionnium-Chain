"""Bind and publish the exact HIA bounded reader for the ordinary Worker."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import stat
import subprocess
import sys
import traceback

ROOT = Path(__file__).resolve().parents[3]
PREFIX = "hia/platform/worker_bounded_read_consumer_v1/"
EXACT = "hia/platform/worker_bounded_read_exact_v1/"
CRATE = "trillionnium/crates/trnm-worker-agent/"
LOADER = CRATE + "build_worker_bounded_read.rs"
CALLER = CRATE + "src/command_runtime_exec.rs"
NATIVE = CRATE + "native/"
MANIFEST = NATIVE + "worker_bounded_read_exact_selfhost.manifest"
HEX = NATIVE + "worker_bounded_read_exact_selfhost.hex"
OUTPUTS = (MANIFEST, HEX)
ARCHIVE = {"bytes": 27300, "sha256": "e83ba5d137e7200c0154771fe8d305cc6157bd9ab5257530279dc3d7a4a02bfb"}
COMPILER = {"bytes": 673903, "sha256": "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"}
RUST_COMMIT = "59807616e1fa2540724bfbac14d7976d7e4a3860"
SOURCES = (
    "AGENTS.md",
    "config/portability-inventory-v1.json",
    "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md",
    "hia/components.json",
    "hia/platform/worker_bounded_read_consumer_v1/CONTRACT.md",
    "hia/platform/worker_bounded_read_consumer_v1/__init__.py",
    "hia/platform/worker_bounded_read_consumer_v1/publish.py",
    "hia/platform/worker_bounded_read_consumer_v1/qualify.py",
    "hia/platform/worker_bounded_read_exact_v1/CONTRACT.md",
    "hia/platform/worker_bounded_read_exact_v1/__init__.py",
    "hia/platform/worker_bounded_read_exact_v1/adapter.rs",
    "hia/platform/worker_bounded_read_exact_v1/fixtures/Cargo.toml.in",
    "hia/platform/worker_bounded_read_exact_v1/fixtures/allocation.rs",
    "hia/platform/worker_bounded_read_exact_v1/fixtures/build.rs",
    "hia/platform/worker_bounded_read_exact_v1/fixtures/observations.c",
    "hia/platform/worker_bounded_read_exact_v1/fixtures/original.rs",
    "hia/platform/worker_bounded_read_exact_v1/fixtures/tests.rs",
    "hia/platform/worker_bounded_read_exact_v1/linux_x64.S",
    "hia/platform/worker_bounded_read_exact_v1/native_build.py",
    "hia/platform/worker_bounded_read_exact_v1/qualify.py",
    "hia/platform/worker_bounded_read_exact_v1/step.hepta",
    "hia/tests/test_worker_bounded_read_consumer.py",
    "hia/tests/test_worker_bounded_read_exact_source.py",
    "hia/toolchain.lock.json",
    "hia/tools/toolchain.py",
    "rust-toolchain.toml",
    "scripts/project-preflight.sh",
    "trillionnium/Cargo.lock",
    "trillionnium/Cargo.toml",
    "trillionnium/crates/trnm-worker-agent/Cargo.toml",
    "trillionnium/crates/trnm-worker-agent/build.rs",
    "trillionnium/crates/trnm-worker-agent/build_worker_bounded_read.rs",
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_bounded_read_hia.rs",
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_bounded_read_tests.rs",
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs",
    "trillionnium/crates/trnm-worker-agent/src/main.rs",
)
SOURCE_MODES = {name: (0o755 if name == "scripts/project-preflight.sh" else 0o644) for name in SOURCES}
PHYSICAL = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_gid",
            "st_size", "st_mtime_ns", "st_ctime_ns")

def require(value, message):
    if not value:
        raise ValueError("bounded File qualification: " + message)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()

def read(path, maximum=32 << 20):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path, "canonical unaliased source")
    before = path.lstat()
    state = tuple(getattr(before, key) for key in PHYSICAL)
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and before.st_size <= maximum, "bounded single regular file")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), "rb") as stream:
        require(tuple(getattr(os.fstat(stream.fileno()), k) for k in PHYSICAL) == state,
                "file changed before read")
        raw = stream.read(maximum + 1)
        require(len(raw) == before.st_size
                and tuple(getattr(os.fstat(stream.fileno()), k) for k in PHYSICAL) == state,
                "file changed during read")
    require(tuple(getattr(path.lstat(), k) for k in PHYSICAL) == state, "file path changed during read")
    return raw, {**identity(raw), "mode": stat.S_IMODE(before.st_mode), "physical": list(state)}

def git(root, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1",
               GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    result = subprocess.run(["git", "--no-replace-objects", "--no-lazy-fetch",
                             "-C", str(root), *args], capture_output=True, env=env, timeout=120)
    require(result.returncode == 0 and not result.stderr, "actual Git observation: " + repr(args))
    return result.stdout

def loader_roster(raw):
    matches = re.findall(rb"\bconst\s+SOURCES\s*:\s*&\[&str\]\s*=\s*&\[(.*?)\];", raw, re.S)
    require(len(matches) == 1, "one literal loader source roster")
    text = matches[0].decode()
    require(re.fullmatch(r'(?:\s*"[a-zA-Z0-9_./-]+"\s*,)*\s*', text) is not None,
            "literal loader source names")
    names = tuple(re.findall(r'"([^"]+)"', text))
    require(names == SOURCES and len(names) == 36 and not set(names).intersection(OUTPUTS),
            "exact sorted 36-source loader")
    return names

def unchanged(root, head, before, include_outputs=False):
    require(capture(root, head, include_outputs) == before, "source and Git physical interval changed")

def inspect_archive(raw):
    require(identity(raw) == ARCHIVE and raw.startswith(b"!<arch>\n"), "qualified complete archive")
    return ARCHIVE.copy()

def manifest_bytes(sources, archive):
    require(tuple(sources) == SOURCES, "exact manifest source order")
    observed = inspect_archive(archive)
    rows = ["trnm-worker-bounded-read-selfhost-v1", "compiler " + COMPILER["sha256"],
            f"archive {observed['bytes']} {observed['sha256']}"]
    for name, value in sources.items():
        require(set(value) == {"bytes", "sha256"} and type(value["bytes"]) is int
                and 0 <= value["bytes"] <= 32 << 20
                and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]) is not None,
                "bounded source identity")
        rows.append(f"source {value['bytes']} {value['sha256']} {name}")
    return ("\n".join(rows) + "\n").encode()

def verify_existing(root, head):
    before = capture(root, head, True)
    sources = {name: {key: before["sources"][name][key] for key in ("bytes", "sha256")} for name in SOURCES}
    raw = read(Path(root) / HEX)[0]
    require(len(raw) == ARCHIVE["bytes"] * 2 and re.fullmatch(rb"[0-9a-f]+", raw) is not None,
            "canonical lowercase archive hex")
    archive = bytes.fromhex(raw.decode("ascii"))
    require(read(Path(root) / MANIFEST)[0] == manifest_bytes(sources, archive),
            "current source-bound manifest")
    unchanged(root, head, before, True)
    return {"source": before, "archive": inspect_archive(archive),
            "outputs": {name: identity(read(Path(root) / name)[0]) for name in OUTPUTS}}

def capture(root, head, include_outputs=False):
    root = Path(root)
    require(root.is_absolute() and root.resolve(strict=True) == root and root == ROOT,
            "actual current qualifier root")
    require(Path(__file__).resolve(strict=True) == root / PREFIX / "publish.py"
            and re.fullmatch(r"[0-9a-f]{40}", head) is not None, "real qualifier path and full commit")
    require(git(root, "rev-parse", "--show-toplevel").decode().strip() == str(root)
            and git(root, "rev-parse", "HEAD^{commit}").decode().strip() == head
            and git(root, "status", "--porcelain=v1", "--untracked-files=all") == b"",
            "actual clean committed source required")
    names = tuple(sorted(SOURCES + (OUTPUTS if include_outputs else ())))
    entries = {}
    for item in git(root, "ls-tree", "-z", "--full-tree", head, "--", *names).split(b"\0"):
        if item:
            meta, name = item.split(b"\t", 1)
            entries[name.decode()] = meta.decode().split()
    require(set(entries) == set(names), "complete committed source roster")
    rows = {}
    for name in names:
        raw, row = read(root / name)
        oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        mode = SOURCE_MODES.get(name, 0o644)
        git_mode = "100755" if mode == 0o755 else "100644"
        require(entries[name] == [git_mode, "blob", oid] and row["mode"] == mode,
                "current source bytes or mode differ: " + name)
        rows[name] = row
    loader_roster(read(root / LOADER)[0])
    return {"head": head, "tree": git(root, "rev-parse", "HEAD^{tree}").decode().strip(),
            "index": identity(git(root, "ls-files", "--stage", "-z")),
            "flags": identity(git(root, "ls-files", "-v", "-z")), "sources": rows}

def build(root, head, compiler, rust_bin, output):
    root, compiler, rust_bin, output = map(Path, (root, compiler, rust_bin, output))
    require(output.is_absolute() and output.resolve(strict=False) == output
            and output.parent.resolve(strict=True) == output.parent
            and not output.exists() and not output.is_relative_to(root), "fresh external output")
    before = capture(root, head)
    require(platform.system() == "Linux" and platform.machine() == "x86_64", "native Linux x86-64")
    compiler_before = read(compiler)[1]
    require({key: compiler_before[key] for key in ("bytes", "sha256")} == COMPILER, "pinned native compiler")
    output.mkdir(mode=0o700)
    report = {"schema": "trnm.worker-bounded-read-consumer.publication.v1", "status": "FAIL",
              "head": head, "source_before": before, "commands": [],
              "ordinary_worker_selected": False, "whole_worker_qualified": False,
              "production_activation": False, "installed": False}
    def save():
        (output / "report.json").write_bytes(encoded(report))
    def command(label, args, timeout):
        result = subprocess.run(list(map(str, args)), cwd=root, capture_output=True, timeout=timeout)
        row = {"name": label, "argv": list(map(str, args)), "timeout_seconds": timeout,
               "returncode": result.returncode}
        for stream in ("stdout", "stderr"):
            raw = getattr(result, stream)
            path = output / (label + "." + stream + ".raw")
            with path.open("xb") as handle:
                handle.write(raw)
            row[stream] = {"path": str(path), **identity(raw)}
        report["commands"].append(row)
        save()
        require(result.returncode == 0, "command failed; original streams retained: " + label)
    try:
        command("preflight", ["bash", "scripts/project-preflight.sh"], 120)
        command("actual-native-qualification", [
            sys.executable, "-I", "-B", root / EXACT / "qualify.py", "--root", root, "--head", head,
            "--compiler", compiler, "--rust-bin", rust_bin, "--output", output / "qualification"], 3600)
        path = output / "qualification/report.json"
        raw = read(path)[0]
        qualification = json.loads(raw)
        require(qualification["status"] == "PASS_COMMITTED_NATIVE_BOUNDED_FILE_ORIGINAL_IO"
                and qualification["head"] == head and qualification["tests_run"] == 13
                and qualification["failures"] == 0 and qualification["skipped"] == 0
                and qualification["source_controls"] == 15
                and qualification["source_before"] == qualification["source_after"],
                "actual thirteen-method qualification on this source")
        for name, value in qualification["source_before"]["sources"].items():
            require(before["sources"][name] == value, "qualification source interval differs: " + name)
        archive_path = output / "qualification/native/libtrnm_worker_bounded_read_exact.a"
        archive = read(archive_path)[0]
        inspect_archive(archive)
        sources = {name: {key: before["sources"][name][key] for key in ("bytes", "sha256")} for name in SOURCES}
        candidates = {MANIFEST: manifest_bytes(sources, archive), HEX: archive.hex().encode("ascii")}
        publication = output / "publication"
        publication.mkdir(mode=0o700)
        for name, content in candidates.items():
            path = publication / Path(name).name
            with path.open("xb") as handle:
                handle.write(content)
                handle.flush()
                os.fchmod(handle.fileno(), 0o644)
                os.fsync(handle.fileno())
            require(read(path)[0] == content and read(path)[1]["mode"] == 0o644, "publication readback")
        unchanged(root, head, before)
        require(read(compiler)[1] == compiler_before, "compiler interval changed")
        report.update(status="PASS_CURRENT_NATIVE_BOUNDED_READER_PUBLICATION", source_after=capture(root, head),
                      source_interval_unchanged=True,
                      original_qualification={"path": str(output / "qualification/report.json"), **identity(raw)},
                      archive={"path": str(archive_path), **inspect_archive(archive)},
                      candidates={name: {"path": str(publication / Path(name).name), **identity(content)}
                                  for name, content in candidates.items()})
        return report
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        save()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--rust-bin", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = build(args.root, args.head, args.compiler, args.rust_bin, args.output)
    print(json.dumps({"status": result["status"], "report": str(args.output / "report.json")}))

if __name__ == "__main__":
    main()
