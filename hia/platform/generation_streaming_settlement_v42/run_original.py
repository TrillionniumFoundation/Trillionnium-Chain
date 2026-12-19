"""Build and invoke the actual frozen public Rust prepare_settlement implementation."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tarfile
import time
import tomllib

HERE = Path(__file__).resolve().parent
ORIGINAL = "a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c"
RUST = "59807616e1fa2540724bfbac14d7976d7e4a3860"
CASE_COUNT = 80


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "Nonregular original input: " + str(path))
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def command(output, name, argv, cwd, env, data=None, timeout=900):
    started = time.time()
    argv = [str(x) for x in argv]
    print(json.dumps({"stage": name, "state": "starting"}), flush=True)
    with (output / (name + ".stdout")).open("xb") as stdout, (output / (name + ".stderr")).open("xb") as stderr:
        try:
            done = subprocess.run(argv, cwd=cwd, env=env, input=data,
                                  stdout=stdout, stderr=stderr, timeout=timeout, check=False)
            record = {"argv": argv, "cwd": str(cwd), "returncode": done.returncode,
                      "started_unix": started, "ended_unix": time.time()}
        except subprocess.TimeoutExpired:
            save(output / (name + ".command.json"), {"argv": argv, "cwd": str(cwd),
                 "started_unix": started, "ended_unix": time.time(), "timeout": timeout})
            raise
    record.update(stdout=identity(output / (name + ".stdout")), stderr=identity(output / (name + ".stderr")))
    save(output / (name + ".command.json"), record)
    require(done.returncode == 0, name + " failed; inspect retained original stdout/stderr")
    return (output / (name + ".stdout")).read_bytes()


def source_snapshot(root):
    rows = subprocess.check_output(["git", "-C", str(root), "ls-tree", "-r", "HEAD", "--", "trillionnium", ".cargo"])
    result = {}
    for row in rows.decode().splitlines():
        metadata, relative = row.split("\t", 1)
        mode, kind, expected = metadata.split()
        path = root / relative
        if kind != "blob" or not path.is_file():
            continue
        require(mode in ("100644", "100755") and not path.is_symlink(), "Unsupported original source mode")
        raw = path.read_bytes()
        require(hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == expected,
                "Original source differs from frozen Git blob: " + relative)
        result[relative] = {**identity(path), "git_blob": expected}
    require("trillionnium/Cargo.lock" in result, "Original lockfile missing")
    return result


def registry_snapshot(metadata, locked, cargo_home):
    result = {}
    for package in metadata["packages"]:
        if package["source"] is None:
            continue
        require(package["source"] == "registry+https://github.com/rust-lang/crates.io-index",
                "Nonoriginal registry source")
        key = (package["name"], package["version"])
        require(key in locked, "A dependency is absent from the frozen lockfile")
        root = Path(package["manifest_path"]).parent.resolve(strict=True)
        require(root.is_relative_to(cargo_home / "registry/src"), "Foreign registry checkout")
        archives = list((cargo_home / "registry/cache").glob("*/" + package["name"] + "-" + package["version"] + ".crate"))
        require(len(archives) == 1 and identity(archives[0])["sha256"] == locked[key], "Original crate archive differs")
        files = {}
        prefix = package["name"] + "-" + package["version"] + "/"
        with tarfile.open(archives[0], "r:gz") as archive:
            for member in archive.getmembers():
                if member.isdir():
                    continue
                require(member.isfile() and member.name.startswith(prefix), "Nonregular original crate member")
                relative = member.name[len(prefix):]
                require(relative and relative not in files and ".." not in Path(relative).parts,
                        "Noncanonical original crate path")
                path = root / relative
                require(path.resolve(strict=True).is_relative_to(root), "Registry input escaped its package")
                raw = archive.extractfile(member).read()
                expected = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
                require(identity(path) == expected, "Extracted source differs from the original locked crate")
                files[relative] = expected
        require({p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
                - set(files) <= {".cargo-ok", ".cargo-checksum.json"}, "Unexpected extracted registry inputs")
        result[package["id"]] = {"name": key[0], "version": key[1], "checksum": locked[key], "files": files}
    return result


def run(args):
    root = args.original_root.resolve(strict=True)
    output = args.output.absolute()
    require(not output.exists() and not output.is_relative_to(root), "Use fresh external observation output")
    output.mkdir(parents=True)
    result = {"schema": "trnm.original-public-settlement-observation.v42", "status": "RUNNING",
              "original_head": ORIGINAL, "original_public_method_executed": False,
              "source_interval_unchanged": False, "registry_interval_unchanged": False,
              "strict_clippy_passed": False, "native_consumer_integrated": False,
              "whole_chain_native": False, "production_activation": False}
    try:
        env = os.environ.copy()
        for name in list(env):
            if name.startswith(("CARGO_PROFILE_", "CARGO_SOURCE_", "CARGO_REGISTRIES_")) or name in (
                    "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER",
                    "LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH"):
                env.pop(name)
        cargo = args.cargo.resolve(strict=True)
        rustc = cargo.with_name("rustc")
        cargo_home = args.cargo_home.resolve(strict=True)
        env.update(CARGO=str(cargo), CARGO_HOME=str(cargo_home), RUSTC=str(rustc), CARGO_BUILD_JOBS="1", CARGO_INCREMENTAL="0",
                   CARGO_TARGET_DIR=str(output / "target"), PATH=str(cargo.parent) + ":/usr/bin:/bin")
        require(command(output, "head", ["git", "rev-parse", "HEAD"], root, env).decode().strip() == ORIGINAL,
                "Reference is not the original public implementation")
        require(not command(output, "clean", ["git", "status", "--porcelain", "--untracked-files=no"], root, env),
                "Reference checkout has tracked edits")
        version = command(output, "rust-identity", [rustc, "-Vv"], root, env).decode()
        require("commit-hash: " + RUST + "\n" in version and "host: x86_64-unknown-linux-gnu\n" in version,
                "Reference compiler identity differs")
        original = source_snapshot(root)
        save(output / "original-source-before.json", original)
        observer = HERE / "settlement_original_observer.rs"
        captured = {path: identity(path) for path in (observer, Path(__file__).resolve(), args.input.resolve(strict=True))}
        fixtures = args.input.read_bytes()
        fixture_rows = [json.loads(line) for line in fixtures.splitlines()]
        names = [row["name"] for row in fixture_rows]
        require(len(names) == len(set(names)) == CASE_COUNT, "Original input case inventory differs")
        lock = tomllib.loads((root / "trillionnium/Cargo.lock").read_text())
        locked = {(p["name"], p["version"]): p["checksum"] for p in lock["package"] if "checksum" in p}
        project = output / "observer"
        (project / "src").mkdir(parents=True)
        manifest = ('[package]\nname="trnm-original-settlement-observer-v42"\nversion="0.1.0"\nedition="2021"\n'
                    '[workspace]\n[dependencies]\nborsh="=1.8.1"\nserde_json="=1.0.149"\nsha2="=0.10.9"\n'
                    'rusqlite={version="=0.41.1",features=["bundled","fallible_uint"]}\n'
                    'trnm-service-settlement={path=' + json.dumps(str(root / "trillionnium/crates/trnm-service-settlement")) + '}\n')
        (project / "Cargo.toml").write_text(manifest)
        shutil.copyfile(observer, project / "src/main.rs")
        shutil.copyfile(root / "trillionnium/Cargo.lock", project / "Cargo.lock")
        if env.get("SSL_CERT_FILE"):
            env["CARGO_HTTP_CAINFO"] = env["SSL_CERT_FILE"]
        env["CARGO_NET_OFFLINE"] = "false"
        command(output, "fetch-original-lock", [cargo, "fetch", "--locked", "--manifest-path", root / "trillionnium/Cargo.toml"], root, env)
        env["CARGO_NET_OFFLINE"] = "true"
        metadata = json.loads(command(output, "resolve-observer", [cargo, "metadata", "--offline", "--format-version=1"], project, env))
        nodes = {row["id"]: row for row in metadata["resolve"]["nodes"]}
        source_packages = [p for p in metadata["packages"] if p["source"] is None]
        for package in source_packages:
            if package["name"] != "trnm-original-settlement-observer-v42":
                require(Path(package["manifest_path"]).resolve().is_relative_to(root), "Nonoriginal path dependency")
            if package["name"] == "trnm-service-settlement":
                require(nodes[package["id"]]["features"] == ["default"], "Reference M12 enabled a native replacement")
        registry = registry_snapshot(metadata, locked, cargo_home)
        save(output / "registry-before.json", registry)
        generated = {path: identity(path) for path in
                     (project / "src/main.rs", project / "Cargo.toml", project / "Cargo.lock")}
        require(generated[project / "src/main.rs"] == identity(observer), "Generated caller differs from the captured observer")
        captured.update(generated)
        command(output, "locked-metadata", [cargo, "metadata", "--locked", "--offline", "--format-version=1"], project, env)
        built = command(output, "build", [cargo, "build", "--locked", "--offline", "--message-format=json-render-diagnostics"], project, env)
        messages = [json.loads(line) for line in built.splitlines() if line.startswith(b"{")]
        artifacts = [row for row in messages if row.get("reason") == "compiler-artifact"]
        executables = [Path(row["executable"]) for row in artifacts if row.get("executable")]
        require(len(executables) == 1 and executables[0].is_relative_to(output / "target"), "Original observer executable is ambiguous")
        executable = executables[0]
        compiled, compiled_caller = set(), set()
        for dep in (output / "target").rglob("*.d"):
            for line in dep.read_text().replace("\\\n", "").splitlines():
                if ": " not in line:
                    continue
                for value in shlex.split(line.split(": ", 1)[1]):
                    path = Path(value)
                    if not path.is_absolute():
                        path = project / path
                    if path.is_absolute() and path.is_relative_to(root):
                        relative = path.relative_to(root).as_posix()
                        require(relative in original and identity(path) == {k: original[relative][k] for k in ("bytes", "sha256")},
                                "Actual compiled original input was not captured")
                        compiled.add(relative)
                    elif path.is_relative_to(project):
                        require(path in generated and identity(path) == generated[path],
                                "Actual compiled caller input was not captured")
                        compiled_caller.add(path.relative_to(project).as_posix())
        require(any(name.endswith("native_generation_budget_v2.rs") for name in compiled), "Actual original public source missing from dep-info")
        require("src/main.rs" in compiled_caller, "Actual original caller is missing from dep-info")
        save(output / "actual-compiled-original-inputs.json", {name: original[name] for name in sorted(compiled)})
        executable_identity = identity(executable)
        observed = command(output, "observe", [executable, output / "databases"], project, env,
                           data=fixtures, timeout=180)
        rows = [json.loads(line) for line in observed.splitlines()]
        require([row["name"] for row in rows] == names, "Original result case inventory or order differs")
        for row, fixture in zip(rows, fixture_rows, strict=True):
            complete_wire = bytes.fromhex(fixture["exact_wire"])
            require(row["checked_wire_lengths"] == ([len(complete_wire)] if 18 in row["callbacks"] else []),
                    row["name"] + ": original owner did not validate the full wire")
            if row["status"] == 0:
                require(type(row["decision"]) is int and row["decision"] in (0, 1, 2)
                        and len(bytes.fromhex(row["packet"])) == 80,
                        row["name"] + ": original public decision packet differs")
            else:
                require(row["status"] == 1 and row["decision"] is None and row["packet"] is None,
                        row["name"] + ": refused original call returned a success decision")
        require(identity(executable) == executable_identity, "Original executed image changed")
        require(source_snapshot(root) == original, "Original source changed during build or execution")
        require(registry_snapshot(metadata, locked, cargo_home) == registry, "Original registry changed during execution")
        require(all(identity(path) == expected for path, expected in captured.items()), "An observer input changed during execution")
        result.update(original_public_method_executed=True, source_interval_unchanged=True,
                      registry_interval_unchanged=True, cases=len(rows), executable={"path": str(executable), **executable_identity},
                      observations={"path": str(output / "observe.stdout"), **identity(output / "observe.stdout")},
                      fixtures={"path": str(args.input.resolve()), **identity(args.input)},
                      observer=identity(observer), actual_original_source_files=len(compiled),
                      caller_inputs_captured=True, observer_project=str(project),
                      original_owner_complete_wire_validated=True,
                      caller_input_sha256={path.relative_to(project).as_posix(): value for path, value in generated.items()},
                      actual_compiled_caller=sorted(compiled_caller),
                      actual_registry_packages=len({row["package_id"] for row in artifacts if row["package_id"] in registry}),
                      resolved_registry_packages=len(registry), rust_commit=RUST,
                      tools={name: identity(cargo.with_name(name)) for name in ("cargo", "rustc", "clippy-driver")},
                      build_profiles=[row["profile"] for row in artifacts if row.get("executable")],
                      explicit_environment={key: env[key] for key in ("CARGO_HOME", "RUSTC", "CARGO_BUILD_JOBS", "CARGO_INCREMENTAL", "CARGO_TARGET_DIR", "CARGO_NET_OFFLINE")})
        command(output, "clippy", [cargo.with_name("cargo-clippy"), "clippy", "--locked", "--offline", "--all-targets", "--", "-D", "warnings"], project, env)
        require(source_snapshot(root) == original and registry_snapshot(metadata, locked, cargo_home) == registry,
                "Original source or registry changed during Clippy")
        require(all(identity(path) == expected for path, expected in captured.items()), "Observer inputs changed during Clippy")
        result.update(status="ORIGINAL_PUBLIC_SETTLEMENT_EXECUTED", strict_clippy_passed=True)
    except BaseException as error:
        result.update(status="FAIL", failure=repr(error))
        raise
    finally:
        save(output / "result.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--cargo", type=Path, required=True)
    parser.add_argument("--cargo-home", type=Path, required=True)
    report = run(parser.parse_args())
    print(json.dumps({key: report[key] for key in ("status", "cases", "original_public_method_executed", "strict_clippy_passed")}))
