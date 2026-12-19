"""Normal physical HIA prepare owner with actual external Node capabilities."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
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
from hia.platform.generation_sqlite_fenced_prepare_v21.binding import bind_sources
from hia.platform.generation_sqlite_fenced_prepare_v21.build import LinkedOwner
from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.tests.test_settlement_generation_sqlite_observation_v2 import provider_dependencies

HISTORY = ROOT / "hia/platform/generation_sqlite_readback_v8/core.hepta"
REFERENCE = ROOT / "hia/tests/rust_generation_sqlite_fenced_prepare_v21_reference.rs"
TEST = ROOT / "hia/tests/test_settlement_generation_sqlite_fenced_prepare_v21.py"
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
    inputs = bind_sources()
    own = [path for path in HERE.rglob("*") if path.is_file()
           and "__pycache__" not in path.parts and "qualification" not in path.parts]
    own += [REFERENCE, TEST, ROOT / "hia/components.json", ROOT / "hia/toolchain.lock.json"]
    own += list((ROOT / "hia/tools").glob("*.py"))
    for path in own:
        inputs[unlinked_path(path)] = path.read_bytes()
    sources = {path.relative_to(ROOT).as_posix(): identity(raw) for path, raw in inputs.items()}
    tree = execute(["git", "rev-parse", "HEAD:trillionnium"]).stdout.decode().strip()
    require(tree == "590c080d68b458b7cfc574ed368bb7bfc271a63c",
            "original Rust tree is not the frozen G source")
    execute(["git", "diff", "--quiet", "02242d87035de1b0bdb971821e99dad3074e55b6", "--",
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


def provider_trace(raw, mode):
    require(raw and len(raw) % 40 == 0, "actual physical provider trace extent")
    rows = [list(words) for words in struct.iter_unpack("<5Q", raw)]
    for action, phase, op, width, code in rows:
        require(1 <= action <= 6 and 24 <= width <= 16408,
                "actual physical provider response bounds")
        if op == 7:
            require(code in (100, 101), "normal SQLite STEP is neither ROW nor DONE")
        elif action == 1 and phase in (30, 31, 32, 33) and op == 15:
            require(width == 24 and code in (0, 2), "original normal sidecar STAT status")
        else:
            require(code == 0, "actual normal physical operation failed")
    require([row for row in rows if row[2] == 2] == [[1, 1, 2, 24, 0]],
            "one actual configured database OPEN required")
    require([row for row in rows if row[2] == 3] == [[5, 23, 3, 24, 0]]
            and rows[-1] == [5, 23, 3, 24, 0],
            "one actual final successful CLOSE required")
    require({row[0] for row in rows} == ({1, 2, 3, 4, 5} if mode else {1, 3, 5, 6}),
            "physical Prepare/Replay continuation roster")
    require([1, 6, 7, 24, 101] in rows, "actual original BEGIN IMMEDIATE STEP")
    if not mode:
        require([row for row in rows if row[0] == 6] ==
                [[6, 20, 5, 24, 0], [6, 21, 7, 24, 101], [6, 22, 9, 24, 0]],
                "actual Replay write COMMIT prepare/step/finalize")
        require(not any(row[0] in (2, 4) or row[2] in (6, 10) for row in rows),
                "Replay acquired an append or CAS continuation")
    expected = [[1, 60, 4, 24, 0]]
    for query in range(7):
        expected += [[1, 61, 5, 24, 0], [1, 62, 7, 24, 101 if query == 0 else 100]]
        if query:
            expected += [[1, 63, 8, 27 if query == 5 else 32, 0], [1, 64, 7, 24, 101]]
        expected += [[1, 65, 9, 24, 0]]
    require([row for row in rows if 60 <= row[1] <= 65] == expected,
            "unchanged busy timeout/FULL/WAL connection policy")
    return rows


def validate_runtime(directory, observed):
    traces, prefixes = [], []
    for index, mode in enumerate(MODES):
        case = directory / ("native-" + str(index).zfill(2))
        call = json.loads((case / "call.json").read_bytes())
        require(call["result"] == call["abi_high_word"] == 0
                and call["input_unchanged"] and call["suffix_unchanged"]
                and call["refusal_preserved_output"] and not call["node_callback_errors"],
                "actual native input/output/return or callback guard")
        bridge = json.loads((case / "actual-node-callbacks.json").read_bytes())
        actions = [1, 2, 3] if mode else [3]
        require([row["action"] for row in bridge["calls"]] == actions
                and [row["action"] for row in bridge["observations"]] == actions
                and not bridge["errors"],
                "actual external Node callback sequence")
        raw_path = case / "provider.trace.raw"
        if not observed:
            require(not raw_path.exists(), "plain artifact acquired observed provider input")
            require(all(row["provider_prefix"] is None for row in bridge["observations"]),
                    "plain Node callbacks acquired fabricated physical trace")
            continue
        raw = raw_path.read_bytes()
        rows = provider_trace(raw, mode)
        for position, row in enumerate(bridge["observations"]):
            prefix_path = case / ("node-" + str(position).zfill(2) + ".provider-prefix.raw")
            prefix = prefix_path.read_bytes()
            require(identity(prefix) == row["provider_prefix"]
                    and row["provider_prefix_unchanged_during_node"] and raw.startswith(prefix),
                    "actual Node callback physical interval differs")
            require(prefix and len(prefix) % 40 == 0, "actual callback prefix framing")
            events = [list(words) for words in struct.iter_unpack("<5Q", prefix)]
            require(events[-1] == [1, 19, 9, 24, 0]
                    and [1, 6, 7, 24, 101] in events
                    and all(event[0] == 1 and event[2] != 3 for event in events),
                    "Node callback was outside the retained initial writer snapshot")
            prefixes.append({"case":index, "action":row["action"], **identity(prefix)})
        traces.append({"case":index, "mode":mode, "records":len(rows), **identity(raw)})
    return {"provider_traces":traces, "node_callback_prefixes":prefixes,
            "plain_observer_absent":not observed}


def validate_report(value, observed):
    require(value["schema"] == "trnm.generation-fenced-prepare-normal.v21"
            and value["result"] == "FENCED_PREPARE_PASS", "native physical driver did not pass")
    rows = value["cases"]
    require(tuple(row["case"] for row in rows) == CASE_NAMES, "normal public operation roster changed")
    require(tuple(row["mode_from_actual_candidate_journal_delta"] for row in rows) == MODES
            and tuple(row["mode_from_original_public_journal_delta"] for row in rows) == MODES,
            "actual public Prepare/Replay outcomes differ")
    for row, mode in zip(rows, MODES):
        require(row["actual_owner_actions"] == ([1, 2, 3] if mode else [3]),
                "actual owner callback order differs")
        require(row["native_owner_calls"] == 1, "one opaque physical owner call required")
        require(row["all_nine_fields_equal"] and row["actual_public_prepare"]
                and row["actual_node_owner"], "full original normal comparison missing")
        require(not row["node_owner_migrated"] and row["physical_carrier_migrated"],
                "external Node or HIA physical carrier was mislabeled")
    require(value["native_owner_calls"] == 8
            and value["native_complete_history_validation_calls"] == 8
            and value["actual_original_public_prepare_calls"] == 8,
            "normal actual public/native call census differs")
    require(value["actual_node_owner_calls"] == value["actual_original_owner_calls"] == 14,
            "normal actual owner callback census differs")
    require(value["proof_callbacks_executed"] == 0
            and value["normal_candidate_calls_completed_before_original_prepare"],
            "unexpected proof callback or original result feedback")
    require(value["core_uses_true_same_write_lock_in_this_normal_transport"]
            and value["actual_rust_node_owner_retained"]
            and not value["rust_candidate_sqlite_transaction_loop"]
            and value["physical_sqlite_owner_migrated"] and value["observed"] is observed
            and not value["production_activation"]
            and not value["live_v3_recovery_fence_qualified"],
            "qualification scope or real owner boundary differs")


REFUSALS = (
    ("stale_checkpoint", 121), ("wrong_head_sequence", 121),
    ("wrong_checkpoint_root", 121), ("wrong_configuration", 121),
    ("zero_sequence", 100), ("overflow_sequence", 100), ("zero_root", 100),
)


def validate_refusals(directory, value, observed):
    rows = value["refusal_cases"]
    require(tuple((row["case"], row["status"]) for row in rows) == REFUSALS,
            "actual fenced refusal roster differs")
    require(value["physical_held_transaction_fence_qualified"]
            and value["original_with_recovery_fence_v3"]
            and value["refusal_native_owner_calls"] == 7
            and not value["caller_expected_is_authentication"]
            and not value["durable_witness_cas_integrated"],
            "physical fence execution scope differs")
    observations = []
    for index, (row, (name, status)) in enumerate(zip(rows, REFUSALS)):
        case = directory / ("refusal-" + str(index).zfill(2))
        native = case / "native"
        require(json.loads((case / "summary.json").read_bytes()) == row,
                "retained refusal summary differs")
        call = json.loads((native / "call.json").read_bytes())
        require(call == {"result": status, "abi_high_word": 0,
                         "input_unchanged": True, "entire_output_unchanged": True,
                         "database_unchanged": True}, "refusal public byte guards differ")
        request = (native / "input.raw").read_bytes()
        require(request == (native / "input-after.raw").read_bytes()
                and request[:4] == b"GP21"
                and len(request) == 828 + int.from_bytes(request[752:756], "little")
                and request[-72:-64] == int(row["expected_sequence"]).to_bytes(8, "big")
                and request[-64:].hex() == row["expected_root"],
                "actual refusal input/checkpoint differs")
        require((native / "output-before.raw").read_bytes()
                == (native / "output-after.raw").read_bytes() == b"\xa5" * 104,
                "fenced refusal published bytes")
        require((native / "observed-before.raw").read_bytes()
                == (native / "observed-after.raw").read_bytes(),
                "refusal mutated the observed complete database")
        require(json.loads((native / "actual-node-callbacks.json").read_bytes())
                == {"calls": [], "observations": [], "errors": []},
                "refusal invoked actual external Node")
        require(all(row[key] is True for key in (
            "full_input_unchanged", "full_output_unchanged", "generation_database_unchanged",
            "writer_reacquired_with_zero_busy_timeout", "original_refused",
            "original_database_unchanged", "original_writer_released"))
            and row["actual_node_calls"] == row["original_actual_node_calls"] == 0
            and row["original_with_recovery_fence_v3"] is (index != 3)
            and row["admission_before_provider"] is (index >= 4),
            "refusal physical/original cleanup evidence differs")
        if index == 0:
            require(row["expected_sequence"] < row["actual_current_sequence"],
                    "stale checkpoint is not an earlier actual journal head")
        trace = native / "provider.trace.raw"
        if not observed:
            require(not trace.exists(), "plain refusal acquired an observer trace")
            observations.append({"case": name, "status": status, "plain": True})
            continue
        raw = trace.read_bytes()
        if index >= 4:
            require(raw == b"", "malformed checkpoint reached the physical provider")
        else:
            require(raw and len(raw) % 40 == 0, "held-fence provider trace missing")
            events = [list(words) for words in struct.iter_unpack("<5Q", raw)]
            require(events[-1] == [1, 19, 9, 24, 0]
                    and [1, 6, 7, 24, 101] in events
                    and all(event[0] == 1 for event in events)
                    and [event for event in events if event[2] == 2] == [[1, 1, 2, 24, 0]]
                    and not any(event[2] in (3, 6, 10) for event in events),
                    "refused fence escaped the first actual held snapshot")
        observations.append({"case": name, "status": status, **identity(raw)})
    return observations


def qualify(output):
    output = Path(output)
    require(output.is_absolute() and not output.exists() and not output.is_symlink()
            and ROOT not in output.parents, "absolute fresh external evidence directory required")
    output.mkdir(parents=True)
    started = time.monotonic()
    report = {
        "schema":"trnm.generation-fenced-prepare-gate.v21", "status":"RUNNING",
        "scope":"physical-fenced-hia-prepare-with-actual-external-node",
        "full_public_api_migrated":False, "node_owner_migrated":False,
        "sqlite_physical_carrier_migrated":True, "live_recovery_fence_qualified":False,
        "physical_held_transaction_fence_qualified":False,
        "caller_expected_is_authentication":False, "durable_witness_cas_integrated":False,
        "all_error_equivalence":False, "fault_injection":False, "stress_or_fuzz":False,
        "host_prepare_decision_proxy":False, "production_activation":False,
        "profiles":{}, "commands":[],
    }
    commands = Commands(output)
    error = None
    error_traceback = None
    original = None
    compiler = None
    try:
        require(not sys.flags.optimize and os.environ.get("PYTHONOPTIMIZE") in (None, "", "0"),
                "normal qualification refuses optimized Python")
        require(not any(name.startswith("TRNM_GHO_") and value for name,value in os.environ.items()),
                "normal qualifier requires its own actual trace descriptors")
        commands(["bash", ROOT / "scripts/project-preflight.sh", "--dev"], timeout=30)
        compiler = os.environ.get("HIA_NATIVE_COMPILER")
        require(compiler and os.environ.get("HIA_NATIVE_COMPILER_SHA256") == COMPILER_SHA256,
                "explicit pinned actual HIA compiler required")
        require(file_identity(compiler)["sha256"] == COMPILER_SHA256, "HIA compiler bytes differ")
        report["compiler"] = {"path":compiler, **file_identity(compiler)}
        report["source_before"] = source_snapshot(commands)
        report["git_before"] = commands(["git","rev-parse","HEAD","HEAD^{tree}"]).stdout.decode().splitlines()
        reference, original = original_reference(output, commands)
        report["original"] = original
        provider = ProviderBuild(provider_dependencies(), output / "provider").run()
        check_provider(Reader().read, provider.parent, ROOT)
        report["provider"] = {"origin":"fresh_build", "image":file_identity(provider),
                              "build":file_identity(provider.parent / "build.json")}
        unit_text = {}
        for backend in ("selfhost", "direct"):
            with NativeModule(HISTORY, byte_exports=("f0",), backend=backend) as history:
                history_saved = output / (backend + "-history.so")
                shutil.copyfile(history.library, history_saved)
                require(file_identity(history_saved)["sha256"] == history.artifact_sha256,
                        "retained complete-history image differs")
                save(output / (backend + "-history-build.json"), history.receipt)
                for observed in (False, True):
                    profile = backend + ("-observed" if observed else "-plain")
                    with LinkedOwner(backend, provider.parent, observed=observed,
                                     output=output / profile) as image:
                        texts = {name:row["text_sha256"] for name,row in image.receipt["units"].items()}
                        require(backend not in unit_text or unit_text[backend] == texts,
                                "plain/observed changed real HIA state machines")
                        unit_text[backend] = texts
                        require(file_identity(reference) == original["reference"],
                                "original reference changed before execution")
                        runtime = output / (profile + "-normal")
                        answer = commands([reference, image.library, image.artifact_sha256,
                                           history_saved, history.artifact_sha256, runtime,
                                           "observed" if observed else "plain"], timeout=180)
                        require(not answer.stderr, "normal original Node driver wrote diagnostics")
                        result = json.loads((runtime / "result.json").read_bytes())
                        require(json.loads(answer.stdout) == result,
                                "native driver durable/stdout result differs")
                        validate_report(result, observed)
                        physical = validate_runtime(runtime, observed)
                        physical["refusals"] = validate_refusals(runtime, result, observed)
                        require(file_identity(image.library)["sha256"] == image.artifact_sha256
                                and file_identity(history_saved)["sha256"] == history.artifact_sha256
                                and file_identity(reference) == original["reference"],
                                "executed native or original image changed")
                        report["profiles"][profile] = {
                            "backend":backend, "observed":observed,
                            "native_image":file_identity(image.library),
                            "native_image_path":str(image.library.relative_to(output)),
                            "history_image":file_identity(history_saved),
                            "history_image_path":history_saved.name,
                            "build":file_identity(output / profile / "build.json"),
                            "build_path":profile + "/build.json",
                            "normal_result":file_identity(runtime / "result.json"),
                            "normal_result_path":str((runtime / "result.json").relative_to(output)),
                            "result":result, "physical_observations":physical,
                        }
        values = [row["result"] for row in report["profiles"].values()]
        owner_calls = sum(value["native_owner_calls"] for value in values)
        validation_calls = sum(value["native_complete_history_validation_calls"] for value in values)
        report.update(
            status="FENCED_PREPARE_PASS", fresh_original_public_reference=True,
            physical_held_transaction_fence_qualified=True,
            refusal_cases_per_profile=7,
            refusal_native_owner_calls=sum(value["refusal_native_owner_calls"] for value in values),
            original_with_recovery_fence_v3=True,
            normal_cases_per_profile=len(CASE_NAMES),
            profile_case_executions=sum(len(value["cases"]) for value in values),
            native_owner_calls=owner_calls, native_validation_calls=validation_calls,
            normal_native_calls=owner_calls + validation_calls,
            native_calls=owner_calls + validation_calls
                         + sum(value["refusal_native_owner_calls"] for value in values),
            original_public_prepare_calls=sum(value["actual_original_public_prepare_calls"] for value in values),
            actual_node_owner_calls=sum(value["actual_node_owner_calls"] for value in values),
            complete_original_fields=9, profiles_use_independent_fresh_normal_fixtures=True,
            raw_clock_bytes_compared_to_each_actual_owner_observation=True,
            plain_observed_hia_text_equal=True,
            provider_traces=sum(len(row["physical_observations"]["provider_traces"])
                                for row in report["profiles"].values()),
            observed_node_callback_prefixes=sum(len(row["physical_observations"]["node_callback_prefixes"])
                                                for row in report["profiles"].values()),
            publication_order="actual CLOSE; provider reset/free; public72; arena wipe/free",
        )
    except BaseException as problem:
        error, error_traceback = problem, problem.__traceback__
        report.update(status="FAIL", traceback=traceback.format_exc())
    finally:
        try:
            if "source_before" in report:
                report["source_after"] = source_snapshot(commands)
                report["git_after"] = commands(["git","rev-parse","HEAD","HEAD^{tree}"]).stdout.decode().splitlines()
                require(report["source_before"] == report["source_after"]
                        and report["git_before"] == report["git_after"],
                        "qualification source interval changed")
                report["source_unchanged"] = True
            if compiler is not None and "compiler" in report:
                require(file_identity(compiler) == {key:report["compiler"][key]
                                                   for key in ("bytes","sha256")},
                        "HIA compiler changed during qualification")
            if original is not None:
                for tool in original["tools"].values():
                    require(file_identity(tool["path"]) == {key:tool[key] for key in ("bytes","sha256")},
                            "selected original build tool changed during qualification")
                for path, expected in original["cargo_configuration_inputs"].items():
                    require(file_identity(path) == expected, "Cargo config changed during qualification")
            if "provider" in report:
                path = output / "provider"
                check_provider(Reader().read, path, ROOT)
                require(file_identity(path / "provider.so") == report["provider"]["image"]
                        and file_identity(path / "build.json") == report["provider"]["build"],
                        "actual provider changed during qualification")
        except BaseException as interval_error:
            report["interval_error"] = traceback.format_exc()
            report["status"] = "FAIL"
            if error is None:
                error, error_traceback = interval_error, interval_error.__traceback__
        report["commands"] = commands.rows
        report["seconds"] = time.monotonic() - started
        save(output / "result.json", report)
    if error is not None:
        raise error.with_traceback(error_traceback)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    value = qualify(args.output)
    print(json.dumps({key:value[key] for key in (
        "status","normal_cases_per_profile","profile_case_executions","native_calls",
    )}, sort_keys=True))


if __name__ == "__main__":
    main()
