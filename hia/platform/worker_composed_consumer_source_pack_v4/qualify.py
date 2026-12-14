"""Build and inspect the extracted five-owner Worker without Git or an HIA compiler."""
from __future__ import annotations

import argparse
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import time
import tomllib
import traceback

from . import contract as c, pack

SCHEMA = "trnm.worker-composed-consumer-carrier-build-qualification.v4"
RUST_NEEDED = ("libgcc_s.so.1", "libc.so.6", "ld-linux-x86-64.so.2")


def cargo_context(workspace, env):
    """Retain the original refusal of ambient Cargo and Rust overrides."""
    c.require(workspace.is_absolute() and workspace.resolve(strict=True) == workspace,
              "Noncanonical isolated Cargo workdir")
    cargo_home = Path(env["CARGO_HOME"])
    c.require(cargo_home.is_absolute() and cargo_home.resolve(strict=True) == cargo_home,
              "Noncanonical Cargo home")
    for root in (cargo_home, *(path / ".cargo" for path in (workspace, *workspace.parents))):
        c.require(not root.is_symlink(), "Linked Cargo configuration directory")
        for name in ("config", "config.toml"):
            path = root / name
            c.require(not path.exists() and not path.is_symlink(), "Ambient Cargo configuration is not qualified")
    overrides = {"RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER",
                 "CARGO_BUILD_RUSTC", "CARGO_BUILD_RUSTC_WRAPPER", "CARGO_BUILD_RUSTC_WORKSPACE_WRAPPER",
                 "CARGO_BUILD_RUSTFLAGS", "CARGO_BUILD_TARGET"}
    for key, value in env.items():
        targeted = key.startswith("CARGO_TARGET_") and key.endswith(("_RUSTFLAGS", "_LINKER", "_RUNNER"))
        profile = key.startswith("CARGO_PROFILE_") and key != "CARGO_PROFILE_DEV_DEBUG"
        c.require(not (value and (key in overrides or targeted or profile)), "Unqualified Cargo override: " + key)


class Commands:
    def __init__(self, output, carrier, parameters):
        self.output, self.carrier, self.parameters = Path(output), carrier, parameters
        self.output.mkdir(parents=True, exist_ok=False)
        self.records = []
        self.expected = pack.verify_directory(carrier, **parameters)

    def fence(self):
        c.require(pack.verify_directory(self.carrier, **self.parameters) == self.expected,
                  "Delivered source/tool/native inspection domain changed")

    def run(self, name, argv, *, env, cwd, timeout):
        c.common.canonical(name)
        folder = self.output / (str(len(self.records)).zfill(3) + "-" + name)
        folder.mkdir(exist_ok=False)
        self.fence()
        args = list(map(str, argv))
        tool = Path(shutil.which(args[0], path=env.get("PATH")) or args[0]).resolve(strict=True)
        args[0] = str(tool)
        before = c.identity(tool.read_bytes())
        started = time.monotonic()
        code, expired, stdout, stderr = None, False, b"", b""
        try:
            process = subprocess.run(args, cwd=cwd, env=env, capture_output=True, timeout=timeout)
            code, stdout, stderr = process.returncode, process.stdout, process.stderr
        except subprocess.TimeoutExpired as error:
            expired, stdout, stderr = True, error.stdout or b"", error.stderr or b""
        finally:
            (folder / "stdout.raw").write_bytes(stdout)
            (folder / "stderr.raw").write_bytes(stderr)
            row = {"name": name, "directory": folder.name, "argv": args, "cwd": str(cwd),
                   "exit_code": code, "timed_out": expired, "timeout_seconds": timeout,
                   "seconds": time.monotonic() - started, "stdout": c.identity(stdout),
                   "stderr": c.identity(stderr), "tool_before": before,
                   "tool_after": c.identity(tool.read_bytes())}
            c.save(folder / "command.json", row)
            self.records.append(row)
        self.fence()
        c.require(row["tool_before"] == row["tool_after"], "Build command executable changed")
        c.require(code == 0 and not expired, "Delivered build command failed: " + str(folder))
        return subprocess.CompletedProcess(args, code, stdout, stderr)


