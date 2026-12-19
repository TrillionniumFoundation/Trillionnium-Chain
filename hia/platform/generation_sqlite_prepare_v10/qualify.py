"""Actual Node-owner differential for the normal v10 HIA prepare make core.

HIA owns statement encoding, identity, complete journal folding, admission,
Prepare/Replay, and event/root construction. The qualification transport keeps
the real SQLite transaction and real Node owner in Rust. It does not retire
those external boundaries or qualify a live recovery fence.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import tomllib
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from hia.tests.native_support import NativeModule, unlinked_path

CORE = HERE / "core.hepta"
HISTORY = ROOT / "hia/platform/generation_sqlite_readback_v8/core.hepta"
REFERENCE = ROOT / "hia/tests/rust_generation_sqlite_prepare_v10_reference.rs"
TEST = ROOT / "hia/tests/test_settlement_generation_sqlite_prepare_v10.py"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
CASE_NAMES = (
    "prepare_reserved", "replay_prepared", "prepare_receipt", "prepare_wide_fields",
    "replay_after_other_records", "replay_cancelled_record",
    "replay_closed_native_source", "replay_receipt_cold_owner",
)
MODES = (1, 0, 1, 1, 0, 0, 0, 0)


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def file_identity(path):
    return identity(unlinked_path(path).read_bytes())


def save(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


class Commands:
    def __init__(self, output):
        self.directory = output / "commands"
        self.directory.mkdir()
        self.rows = []

    def __call__(self, command, *, timeout=60, env=None):
        argv = [os.fspath(value) for value in command]
        label = f"{len(self.rows):03d}"
        started = time.monotonic()
        stdout = stderr = b""
        code = None
        problem = None
        timed_out = False
        try:
            result = subprocess.run(argv, cwd=ROOT, capture_output=True,
                                    stdin=subprocess.DEVNULL, timeout=timeout, env=env)
            stdout, stderr, code = result.stdout, result.stderr, result.returncode
        except subprocess.TimeoutExpired as error:
            stdout, stderr = error.stdout or b"", error.stderr or b""
            timed_out, problem = True, error
        except BaseException as error:
            problem = error
        finally:
            (self.directory / (label + ".stdout.raw")).write_bytes(stdout)
            (self.directory / (label + ".stderr.raw")).write_bytes(stderr)
            row = {
                "argv": argv, "cwd": str(ROOT), "timeout_seconds": timeout,
                "returncode": code, "timed_out": timed_out,
                "seconds": time.monotonic() - started,
                "stdout": identity(stdout), "stderr": identity(stderr),
                "stdout_path": "commands/" + label + ".stdout.raw",
                "stderr_path": "commands/" + label + ".stderr.raw",
            }
            if problem is not None:
                row["exception"] = repr(problem)
            if env is not None:
                row["selected_environment"] = {
                    key: env[key] for key in (
                        "RUSTC", "CARGO_HOME", "CARGO_BUILD_JOBS", "CARGO_INCREMENTAL",
                        "CARGO_PROFILE_DEV_DEBUG", "TMPDIR",
                    ) if key in env
                }
            self.rows.append(row)
            save(self.directory / (label + ".json"), row)
        if problem is not None:
            raise problem
        result.check_returncode()
        return result


def source_snapshot(execute):
    frozen = json.loads((HERE / "frozen-inputs.json").read_bytes())
    require(frozen["schema"] == "trnm.generation-prepare-make-frozen-inputs.v10",
            "unexpected frozen input schema")
    sources = {}
    for name, pin in frozen["files"].items():
        actual = file_identity(ROOT / name)
        require(actual == {key: pin[key] for key in ("bytes", "sha256")},
                "frozen input changed: " + name)
        sources[name] = actual

    original = (ROOT / "hia/src/service_settlement/generation_event_root_v2.hepta").read_bytes()
    expected = (b"hia-asm.v1 hepta.hia.program.v8 trnm_generation_prepare_event_root_binding_v10\n"
                + original.split(b"\n", 1)[1].replace(b"fn f0(", b"fn gp10_event_hash(", 1))
    require((HERE / "event_root_binding.hepta").read_bytes() == expected,
            "event root binding is not the exact original function rename")

    manifest = json.loads((ROOT / "hia/components.json").read_bytes())
    for fragment in (
        ROOT / "hia/platform/generation_sqlite_readback_v8/component-fragment.json",
        HERE / "component-fragment.json",
    ):
        for name, includes in json.loads(fragment.read_bytes()).items():
            require(manifest["includes"].get(name) == includes, "unregistered exact component: " + name)

    own = [path for path in HERE.rglob("*") if path.is_file() and "__pycache__" not in path.parts]
    own += [REFERENCE, TEST, ROOT / "hia/components.json", ROOT / "hia/toolchain.lock.json"]
    # Capture the build harness as well as each fixed runtime input.
    own += list((ROOT / "hia/tools").glob("*.py"))
    for path in sorted(set(own)):
        sources[path.relative_to(ROOT).as_posix()] = file_identity(path)

    # The actual oracle is the complete retained Rust tree at this anchor.
    # No reconstruction of a subset of its State or Node business logic.
    tree = execute(["git", "rev-parse", "HEAD:trillionnium"]).stdout.decode().strip()
    require(tree == frozen["rust_tree"], "original Rust tree is not the pinned tree")
    execute(["git", "diff", "--quiet", frozen["anchor"], "--",
             "trillionnium", "rust-toolchain.toml", ".cargo"])
    names = execute(["git", "ls-files", "-z", "--",
                     "trillionnium", "rust-toolchain.toml", ".cargo"]).stdout.split(b"\0")
    for raw in names:
        if raw:
            name = os.fsdecode(raw)
            sources[name] = file_identity(ROOT / name)
    extras = execute(["git", "ls-files", "--others", "--exclude-standard", "--",
                      "trillionnium", ".cargo"]).stdout
    require(not extras, "untracked original Rust build input")
    return sources


def original_reference(output, execute):
    rustc = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    cargo = os.environ.get("TRNM_HIA_CARGO", "cargo")
    channel = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = execute([rustc, "--version", "--verbose"]).stdout.decode()
    require(version.split()[1] == channel, "actual pinned Rust is required")
    cargo_version = execute([cargo, "--version"]).stdout.decode()
    require(cargo_version.split()[1] == channel, "actual pinned Cargo is required")
    tools = {}
    for name, command in (("rustc", rustc), ("cargo", cargo)):
        found = shutil.which(command)
        require(found is not None, "missing selected original tool: " + name)
        tools[name] = {"path": str(Path(found).resolve(strict=True)),
                       **file_identity(Path(found).resolve(strict=True))}
    # This new normal gate has its own fresh Node target. The pre-existing
    # two-package locked_cargo_target allowlist is deliberately left unchanged.
    target = output / "cargo-target"
    target.mkdir()
    env = {**os.environ, "RUSTC": rustc, "CARGO_BUILD_JOBS": "1",
           "CARGO_INCREMENTAL": "0", "CARGO_PROFILE_DEV_DEBUG": "0"}
    config_inputs = {}
    cargo_home = Path(env.get("CARGO_HOME", str(Path.home() / ".cargo"))).absolute()
    roots = {cargo_home, *(path / ".cargo" for path in (ROOT, *ROOT.parents))}
    for directory in roots:
        for name in ("config", "config.toml"):
            path = directory / name
            if path.exists():
                config_inputs[str(path)] = file_identity(path)
    before_env = hashlib.sha256(json.dumps(env, sort_keys=True).encode()).hexdigest()
    result = execute([
        cargo, "build", "--locked", "--offline", "--manifest-path",
        ROOT / "trillionnium/Cargo.toml", "--target-dir", target,
        "--lib", "-p", "trnm-pon-node", "--message-format=json",
    ], timeout=900, env=env)
    events = [json.loads(line) for line in result.stdout.splitlines()]
    require(events and events[-1].get("reason") == "build-finished"
            and events[-1].get("success") is True, "original Node Cargo build did not finish")
    require(any(event.get("reason") == "compiler-artifact"
                and event.get("target", {}).get("name") == "trnm_pon_node"
                and event.get("fresh") is False for event in events),
            "fresh original Node build evidence is missing")

    def artifact(value):
        path = unlinked_path(value)
        require(path.is_relative_to(target), "Cargo artifact outside fresh private target")
        return path

    def library(name):
        candidates = [event for event in events if event.get("reason") == "compiler-artifact"
                      and event["target"]["name"] == name
                      and event["target"]["kind"] == ["lib"] and not event["profile"]["test"]]
        require(len(candidates) == 1, "ambiguous original library: " + name)
        event = candidates[0]
        paths = [artifact(path) for path in event["filenames"] if path.endswith(".rlib")]
        require(len(paths) == 1, "missing actual original rlib: " + name)
        return paths[0], event

    names = ("trnm_pon_node", "trnm_service_settlement", "trnm_crypto_primitives",
             "trnm_mvcc_fee", "trnm_protocol", "borsh", "rusqlite", "serde_json", "libc", "hex")
    libraries = {name: library(name) for name in names}
    node, node_event = libraries["trnm_pon_node"]
    require(Path(node_event["target"]["src_path"]) == ROOT / "trillionnium/crates/trnm-pon-node/src/lib.rs"
            and node_event["features"] == ["default"], "unexpected original Node library")
    dependency = target / "debug/deps"
    unlinked_path(dependency, directory=True)
    native_paths = set()
    static_libraries = {}
    sqlite = []
    for event in events:
        if event.get("reason") != "build-script-executed":
            continue
        if event["package_id"].endswith("libsqlite3-sys@0.39.1"):
            sqlite.append(event)
        for linked in event["linked_paths"]:
            require(linked.startswith("native="), "unexpected original native search path")
            directory = unlinked_path(linked[7:], directory=True)
            require(directory.is_relative_to(target), "native output outside fresh target")
            native_paths.add(linked)
            for path in directory.glob("*.a"):
                static_libraries[str(path.relative_to(target))] = file_identity(path)
    require(len(sqlite) == 1 and sqlite[0]["linked_libs"] == ["static=sqlite3"]
            and len(sqlite[0]["linked_paths"]) == 1,
            "locked bundled SQLite build evidence differs")
    sqlite_dir = Path(sqlite[0]["linked_paths"][0][7:])
    sqlite_library = file_identity(sqlite_dir / "libsqlite3.a")
    reference = output / "original-node-prepare-reference"
    command = [rustc, "--edition=2024", "-Dwarnings", "-C", "debuginfo=0",
               "-L", "dependency=" + str(dependency)]
    for name, (path, _) in libraries.items():
        command += ["--extern", name + "=" + str(path)]
    for linked in sorted(native_paths):
        command += ["-L", linked]
    execute([*command, REFERENCE, "-o", reference], timeout=180, env=env)
    require(hashlib.sha256(json.dumps(env, sort_keys=True).encode()).hexdigest() == before_env,
            "selected original build environment changed")
    for path, expected in config_inputs.items():
        require(file_identity(path) == expected, "Cargo configuration changed during the build")
    record = {
        "rustc_version": version, "cargo_version": cargo_version,
        "tools": tools, "cargo_configuration_inputs": config_inputs,
        "reference": file_identity(reference), "reference_path": reference.name,
        "fresh_original_node_build": True, "cargo_locked": True, "cargo_offline": True,
        "cargo_build_jobs": 1, "cargo_incremental": False, "dev_debuginfo": 0,
        "libraries": {name: {"artifact": str(path.relative_to(target)), **file_identity(path)}
                      for name, (path, _) in libraries.items()},
        "native_libraries": static_libraries, "bundled_sqlite": sqlite_library,
        "target_removed_after_reference_link": True,
    }
    # Only this gate's fresh build products are removed. The actual executable,
    # complete compiler event stream, versions and artifact hashes are retained.
    shutil.rmtree(target)
    return reference, record


def validate_report(value):
    require(value["schema"] == "trnm.generation-prepare-make-normal.v10"
            and value["result"] == "NORMAL_CORE_PASS", "native driver did not pass")
    rows = value["cases"]
    require(tuple(row["case"] for row in rows) == CASE_NAMES, "normal public operation roster changed")
    require(tuple(row["mode_from_native"] for row in rows) == MODES
            and tuple(row["mode_from_original_public_journal_delta"] for row in rows) == MODES,
            "actual public Prepare/Replay outcomes differ")
    for row, mode in zip(rows, MODES):
        require(row["actual_owner_actions"] == ([1, 2, 3] if mode else [3]),
                "actual owner callback order differs")
        require(row["native_make_calls"] == (4 if mode else 2), "actual HIA stage count differs")
        require(row["all_nine_fields_equal"] and row["actual_public_prepare"]
                and row["actual_node_owner"], "full original normal comparison missing")
        require(not row["node_owner_migrated"] and not row["physical_carrier_migrated"],
                "retained owner or carrier was mislabeled")
    require(value["native_make_calls"] == 22
            and value["native_complete_history_validation_calls"] == 16
            and value["actual_original_public_prepare_calls"] == 8,
            "normal actual call census differs")
    require(value["actual_node_owner_calls"] == value["actual_original_owner_calls"] == 14,
            "normal actual owner census differs")
    require(value["proof_callbacks_executed"] == 0
            and value["candidate_calls_completed_before_original_prepare"],
            "unexpected proof callback or original result feedback")
    require(value["core_uses_true_same_write_lock_in_this_normal_transport"]
            and value["rust_node_owner_and_sqlite_transport_retained"]
            and not value["production_activation"]
            and not value["live_v3_recovery_fence_qualified"],
            "qualification scope or real owner boundary differs")


def qualify(output):
    output = Path(output)
    require(output.is_absolute() and not output.exists() and not output.is_symlink(),
            "evidence directory must be absolute and fresh")
    output.mkdir(parents=True)
    started = time.monotonic()
    report = {
        "schema": "trnm.generation-prepare-make-normal-gate.v10", "status": "RUNNING",
        "scope": "normal-hia-prepare-make-core-with-actual-node-owner",
        "full_public_api_migrated": False, "node_owner_migrated": False,
        "sqlite_physical_carrier_migrated": False, "live_recovery_fence_qualified": False,
        "all_error_equivalence": False, "fault_injection": False, "stress_or_fuzz": False,
        "host_prepare_decision_proxy": False, "production_activation": False,
        "backends": {}, "commands": [],
    }
    commands = Commands(output)
    try:
        require(not sys.flags.optimize and os.environ.get("PYTHONOPTIMIZE") in (None, "", "0"),
                "normal qualification refuses optimized Python")
        compiler = os.environ.get("HIA_NATIVE_COMPILER")
        require(compiler and os.environ.get("HIA_NATIVE_COMPILER_SHA256") == COMPILER_SHA256,
                "explicit pinned actual HIA compiler required")
        require(file_identity(compiler)["sha256"] == COMPILER_SHA256, "HIA compiler bytes differ")
        report["compiler"] = {"path": compiler, **file_identity(compiler)}
        report["source_before"] = source_snapshot(commands)
        report["git_before"] = commands(["git", "rev-parse", "HEAD", "HEAD^{tree}"]).stdout.decode().splitlines()
        reference, original = original_reference(output, commands)
        report["original"] = original
        for backend in ("selfhost", "direct"):
            with (NativeModule(CORE, byte_exports=("f0",), backend=backend) as image,
                  NativeModule(HISTORY, byte_exports=("f0",), backend=backend) as history):
                saved = output / (backend + ".so")
                shutil.copyfile(image.library, saved)
                require(file_identity(saved)["sha256"] == image.artifact_sha256,
                        "retained native image differs")
                save(output / (backend + "-build.json"), image.receipt)
                history_saved = output / (backend + "-history.so")
                shutil.copyfile(history.library, history_saved)
                require(file_identity(history_saved)["sha256"] == history.artifact_sha256,
                        "retained complete-history image differs")
                save(output / (backend + "-history-build.json"), history.receipt)
                expected_reference = original["reference"]
                require(file_identity(reference) == expected_reference, "original reference changed before execution")
                runtime = output / (backend + "-normal")
                answer = commands([reference, saved, image.artifact_sha256,
                                   history_saved, history.artifact_sha256, runtime], timeout=180)
                require(not answer.stderr, "normal original Node driver wrote diagnostics")
                result = json.loads((runtime / "result.json").read_bytes())
                require(json.loads(answer.stdout) == result, "native driver durable/stdout result differs")
                validate_report(result)
                require(file_identity(saved)["sha256"] == image.artifact_sha256
                        and file_identity(history_saved)["sha256"] == history.artifact_sha256
                        and file_identity(reference) == expected_reference,
                        "executed native or original image changed")
                report["backends"][backend] = {
                    "native_image": file_identity(saved), "native_image_path": saved.name,
                    "history_image": file_identity(history_saved), "history_image_path": history_saved.name,
                    "history_build": file_identity(output / (backend + "-history-build.json")),
                    "history_build_path": backend + "-history-build.json",
                    "build": file_identity(output / (backend + "-build.json")),
                    "build_path": backend + "-build.json",
                    "normal_result": file_identity(runtime / "result.json"),
                    "normal_result_path": str((runtime / "result.json").relative_to(output)),
                    "result": result,
                }
        report["source_after"] = source_snapshot(commands)
        report["git_after"] = commands(["git", "rev-parse", "HEAD", "HEAD^{tree}"]).stdout.decode().splitlines()
        require(report["source_before"] == report["source_after"]
                and report["git_before"] == report["git_after"], "qualification source interval changed")
        require(file_identity(compiler) == {key: report["compiler"][key] for key in ("bytes", "sha256")},
                "HIA compiler changed during qualification")
        for tool in original["tools"].values():
            require(file_identity(tool["path"]) == {key: tool[key] for key in ("bytes", "sha256")},
                    "selected original build tool changed during qualification")
        values = [row["result"] for row in report["backends"].values()]
        make_calls = sum(value["native_make_calls"] for value in values)
        validation_calls = sum(value["native_complete_history_validation_calls"] for value in values)
        report.update(
            status="NORMAL_CORE_PASS", source_unchanged=True,
            fresh_original_public_reference=True, normal_cases_per_backend=len(CASE_NAMES),
            backend_case_executions=sum(len(value["cases"]) for value in values),
            native_make_calls=make_calls, native_validation_calls=validation_calls,
            native_calls=make_calls + validation_calls,
            original_public_prepare_calls=sum(value["actual_original_public_prepare_calls"] for value in values),
            actual_node_owner_calls=sum(value["actual_node_owner_calls"] for value in values),
            complete_original_fields=9, backends_use_independent_fresh_normal_fixtures=True,
            raw_clock_bytes_compared_to_each_actual_owner_observation=True,
        )
    except BaseException:
        report.update(status="FAIL", traceback=traceback.format_exc())
        raise
    finally:
        report["commands"] = commands.rows
        report["seconds"] = time.monotonic() - started
        save(output / "result.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    value = qualify(args.output)
    print(json.dumps({key: value[key] for key in (
        "status", "normal_cases_per_backend", "backend_case_executions", "native_calls",
    )}, sort_keys=True))


if __name__ == "__main__":
    main()
