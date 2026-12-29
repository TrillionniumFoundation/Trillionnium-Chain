"""Publish the actual GroupingProfile Selfhost archive bound to the ordinary loader roster."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile

from hia.platform.executor_profile_native_v1 import build as native

ROOT = Path(__file__).resolve().parents[3]
PREFIX = native.PREFIX
CRATE = "trillionnium/crates/trnm-executor/"
LOADER = CRATE + "build_profile_native.rs"
NATIVE = CRATE + "native/"
MANIFEST = "executor_profile_selfhost.manifest"
HEX = "executor_profile_selfhost.hex"
OUTPUTS = (NATIVE + MANIFEST, NATIVE + HEX)
FILES = ("build.py", "publish.py", "qualify.py", "qualify_ordinary.py", "abi.h", "bridge.rs", "c_consumer.c",
         "rust_consumer.rs", "oracle.rs", "original_oracle.py", "README.md",
         "log-compat-origin.json", "upstream-log-MIT.txt")
TEST = "hia/tests/test_executor_profile_native_publication.py"
HISTORY = "a20a6c24e4e5ae888892f2923f74974f0356a587"
HISTORY_TREE = "5d3f2b79f7aa43b2af899519bef3c2db58a6df1a"
ORIGINAL_OWNER = CRATE + "src/lib.rs"
ORIGINAL_SHA256 = "d5cf48dfe4daa00bd739b39bd3dbbc2148f6bddf171eb0e356b0f1df434db5f4"
REQUIRED = frozenset(native.INPUTS) | {
    LOADER, CRATE + "Cargo.toml", CRATE + "build.rs", ORIGINAL_OWNER,
    CRATE + "src/profile_native.rs", TEST, *(PREFIX + name for name in FILES),
    "hia/tests/test_executor_profile_native.py", "hia/tests/native_support.py",
    CRATE + "build_schedule_native.rs", CRATE + "src/schedule_native.rs",
    "trillionnium/crates/trnm-types/src/lib.rs", "trillionnium/crates/trnm-types/Cargo.toml",
    "trillionnium/Cargo.toml", "trillionnium/Cargo.lock",
    "trillionnium/crates/trnm-bench/Cargo.toml", "trillionnium/crates/trnm-bench/src/main.rs",
}
LOADED = Path(__file__).read_bytes()
require = native.require
identity = native.identity
read_file = native.read_file
encoded = native.encoded


def source_names(root=ROOT):
    raw = read_file(Path(root) / LOADER)
    matches = re.findall(rb"\bconst\s+SOURCES\s*:\s*&\[&str\]\s*=\s*&\[(.*?)\];", raw, re.S)
    require(len(matches) == 1, "one literal profile loader source roster required")
    text = matches[0].decode()
    require(re.fullmatch(r'(?:\s*"[a-zA-Z0-9_./-]+"\s*,)*\s*', text), "literal source paths required")
    names = tuple(native.relative(name) for name in re.findall(r'"([^"]+)"', text))
    require(names == tuple(sorted(set(names))), "profile source order or uniqueness differs")
    require(REQUIRED <= set(names), "profile loader omitted required producer or caller sources")
    require(not set(names).intersection(OUTPUTS), "profile publication cannot bind itself")
    return names


def historical_owner(root=ROOT):
    root = Path(root)
    def git(*args):
        return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=root, timeout=30)
    require(git("rev-parse", HISTORY + "^{tree}").decode().strip() == HISTORY_TREE,
            "profile historical tree differs")
    require(subprocess.run(["git", "--no-replace-objects", "merge-base", "--is-ancestor", HISTORY, "HEAD"],
                           cwd=root, capture_output=True, timeout=30).returncode == 0,
            "profile historical source is not an ancestor")
    raw = git("show", HISTORY + ":" + ORIGINAL_OWNER)
    require(identity(raw) == {"bytes": 260802, "sha256": ORIGINAL_SHA256},
            "unchanged historical executor owner differs")
    return {"commit": HISTORY, "tree": HISTORY_TREE, "path": ORIGINAL_OWNER, **identity(raw)}


def manifest_bytes(sources, archive):
    require(tuple(sources) == tuple(sorted(sources)) and REQUIRED <= set(sources)
            and not set(sources).intersection(OUTPUTS), "profile manifest source roster differs")
    product = native.inspect_archive(archive)["archive"]
    rows = ["trnm-executor-profile-selfhost-v1", "compiler " + native.COMPILER["sha256"],
            f"archive profile {product['bytes']} {product['sha256']}"]
    for name, row in sources.items():
        native.relative(name)
        require(set(row) == {"bytes", "sha256"} and type(row["bytes"]) is int and row["bytes"] >= 0
                and re.fullmatch("[0-9a-f]{64}", row["sha256"]), "invalid profile source identity")
        rows.append(f"source {name} {row['bytes']} {row['sha256']}")
    return ("\n".join(rows) + "\n").encode()


def verify_existing(root=ROOT):
    root = Path(root); names = source_names(root)
    sources = native.capture(root, names); modes = native.source_modes(root, names)
    outputs = previous_files(root, OUTPUTS)
    require(all(row is not None and row["mode"] == 0o644 for row in outputs.values()),
            "canonical current profile output modes required")
    raw_hex = read_file(root / NATIVE / HEX)
    require(raw_hex and len(raw_hex) % 2 == 0 and re.fullmatch(b"[0-9a-f]+", raw_hex),
            "profile archive hex must be lowercase without whitespace")
    archive = bytes.fromhex(raw_hex.decode())
    require(read_file(root / NATIVE / MANIFEST) == manifest_bytes(sources, archive),
            "profile source/archive manifest differs")
    require(native.capture(root, names) == sources and native.source_modes(root, names) == modes,
            "profile source changed during publication verification")
    require(previous_files(root, OUTPUTS) == outputs, "profile output verification interval changed")
    return {"sources": sources, "source_modes": modes, "native": native.inspect_archive(archive),
            "outputs": {name: identity(read_file(root / name)) for name in OUTPUTS}}


def output_state(path):
    path = Path(path)
    try:
        before = path.lstat()
    except FileNotFoundError:
        return None
    raw = read_file(path)
    require(native.file_state(path.lstat()) == native.file_state(before),
            "profile output changed during identity capture")
    return {"raw": raw, "mode": stat.S_IMODE(before.st_mode),
            "version": native.file_state(before)}


def previous_files(root, names):
    return {name: output_state(Path(root) / native.relative(name)) for name in names}


def atomic_bytes(path, raw, prefix):
    fd, name = tempfile.mkstemp(prefix=prefix, dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw); stream.flush(); os.fchmod(stream.fileno(), 0o644); os.fsync(stream.fileno())
        return temporary
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def install_files(root, files, baseline, check):
    """Install both products and preserve concurrent changes during rollback."""
    root = Path(root)
    staged, descriptors, stage_states, owned, installed = {}, {}, {}, {}, []
    require(set(files) == set(baseline) == set(OUTPUTS), "profile installation roster differs")
    require(all(row is None or row["mode"] == 0o644 for row in baseline.values()),
            "profile predecessor output mode differs")
    try:
        require(previous_files(root, files) == baseline, "profile publication changed before install")
        for name, raw in files.items():
            path = root / name
            require(path.parent.resolve() == path.parent and path.parent.is_dir(), "linked publication parent")
            staged[name] = atomic_bytes(path, raw, ".profile-publish-")
            descriptors[name] = os.open(staged[name], os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
            stage_states[name] = output_state(staged[name])
            require(stage_states[name]["version"] == native.file_state(os.fstat(descriptors[name])),
                    "profile staged descriptor differs")
        require(previous_files(root, files) == baseline, "profile publication changed while staging")
        for name in files:
            require(previous_files(root, [name])[name] == baseline[name],
                    "profile concurrent publication change")
            require(output_state(staged[name]) == stage_states[name], "profile staged file changed")
            os.replace(staged[name], root / name)
            installed.append(name)
            info = os.fstat(descriptors[name])
            owned[name] = {"raw": files[name], "mode": 0o644, "version": native.file_state(info)}
            require(output_state(root / name) == owned[name], "profile installed file differs")
        require(previous_files(root, files) == owned, "profile installed interval differs")
        check()
        require(previous_files(root, files) == owned, "profile publication changed during final verification")
    except BaseException as error:
        conflicts = []
        for name in reversed(installed):
            path = root / name
            try:
                require(output_state(path) == owned[name],
                        "concurrent profile publication changed during rollback")
                if baseline[name] is None:
                    path.unlink()
                else:
                    temporary = atomic_bytes(path, baseline[name]["raw"], ".profile-rollback-")
                    try:
                        require(output_state(path) == owned[name],
                                "concurrent profile publication changed before restore")
                        os.replace(temporary, path)
                    finally:
                        temporary.unlink(missing_ok=True)
            except BaseException as rollback_error:
                conflicts.append({"path": name, "error": str(rollback_error)})
        if conflicts:
            raise RuntimeError("profile rollback preserved conflicting paths: " + str(conflicts)) from error
        raise
    finally:
        for descriptor in descriptors.values():
            os.close(descriptor)
        for name, path in staged.items():
            if path.exists() or path.is_symlink():
                try:
                    if output_state(path) == stage_states.get(name):
                        path.unlink()
                except (OSError, ValueError):
                    pass


def build(output, compiler=None, *, install=False):
    out = native.fresh_output(output)
    require(read_file(ROOT / PREFIX / "publish.py") == LOADED, "loaded publisher changed")
    compiler = Path(compiler or os.environ["HIA_NATIVE_COMPILER"]).absolute()
    compiler_raw = read_file(compiler)
    require(identity(compiler_raw) == native.COMPILER, "sealed profile compiler identity differs")
    subprocess.run(["bash", "scripts/project-preflight.sh", "--dev"], cwd=ROOT,
                   capture_output=True, check=True, timeout=120)
    anchor = historical_owner()
    names = source_names(); sources = native.capture(ROOT, names); modes = native.source_modes(ROOT, names)
    baseline = previous_files(ROOT, OUTPUTS)
    out.mkdir(parents=True)
    report = {"schema": "trnm.executor-profile.publication.v1", "status": "FAIL", "installed": False,
              "source_map": sources, "source_modes": modes, "historical_owner": anchor,
              "compiler": native.COMPILER, "ordinary_executor_execution_qualified": False,
              "ordinary_bench_execution_qualified": False, "whole_chain_native": False,
              "production_activation": False}
    try:
        emitted = native.build(out / "native", compiler)
        archive = read_file(Path(emitted["archive_path"]))
        report["native"] = native.inspect_archive(archive)
        files = {NATIVE + MANIFEST: manifest_bytes(sources, archive), NATIVE + HEX: archive.hex().encode()}
        publication = out / "publication"; publication.mkdir()
        for name, raw in files.items():
            (publication / Path(name).name).write_bytes(raw)
        require(native.capture(ROOT, names) == sources and native.source_modes(ROOT, names) == modes
                and read_file(compiler) == compiler_raw, "profile source/compiler changed during publication")
        report["outputs"] = {name: identity(raw) for name, raw in files.items()}
        report["producer_receipt"] = identity(read_file(out / "native/result.json"))
        if install:
            directory = ROOT / NATIVE
            require(directory.parent.resolve() == directory.parent, "linked native parent")
            directory.mkdir(exist_ok=True)
            def check():
                observed = verify_existing()
                require(observed["sources"] == sources and observed["source_modes"] == modes,
                        "profile source changed during installation")
            install_files(ROOT, files, baseline, check)
            report["installed"] = True
        report["status"] = "EMITTED_AND_VALIDATED_EXECUTOR_PUBLICATION"
        return report
    finally:
        (out / "result.json").write_bytes(encoded(report))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--compiler", type=Path)
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    result = build(args.output, args.compiler, install=args.install)
    print(encoded({"status": result["status"], "installed": result["installed"]}).decode(), end="")