def fixed_toolchain(commands, rustc, cargo_home, target, workspace):
    rustc, cargo_home = Path(rustc), Path(cargo_home)
    c.require(rustc.is_absolute() and rustc.is_file() and not rustc.is_symlink(),
              "Select the actual pinned Rust compiler")
    path_directory = commands.output.parent / "build-tools"
    path_directory.mkdir(exist_ok=False)
    allowed = {}
    for name in ("ar", "as", "bash", "cc", "c++", "gcc", "g++", "ld", "nm", "objcopy",
                 "pkg-config", "ranlib", "readelf", "sh", "strip", "uname"):
        executable = Path("/usr/bin") / name
        if executable.exists():
            actual = executable.resolve(strict=True)
            (path_directory / name).symlink_to(actual)
            allowed[name] = {"path": str(actual), **c.identity(actual.read_bytes())}
    c.require({"ar", "as", "cc", "ld", "nm", "objcopy", "ranlib", "readelf", "sh"} <= set(allowed),
              "The explicit host linker and inspection tool closure is incomplete")
    c.save(commands.output.parent / "build-tools.json", allowed)
    environment = {key: value for key, value in os.environ.items()
                   if key not in ("LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH", "PYTHONPATH")
                   and not key.startswith(("HIA_", "GIT_"))
                   and not (key.startswith("TRNM_") and (key.endswith("_PROFILE") or key == "TRNM_HIA_RUSTC"))}
    environment.update(LC_ALL="C", LANG="C", LANGUAGE="C", PYTHONDONTWRITEBYTECODE="1",
                       CARGO_HOME=str(cargo_home), CARGO_NET_OFFLINE="true",
                       PATH=str(rustc.parent) + ":" + str(path_directory))
    c.require(shutil.which("git", path=environment["PATH"]) is None
              and shutil.which("native-compiler", path=environment["PATH"]) is None,
              "Portable build PATH includes Git or an HIA native compiler")
    version = commands.run("pinned-rust-version", [rustc, "-Vv"], env=environment, cwd=workspace, timeout=10).stdout
    c.require(("commit-hash: " + c.input_pin()["rust_toolchain_commit"] + "\n").encode() in version
              and b"release: 1.95.0\n" in version and b"host: x86_64-unknown-linux-gnu\n" in version,
              "Wrong paired Rust compiler or host")
    sysroot = Path(commands.run("pinned-rust-sysroot", [rustc, "--print", "sysroot"],
                               env=environment, cwd=workspace, timeout=10).stdout.decode().strip())
    c.require(rustc == sysroot / "bin/rustc", "Compiler does not belong to its selected pinned toolchain")
    cargo = sysroot / "bin/cargo"
    c.require(commands.run("paired-cargo-version", [cargo, "--version"],
                           env=environment, cwd=workspace, timeout=10).stdout.startswith(b"cargo 1.95.0 "),
              "Wrong paired Cargo")
    environment.update(RUSTC=str(rustc), RUSTDOC=str(sysroot / "bin/rustdoc"),
                       CARGO_BUILD_JOBS="2", CARGO_INCREMENTAL="0", CARGO_PROFILE_DEV_DEBUG="0",
                       CARGO_TARGET_DIR=str(target), LD_LIBRARY_PATH=str(sysroot / "lib"))
    environment[c.PROFILE] = c.PROFILE_VALUE
    cargo_context(workspace, environment)
    return cargo, environment


def registry_inputs(metadata, lock, directory):
    """Bind every actual cached source byte to its original locked crate archive."""
    rows = {(row["name"], row["version"]): row for row in tomllib.loads(lock.decode())["package"]}
    result = {}
    for package in metadata["packages"]:
        if package["source"] is None:
            continue
        c.require(package["source"].startswith("registry+"), "A delivered dependency is not a locked registry crate")
        row = rows[(package["name"], package["version"])]
        source = Path(package["manifest_path"]).parent
        label = package["name"] + "-" + package["version"]
        archive = source.parents[2] / "cache" / source.parent.name / (label + ".crate")
        packed = archive.read_bytes()
        c.require(sha256(packed).hexdigest() == row["checksum"], "Original locked crate archive differs: " + label)
        files = {}
        with tarfile.open(fileobj=io.BytesIO(packed), mode="r:gz") as stream:
            for member in stream:
                if member.isdir():
                    continue
                c.require(member.isfile() and member.name.startswith(label + "/"), "Unexpected original crate member")
                relative = member.name[len(label) + 1:]
                c.common.canonical(relative)
                target = source / relative
                c.require(not target.is_symlink() and relative not in files, "Invalid or repeated cached crate member")
                raw = stream.extractfile(member).read()
                c.require(target.read_bytes() == raw, "Original cached source differs: " + label + "/" + relative)
                files[relative] = sha256(raw).hexdigest()
        actual = {path.relative_to(source).as_posix() for path in source.rglob("*") if path.is_file()}
        c.require(actual - {".cargo-checksum.json", ".cargo-ok"} == set(files), "Unexpected cached source file: " + label)
        retained = directory / (label + ".crate")
        if not retained.exists():
            retained.write_bytes(packed)
        c.require(retained.read_bytes() == packed, "Retained crate archive changed")
        result[label] = {"archive_sha256": sha256(packed).hexdigest(), "files": files}
    c.require(len(result) == 157, "The complete original locked registry roster differs")
    return result


