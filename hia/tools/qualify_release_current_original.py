"""Compare HIA current-use predicates with complete, actually signed original owners."""
from __future__ import annotations

import argparse
import io
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tarfile
import time
import tomllib
import traceback

from hia.platform.execution_state import rust_oracle as base
from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
SOURCE = "hia/src/release_bundle/pq_current_release.hepta"
OBSERVER = "hia/tests/release_pq_current_original_observer.rs"
ORIGINAL_TESTS = "trillionnium/crates/trnm-release-bundle/src/pq_release/tests.rs"
LEAF = "hia_current_release_observer.rs"
TEST = "pq_release::tests::hia_current_release_observer::native_current_release_original_history"
DECLARATION = b'\n#[cfg(test)]\n#[path = "hia_current_release_observer.rs"]\nmod hia_current_release_observer;\n'


def git(*args):
    return subprocess.run(["git", "--no-replace-objects", *args], cwd=ROOT,
                          capture_output=True, check=True, timeout=30).stdout


def tree_files(root):
    result = {}
    for path in sorted(root.rglob("*")):
        base.need(not path.is_symlink(), "Linked isolated original source")
        if path.is_file():
            result[path.relative_to(root).as_posix()] = base.file_identity(path)
        else:
            base.need(path.is_dir(), "Nonregular isolated source")
    return result


def parse_original(raw):
    base.need(len(raw) >= 16 and raw[:8] == b"RLCRO001", "Malformed actual owner output")
    count, = struct.unpack_from("<Q", raw, 8)
    base.need(count == 885, "Incomplete actual owner query roster")
    offset, rows, labels = 16, [], set()
    for _ in range(count):
        base.need(offset + 2 <= len(raw), "Truncated original label")
        size, = struct.unpack_from("<H", raw, offset)
        offset += 2
        base.need(0 < size <= 128 and offset + size + 369 <= len(raw), "Bad original row extent")
        label = raw[offset:offset + size].decode("ascii")
        base.need(label not in labels, "Duplicate original observation label")
        labels.add(label)
        offset += size
        packet, status = raw[offset:offset + 368], raw[offset + 368]
        offset += 369
        base.need(packet[:8] == b"RLCUR001" and status in (0, 202, 203, 204, 205, 209, 210),
                  "Invalid original request or outcome")
        rows.append((label, packet, status))
    base.need(offset == len(raw), "Trailing actual owner observations")
    base.need({code for _, _, code in rows} == {0, 202, 203, 204, 205, 209, 210},
              "Actual original histories missed a semantic outcome")
    return rows


