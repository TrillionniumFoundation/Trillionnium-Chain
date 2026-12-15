"""Build a full unchanged V0 crate and its refusing-signature observation driver.

The immutable Rust/config trees come from the real producer's Git objects. This
is an authenticated source export, not a replacement checkout or extracted
function implementation. Compilation and all dependency checks remain offline.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tarfile
import time
import traceback

ORIGINAL = "017149cc83a910426d39eda5f1e63e515c7e8e2f"
RUST_COMMIT = "59807616e1fa2540724bfbac14d7976d7e4a3860"
LOCK_SHA256 = "6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f"
ROOTS = ("trillionnium", "config/pon")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(path):
    value = hashlib.sha256()
    size = 0
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            value.update(block)
            size += len(block)
    return {"bytes": size, "sha256": value.hexdigest()}


def save(path, data):
    Path(path).write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def git(root, *args):
    return subprocess.check_output(["git", "--no-replace-objects", *map(str, args)], cwd=root,
        env={**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_LAZY_FETCH": "1",
             "GIT_NO_REPLACE_OBJECTS": "1"}, stderr=subprocess.PIPE, timeout=60)


def inventory(producer, commit):
    result = {}
    for row in git(producer, "ls-tree", "-rz", "--full-tree", commit, "--", *ROOTS).split(b"\0"):
        if not row:
            continue
        fields, name = row.split(b"\t", 1)
        mode, kind, oid = fields.decode().split()
        name = name.decode()
        require(kind == "blob" and mode in ("100644", "100755") and name not in result
                and all(part not in ("", ".", "..") for part in name.split("/")),
                "Unexpected original source tree entry")
        result[name] = {"mode": mode, "blob": oid}
    require("trillionnium/Cargo.lock" in result, "Missing original Cargo graph")
    return result


def verify_source(root, expected):
    actual = {}
    require({p.name for p in root.iterdir()} == {"trillionnium", "config"}
            and {p.name for p in (root / "config").iterdir()} == {"pon"},
            "Original source export gained an unbound root entry")
    for prefix in ROOTS:
        for path in (root / prefix).rglob("*"):
            info = path.lstat()
            require(not path.is_symlink(), "Original export contains a linked path")
            if stat.S_ISDIR(info.st_mode):
                continue
            name = path.relative_to(root).as_posix()
            require(name in expected and stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
                    "Original export contains an extra or aliased file: " + name)
            raw = path.read_bytes()
            observed = {"mode": "100755" if info.st_mode & 0o111 else "100644",
                        "blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw,
                                             usedforsecurity=False).hexdigest()}
            require(observed == expected[name], "Original source byte/mode differs: " + name)
            actual[name] = observed
    require(actual == expected, "Original export omits a tracked source")
    require(identity(root / "trillionnium/Cargo.lock")["sha256"] == LOCK_SHA256,
            "Original locked dependency graph differs")


def export_source(producer, commit, root, expected):
    root.mkdir()
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_LAZY_FETCH": "1",
           "GIT_NO_REPLACE_OBJECTS": "1"}
    # Archive each exact tree so a partial clone need not read unrelated history.
    # The unchanged inventory and blob/mode checks still require every source file.
    for prefix in ROOTS:
        process = subprocess.Popen(["git", "--no-replace-objects", "archive", "--format=tar",
            "--prefix=" + prefix + "/", commit + ":" + prefix], cwd=producer, env=env,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            with tarfile.open(fileobj=process.stdout, mode="r|") as archive:
                for member in archive:
                    if member.isdir():
                        continue
                    require(member.isfile() and not member.linkname and member.name in expected,
                            "Original Git export contains an unexpected member")
                    stream = archive.extractfile(member)
                    require(stream is not None, "Original export member has no bytes")
                    raw = stream.read()
                    wanted = expected[member.name]
                    oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw,
                                       usedforsecurity=False).hexdigest()
                    require(oid == wanted["blob"], "Original exported Git object differs")
                    target = root / member.name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with target.open("xb") as output:
                        output.write(raw)
                    target.chmod(0o755 if wanted["mode"] == "100755" else 0o644)
            process.stdout.read()
            stderr = process.stderr.read()
            require(process.wait(timeout=30) == 0 and not stderr, "Original Git export failed")
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=10)
            process.stdout.close()
            process.stderr.close()
    verify_source(root, expected)


def command(output, name, argv, *, cwd, env, timeout):
    directory = output / "commands" / name
    directory.mkdir(parents=True, exist_ok=False)
    argv = list(map(str, argv))
    tool = Path(shutil.which(argv[0], path=env.get("PATH")) or argv[0]).resolve(strict=True)
    argv[0] = str(tool)
    before = identity(tool)
    started = time.monotonic()
    timed_out = False
    try:
        process = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, timeout=timeout)
        code, stdout, stderr = process.returncode, process.stdout, process.stderr
    except subprocess.TimeoutExpired as error:
        code, stdout, stderr = None, error.stdout or b"", error.stderr or b""
        timed_out = True
    (directory / "stdout.raw").write_bytes(stdout)
    (directory / "stderr.raw").write_bytes(stderr)
    receipt = {"argv": argv, "cwd": str(cwd), "exit_code": code, "timed_out": timed_out,
               "timeout_seconds": timeout, "seconds": time.monotonic() - started,
               "tool_before": before, "tool_after": identity(tool),
               "stdout": identity(directory / "stdout.raw"),
               "stderr": identity(directory / "stderr.raw")}
    save(directory / "command.json", receipt)
    require(code == 0 and not timed_out and before == receipt["tool_after"],
            "Original reference command failed; retained receipt: " + str(directory))
    return stdout


def build_reference(producer, commit, output, rustc, cargo_home, temporary, adapter):
    rustc = Path(rustc)
    require(rustc.is_absolute() and rustc.is_file() and not rustc.is_symlink(),
            "Select the real pinned compiler file")
    producer, rustc, cargo_home, adapter = (Path(p).resolve(strict=True)
                                          for p in (producer, rustc, cargo_home, adapter))
    output, temporary = Path(output).resolve(), Path(temporary).resolve()
    require(not output.exists() and not output.is_relative_to(producer)
            and not temporary.is_relative_to(producer), "Use fresh isolated reference output")
    require(git(producer, "rev-parse", "--show-toplevel").decode().strip() == str(producer)
            and git(producer, "cat-file", "-t", commit) == b"commit\n",
            "Reference producer or exact commit is not genuine")
    require(not git(producer, "for-each-ref", "--format=%(refname)", "refs/replace/"),
            "Replacement source history is not admitted")
    graft = Path(git(producer, "rev-parse", "--git-path", "info/grafts").decode().strip())
    if not graft.is_absolute():
        graft = producer / graft
    require(not graft.exists() and not graft.is_symlink(), "Grafted source history is not admitted")
    origin = git(producer, "remote", "get-url", "origin").decode().strip()
    require(origin in ("https://github.com/TrillionniumFoundation/Trillionnium-Chain.git",
                       "https://github.com/TrillionniumFoundation/Trillionnium-Chain",
                       "git@github.com:TrillionniumFoundation/Trillionnium-Chain.git"),
            "Original source has a foreign repository")
    trees = {name: git(producer, "rev-parse", commit + ":" + name).decode().strip() for name in ROOTS}
    require(all(tree == git(producer, "rev-parse", ORIGINAL + ":" + name).decode().strip()
                for name, tree in trees.items()), "Actual original Rust/config tree changed")
    preflight = subprocess.run(["bash", "scripts/project-preflight.sh", "--audit"],
        cwd=producer, capture_output=True, timeout=30)
    require(preflight.returncode == 0 and not preflight.stderr
            and json.loads(preflight.stdout)["result"] == "PASS", "Actual producer preflight failed")
    output.mkdir(parents=True)
    temporary.mkdir(parents=True, exist_ok=True, mode=0o700)
    require(not temporary.is_symlink(), "Reference temporary directory is linked")
    (output / "preflight.json").write_bytes(preflight.stdout)
    expected = inventory(producer, commit)
    save(output / "source-inventory.json", expected)
    adapter_before = identity(adapter)
    result = {"schema": "trnm.release-unsigned-full-original-crate.v1", "status": "FAIL",
              "producer": str(producer), "genuine_commit": commit, "original_anchor": ORIGINAL,
              "source_trees": trees, "source_export_is_git_checkout": False,
              "original_function_extraction_used": False, "crate_test_suite_executed": False,
              "crate_features": [], "default_features": False, "whole_workspace_tested": False,
              "signature_approval": False, "production_activation": False}
    try:
        source = output / "source"
        export_source(producer, commit, source, expected)
        guard_sources = {}
        for name in ("hia/platform/auth_delta_candidate/run_signed_h1.py",
                     "hia/tests/test_worker_commitment_hash.py"):
            path = producer / name
            require(path.read_bytes() == git(producer, "show", commit + ":" + name),
                    "Original compiler/dependency gate source changed")
            guard_sources[name] = identity(path)
        sys.path.insert(0, str(producer))
        rust_tools = importlib.import_module("hia.platform.auth_delta_candidate.run_signed_h1")
        registry_gate = importlib.import_module("hia.tests.test_worker_commitment_hash")
        require(Path(rust_tools.__file__).resolve() == producer / "hia/platform/auth_delta_candidate/run_signed_h1.py"
                and Path(registry_gate.__file__).resolve() == producer / "hia/tests/test_worker_commitment_hash.py",
                "Original gate import came from another source")
        os.environ.update(TRNM_HIA_RUSTC=str(rustc), CARGO_HOME=str(cargo_home), TMPDIR=str(temporary))
        cargo, env, runtime = rust_tools.toolchain()
        tool_identities = {"rustc": identity(rustc), "cargo": identity(cargo)}
        env.update(CARGO_BUILD_JOBS="1", CARGO_NET_OFFLINE="true", LC_ALL="C", LANG="C", LANGUAGE="C")
        env.pop("PYTHONPATH", None)
        runtime.update(LC_ALL="C", LANG="C", LANGUAGE="C")
        workspace = source / "trillionnium"
        rust_tools.check_cargo_context(workspace, env)
        version = command(output, "rust-identity", [rustc, "-Vv"], cwd=source, env=env, timeout=15)
        require(("commit-hash: " + RUST_COMMIT + "\n").encode() in version,
                "Original reference Rust revision differs")
        metadata_raw = command(output, "locked-metadata", [cargo, "metadata", "--locked", "--offline",
            "--format-version=1", "--manifest-path", workspace / "Cargo.toml"],
            cwd=workspace, env=env, timeout=60)
        metadata = json.loads(metadata_raw)
        require(metadata["workspace_root"] == str(workspace) and len(metadata["workspace_members"]) == 28,
                "Original complete workspace metadata differs")
        registry = output / "registry"
        registry.mkdir()
        lock = (workspace / "Cargo.lock").read_bytes()
        registry_before = registry_gate.registry_inputs(metadata, lock, registry)
        save(output / "registry-before.json", registry_before)
        target = output / "target"
        raw = command(output, "complete-crate-build", [cargo, "build", "--locked", "--offline",
            "--no-default-features", "--lib", "-p", "trnm-release-bundle",
            "--manifest-path", workspace / "Cargo.toml", "--target-dir", target, "--message-format=json"],
            cwd=workspace, env=env, timeout=300)
        events = [json.loads(line) for line in raw.splitlines()]
        require(events and events[-1] == {"reason": "build-finished", "success": True},
                "The complete original crate build did not finish")
        artifacts = [row for row in events if row.get("reason") == "compiler-artifact"
                     and row["target"]["name"] == "trnm_release_bundle" and "lib" in row["target"]["kind"]]
        require(len(artifacts) == 1, "Original crate library artifact is ambiguous")
        artifact = artifacts[0]
        crate = workspace / "crates/trnm-release-bundle"
        require(not artifact["fresh"] and artifact["features"] == []
                and artifact["manifest_path"] == str(crate / "Cargo.toml")
                and artifact["target"]["src_path"] == str(crate / "src/lib.rs"),
                "Actual original crate source/feature provenance differs")
        libraries = [Path(name) for name in artifact["filenames"] if name.endswith(".rlib")]
        require(len(libraries) == 1 and libraries[0].resolve(strict=True).is_relative_to(target),
                "Original crate library is outside the fresh target")
        library = libraries[0]
        library_before = identity(library)
        binary = output / "original-reference"
        command(output, "link-original-observer", [rustc, "--edition=2021", "-Dwarnings", adapter,
            "-L", "dependency=" + str(target / "debug/deps"), "--extern",
            "trnm_release_bundle=" + str(library), "-o", binary], cwd=source, env=env, timeout=60)
        registry_after = registry_gate.registry_inputs(metadata, lock, registry)
        save(output / "registry-after.json", registry_after)
        require(registry_before == registry_after and identity(adapter) == adapter_before
                and identity(library) == library_before
                and {"rustc": identity(rustc), "cargo": identity(cargo)} == tool_identities
                and all(identity(producer / name) == expected_identity
                        for name, expected_identity in guard_sources.items()),
                "Original source, tool or dependency changed")
        rust_tools.check_cargo_context(workspace, env)
        verify_source(source, expected)
        save(output / "cargo-library-artifact.json", artifact)
        result.update(status="PASS", complete_original_crate_built=True,
            source_files=len(expected), source_unchanged=True,
            source_inventory=identity(output / "source-inventory.json"),
            locked_registry_packages=len(registry_before), rustc=identity(rustc), cargo=identity(cargo),
            original_guard_sources=guard_sources,
            adapter={"path": str(adapter), **adapter_before},
            library={"path": str(library), **library_before},
            binary={"path": str(binary), **identity(binary)}, rust_commit=RUST_COMMIT,
            build_environment={key: env[key] for key in ("RUSTC", "CARGO_HOME", "CARGO_BUILD_JOBS",
                "CARGO_NET_OFFLINE", "CARGO_INCREMENTAL", "CARGO_PROFILE_DEV_DEBUG", "TMPDIR")})
    except Exception as error:
        result.update(status="FAIL", failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        save(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--producer", type=Path, required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--cargo-home", type=Path, required=True)
    parser.add_argument("--tmpdir", type=Path, required=True)
    parser.add_argument("--adapter", type=Path, default=Path(__file__).with_name("reference.rs"))
    args = parser.parse_args()
    result = build_reference(args.producer, args.commit, args.output, args.rustc,
                             args.cargo_home, args.tmpdir, args.adapter)
    print(json.dumps({key: result[key] for key in ("status", "genuine_commit", "source_files",
        "locked_registry_packages", "complete_original_crate_built", "binary")}, sort_keys=True))


if __name__ == "__main__":
    main()