def inspect_delivered(path, carrier):
    from hia.platform.worker_ingress_consumer_v4 import native

    value = c.common.unique_json(c.read(carrier / "selected", c.transform.ARTIFACT_ROOT + "manifest.json"))
    directory = carrier / "derived/native"
    inputs = c.inspection_inputs(directory, value)
    tools = set(pack.tool_names())
    for name, module in tuple(sys.modules.items()):
        if not name.startswith("hia.") or getattr(module, "__file__", None) is None:
            continue
        file = Path(module.__file__).resolve(strict=True)
        c.require(file.is_relative_to(c.ROOT) and file.relative_to(c.ROOT).as_posix() in tools,
                  "Inspection imported a program outside the authenticated K tool closure: " + name)
    before = c.identity(Path(path).read_bytes())
    observations = {}
    for role in c.ROLES:
        observations[role] = native.COMPONENTS[role].inspect_consumer(
            path, directory / role, expected_needed=RUST_NEEDED, expected_runpaths=())
        c.require(observations[role]["artifact"] == before == c.identity(Path(path).read_bytes()),
                  "The final delivered Worker changed between native-owner inspections")
    c.require(observations["private"]["exactly_one_private_context_and_cache"]
              and len(observations["private"]["genuine_hia_text"]) == 11
              and observations["ingress"]["exactly_one_ingress_reader_cache"]
              and observations["ingress"]["all_six_complete_native_texts_compared"]
              and observations["replace"]["all_complete_native_texts_compared"]
              and observations["flush"]["complete_native_objects"] == 1
              and observations["task_lock"]["all_complete_native_texts_compared"]
              and observations["task_lock"]["exactly_one_task_lock_file_cache"]
              and observations["task_lock"]["original_static_archive_unchanged"],
              "Delivered Worker does not retain all five complete native owners")
    c.require(len(value["native"]["defined_globals"]) == 79 and value["native"]["native_object_count"] == 32,
              "Delivered complete native roster differs")
    return {"schema": SCHEMA + ".final-elf", "status": "PASS", "artifact": before, **observations,
            "native_inspection_inputs": inputs, "native_object_count": 32,
            "defined_globals": value["native"]["defined_globals"], "public": value["native"]["public"],
            "same_final_executable_inspected": True, "original_manifest_paths_rewritten": False,
            "worker_runtime_accepted": False, "constructor_runtime_accepted": False}