def qualify(output, target):
    output = output.absolute()
    base.need(output.resolve() == output and ROOT not in output.parents,
              "Fresh external qualification directory required")
    output.mkdir(mode=0o700)
    target = base.safe_target(target, output, ROOT, output / "native", output / "original-src")
    isolated = output / "original-src"
    stages, native, rows, retained, errors = [], {}, [], [], []
    expected, original_sources, binary = None, {}, None
    source_inputs = {name: base.file_identity(base.canonical_path(ROOT, name)) for name in (
        SOURCE, OBSERVER, "hia/tools/qualify_release_current_original.py",
        "hia/tests/native_support.py", "hia/tools/toolchain.py", "rust-toolchain.toml",
        "hia/platform/execution_state/rust_oracle.py",
    )}
    initial_tree = git("rev-parse", "HEAD:trillionnium").decode().strip()
    started = time.monotonic_ns()
    artifact = None
    compiler_version = None
    try:
        environment = base.clean_build_environment()
        clean = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", "trillionnium"], cwd=ROOT)
        base.need(clean.returncode == 0, "Original workspace has unpublished changes")
        archive = git("-c", "tar.umask=0022", "archive", initial_tree)
        archive_path = output / "original-workspace.tar"
        archive_path.write_bytes(archive)
        isolated.mkdir(mode=0o700)
        workspace = isolated / "trillionnium"
        workspace.mkdir(mode=0o700)
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as source:
            for member in source:
                path = Path(member.name)
                base.need(not path.is_absolute() and ".." not in path.parts and
                          path.as_posix() == member.name.rstrip("/"), "Invalid original archive path")
                destination = workspace / path
                if member.isdir():
                    destination.mkdir(parents=True, exist_ok=True)
                    continue
                base.need(member.isfile() and member.mode in (0o644, 0o755),
                          "Unexpected original archive object")
                destination.parent.mkdir(parents=True, exist_ok=True)
                raw = source.extractfile(member).read()
                relative = "trillionnium/" + path.as_posix()
                base.need(base.canonical_path(ROOT, relative).read_bytes() == raw,
                          "Archive differs from original worktree: " + relative)
                destination.write_bytes(raw)
                destination.chmod(member.mode)
                original_sources[relative] = base.identity(raw)
        toolchain = (ROOT / "rust-toolchain.toml").read_bytes()
        (isolated / "rust-toolchain.toml").write_bytes(toolchain)
        original_sources["rust-toolchain.toml"] = base.identity(toolchain)
        # The original protocol embeds repository configuration outside Cargo's
        # workspace directory. Reuse the strict original closure collector,
        # including its literal-data include discovery, without editing inputs.
        for relative, identity in base.original_manifest(ROOT).items():
            if relative in original_sources:
                base.need(original_sources[relative] == identity, "Original archive identity changed")
                continue
            raw = base.canonical_path(ROOT, relative).read_bytes()
            base.need(base.identity(raw) == identity, "Original data include changed: " + relative)
            destination = isolated / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw)
            original_sources[relative] = identity
        base.write_json(output / "original-source-identities.json", original_sources)
        observer = (ROOT / OBSERVER).read_bytes()
        test_path = isolated / ORIGINAL_TESTS
        original_test_bytes = test_path.read_bytes()
        base.need(LEAF.encode() not in original_test_bytes, "Original already contains this observer")
        test_path.write_bytes(original_test_bytes + DECLARATION)
        observer_path = test_path.parent / LEAF
        observer_path.write_bytes(observer)
        expected = dict(original_sources)
        expected[ORIGINAL_TESTS] = base.identity(original_test_bytes + DECLARATION)
        expected[observer_path.relative_to(isolated).as_posix()] = base.identity(observer)
        base.need(tree_files(isolated) == expected, "Original source overlay differs")
        base.write_json(output / "test-only-overlay.json", {
            "original": ORIGINAL_TESTS, "original_identity": base.identity(original_test_bytes),
            "declaration_hex": DECLARATION.hex(), "observer": OBSERVER,
            "observer_identity": base.identity(observer), "production_bodies_changed": False,
        })
        version, _ = base.run_command(["rustc", "-Vv"], isolated, output, "rustc-version", stages,
                                     timeout=15, environment=environment)
        pin = tomllib.loads(toolchain.decode())["toolchain"]["channel"]
        base.need(version.decode().split()[:2] == ["rustc", pin], "Wrong original Rust version")
        base.need(b"host: x86_64-unknown-linux-gnu\n" in version, "Wrong original Rust host")
        compiler_version = version.decode()
        raw, _ = base.run_command(["rustc", "--print", "sysroot"], isolated, output,
                                 "rustc-sysroot", stages, timeout=15, environment=environment)
        sysroot = Path(raw.decode().strip()).resolve(strict=True)
        rustc, cargo, rustdoc = ((sysroot / "bin" / name).resolve(strict=True) for name in ("rustc", "cargo", "rustdoc"))
        environment.update(RUSTC=str(rustc), CARGO=str(cargo), RUSTDOC=str(rustdoc))
        tools = {str(path): base.file_identity(path) for path in (rustc, cargo, rustdoc)}
        base.write_json(output / "actual-rust-tools.json", tools)
        raw, _ = base.run_command([
            str(cargo), "test", "--locked", "--offline", "--manifest-path", str(workspace / "Cargo.toml"),
            "-p", "trnm-release-bundle", "--lib", "--no-run", "--message-format=json", "-j", "4",
            "--target-dir", str(target),
        ], isolated, output, "cargo-original-build", stages, timeout=240, environment=environment)
        events = [base.load_json(line) for line in raw.splitlines() if line.startswith(b"{")]
        artifacts = [event for event in events if event.get("reason") == "compiler-artifact" and
                     event.get("target", {}).get("name") == "trnm_release_bundle" and event.get("executable")]
        base.need(len(artifacts) == 1, "Missing or ambiguous complete original test executable")
        artifact = artifacts[0]
        profile = artifact["profile"]
        base.need(profile.get("opt_level") == "0" and profile.get("debuginfo") == 2 and
                  profile.get("debug_assertions") is True and profile.get("overflow_checks") is True and
                  profile.get("test") is True, "Original M15 test profile was changed")
        compiled = Path(artifact["executable"])
        base.need(compiled.resolve(strict=True) == compiled and target in compiled.parents,
                  "Original executable is outside its isolated target")
        binary = output / "original-tests"
        shutil.copyfile(compiled, binary)
        binary.chmod(0o500)
        original_binary = base.file_identity(binary)
        base.need(original_binary == base.file_identity(compiled), "Original executable copy differs")
        listed, _ = base.run_command([str(binary), "--list"], isolated, output, "list-original-tests", stages,
                                    timeout=30, environment=environment)
        all_tests = [line.removesuffix(": test") for line in listed.decode().splitlines() if line.endswith(": test")]
        base.need(all_tests.count(TEST) == 1, "Complete original did not include the observer")
        retained = [name for name in all_tests if name != TEST]
        base.need(len(retained) >= 20 and len(retained) == len(set(retained)), "Incomplete retained original test roster")
        raw, _ = base.run_command([str(binary), "--skip", TEST, "--test-threads=1"], isolated, output,
                                 "retained-original-tests", stages, timeout=240, environment=environment)
        for name in retained:
            base.need(f"test {name} ... ok\n".encode() in raw, "Original test did not pass: " + name)
        base.need(re.search(rb"test result: ok\. " + str(len(retained)).encode() +
                            rb" passed; 0 failed; 0 ignored;", raw) is not None,
                  "Incomplete original retained-test summary")
        raw_path = output / "actual-owner-observations.raw"
        raw, _ = base.run_command([str(binary), "--exact", TEST, "--nocapture", "--test-threads=1"],
                                 isolated, output, "actual-owner-history", stages, timeout=240,
                                 environment={**environment, "TRNM_HIA_RELEASE_CURRENT_ORIGINAL_OUTPUT": str(raw_path)})
        base.assert_test_executed(raw, TEST)
        rows = parse_original(raw_path.read_bytes())
        requests = [("f0", [packet, b"\x93" * 37, b"\xc7" * 43]) for _, packet, _ in rows]
        for backend in ("direct", "selfhost"):
            with NativeModule(ROOT / SOURCE, backend=backend, byte_exports=("f0",)) as module:
                shutil.copyfile(module.library, output / ("native-" + backend + ".so"))
                base.write_json(output / ("native-" + backend + "-build.json"), module.receipt)
                observed = module.call_many(requests, timeout=45)
                base.need(len(observed) == len(rows), "Native observation count differs")
                results = []
                for (label, _, expected_status), (_, arguments), result in zip(rows, requests, observed, strict=True):
                    result.require_returned()
                    base.need(result.value == expected_status and result.arguments == arguments,
                              "Native current-use differs from actual original owner: " + label)
                    results.append({"label": label, "status": result.value, "arguments_unchanged": True})
                base.write_json(output / ("native-" + backend + "-observations.json"), results)
                native[backend] = {"artifact_sha256": module.artifact_sha256, "calls": len(observed)}
        base.need(native["direct"]["artifact_sha256"] != native["selfhost"]["artifact_sha256"],
                  "Independent native emission paths were not executed")
        base.need(base.file_identity(binary) == original_binary, "Original executable changed")
        base.need(all(base.file_identity(Path(path)) == identity for path, identity in tools.items()),
                  "Bound original Rust tools changed")
    except BaseException as error:
        errors.append({"error": repr(error), "traceback": traceback.format_exc()})
    finally:
        try:
            base.need(git("rev-parse", "HEAD:trillionnium").decode().strip() == initial_tree,
                      "Original committed workspace changed during qualification")
            for name, expected_identity in {**source_inputs, **original_sources}.items():
                base.need(base.file_identity(base.canonical_path(ROOT, name)) == expected_identity,
                          "Bound source changed: " + name)
            if expected is not None:
                base.need(tree_files(isolated) == expected, "Copied original source changed during execution")
        except BaseException as error:
            errors.append({"source_fence": repr(error)})
        report = {
            "schema": "trnm.release-current-original-owner-qualification.v1",
            "status": "PASS" if not errors and len(native) == 2 and len(rows) == 885 else "FAIL",
            "errors": errors, "elapsed_ns": time.monotonic_ns() - started,
            "original_tree": initial_tree, "original_source_files": len(original_sources),
            "source_inputs": source_inputs, "compiler_version": compiler_version,
            "actual_cargo_artifact": artifact, "retained_original_tests": retained,
            "original_binary": None if binary is None else base.file_identity(binary),
            "actual_owner_queries": len(rows), "outcomes": sorted({code for _, _, code in rows}),
            "native": native, "stages": stages,
            "scope": {"complete_original_crate": True, "real_bootstrap_and_signatures": True,
                      "real_bundle_acceptance": True, "real_rotation_and_recovery": True,
                      "test_only_append_observer": True, "original_production_bodies_changed": False,
                      "native_predicate_only": True, "native_owner_integration": False,
                      "production_activation": False},
        }
        base.write_json(output / "report.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--target-dir", type=Path)
    args = parser.parse_args()
    report = qualify(args.output, args.target_dir)
    print(json.dumps({key: report[key] for key in ("status", "errors", "actual_owner_queries", "outcomes", "native")}, sort_keys=True))
    return int(report["status"] != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