def qualify(carrier, output, target, rustc, cargo_home, **parameters):
    carrier, output, target = (Path(path).resolve() for path in (carrier, output, target))
    c.require(c.ROOT == carrier / "tools" and Path.cwd().resolve() == c.ROOT,
              "Run the build from the authenticated extracted tools directory")
    c.require(not output.exists() and not target.exists()
              and not output.is_relative_to(carrier) and not target.is_relative_to(carrier)
              and not output.is_relative_to(target) and not target.is_relative_to(output),
              "Use fresh separate build output and Cargo target directories")
    c.require(not any(path.name == ".git" for path in carrier.rglob("*")), "Extracted carrier contains Git metadata")
    output.mkdir(parents=True)
    target.mkdir(parents=True)
    result = {"schema": SCHEMA, "status": "FAIL", "parameters": parameters,
              "worker_runtime_executed": False, "all_retained_worker_tests_executed": False,
              "worker_runtime_accepted": False, "constructor_runtime_accepted": False,
              "production_activation": False, "hia_compiler_invoked": False}
    commands = None
    try:
        commands = Commands(output / "commands", carrier, parameters)
        workspace = carrier / "selected/trillionnium"
        agent = workspace / "crates/trnm-worker-agent"
        cargo, env = fixed_toolchain(commands, rustc, cargo_home, target, workspace)
        keys = ("PATH", "CARGO_HOME", "CARGO_NET_OFFLINE", "CARGO_BUILD_JOBS", "CARGO_INCREMENTAL",
                "CARGO_PROFILE_DEV_DEBUG", "CARGO_TARGET_DIR", "RUSTC", "RUSTDOC", "LD_LIBRARY_PATH",
                "LC_ALL", "LANG", "LANGUAGE", c.PROFILE)
        c.save(output / "build-environment.json", {key: env[key] for key in keys if key in env})
        c.require(not any(key.startswith("HIA_") for key in env)
                  and {key: value for key, value in env.items() if key.startswith("TRNM_") and key.endswith("_PROFILE")}
                  == {c.PROFILE: c.PROFILE_VALUE}, "Delivered build selected an unqualified native environment")
        metadata_raw = commands.run("selected-locked-metadata", [cargo, "metadata", "--locked", "--offline",
            "--format-version=1", "--manifest-path", workspace / "Cargo.toml", "--features", "trnm-worker-agent/" + c.FEATURE],
            env=env, cwd=workspace, timeout=60).stdout
        metadata = json.loads(metadata_raw)
        c.require(metadata["workspace_root"] == str(workspace) and len(metadata["workspace_members"]) == 28,
                  "Delivered exact workspace graph differs")
        lock = c.read(carrier / "selected", "trillionnium/Cargo.lock")
        registry = output / "registry"
        registry.mkdir()
        before = registry_inputs(metadata, lock, registry)
        c.save(output / "registry-before.json", before)
        built = commands.run("selected-worker-from-carrier", [cargo, "build", "--locked", "--offline",
            "--manifest-path", workspace / "Cargo.toml", "--target-dir", target, "-p", "trnm-worker-agent",
            "--bin", "trnm-worker-agent", "--features", c.FEATURE, "--message-format=json"],
            env=env, cwd=workspace, timeout=240)
        events = [json.loads(line) for line in built.stdout.splitlines()]
        c.require(events and events[-1] == {"reason": "build-finished", "success": True}, "Delivered build did not finish")
        found = [event for event in events if event.get("reason") == "compiler-artifact"
                 and event.get("manifest_path") == str(agent / "Cargo.toml") and event.get("executable")]
        c.require(len(found) == 1 and found[0]["target"]["name"] == "trnm-worker-agent"
                  and found[0]["target"]["kind"] == ["bin"] and found[0]["features"] == [c.FEATURE]
                  and found[0]["target"]["src_path"] == str(agent / "src/main.rs")
                  and not found[0]["profile"]["test"] and not found[0]["fresh"], "Unexpected or cached delivered Worker")
        binary = Path(found[0]["executable"]).resolve(strict=True)
        c.require(binary.is_relative_to(target), "Delivered Worker escaped the fresh Cargo target")
        artifact = output / "selected-worker-from-carrier"
        shutil.copyfile(binary, artifact)
        inspected = inspect_delivered(artifact, carrier)
        c.save(output / "final-worker.json", inspected)
        cargo_context(workspace, env)
        commands.run("selected-workspace-fmt", [cargo, "fmt", "--manifest-path", workspace / "Cargo.toml", "--all", "--", "--check"],
                     env=env, cwd=workspace, timeout=60)
        cargo_context(workspace, env)
        commands.run("selected-strict-clippy", [cargo, "clippy", "--locked", "--offline", "--manifest-path", workspace / "Cargo.toml",
            "--target-dir", target, "-p", "trnm-worker-agent", "--features", c.FEATURE, "--all-targets", "--", "-D", "warnings"],
            env=env, cwd=workspace, timeout=240)
        after = registry_inputs(metadata, lock, registry)
        c.save(output / "registry-after.json", after)
        c.require(before == after, "Delivered locked registry sources changed")
        commands.fence()
        result.update(status="PASS", selected_source_pack_build_accepted=True, selected_worker_built=True,
                      final_worker=inspected, native_objects=32, native_globals=79,
                      source_carrier=commands.expected, registry_sources_unchanged=True,
                      git_metadata_present_in_payload=False, locked_workspace_packages=28,
                      locked_registry_packages=len(before), hia_compile_environment_absent=True)
    except Exception as error:
        result.update(status="FAIL", failure=repr(error), selected_source_pack_build_accepted=False)
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        if commands is not None:
            try:
                commands.fence()
            except Exception as error:
                result.update(status="FAIL", source_failure=repr(error), selected_source_pack_build_accepted=False)
            result["commands"] = commands.records
        c.save(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("carrier", "output", "target-dir", "rustc", "cargo-home"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    for role in ("reference", "candidate", "constructor"):
        parser.add_argument("--" + role + "-head", required=True)
    args = parser.parse_args()
    parameters = {role + "_head": getattr(args, role + "_head") for role in ("reference", "candidate", "constructor")}
    parameters["manifest_sha256"] = args.manifest_sha256
    result = qualify(args.carrier, args.output, args.target_dir, args.rustc, args.cargo_home, **parameters)
    print(json.dumps({key: result[key] for key in ("schema", "status", "selected_source_pack_build_accepted", "failure")
                      if key in result}, sort_keys=True))
    raise SystemExit(0 if result["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
