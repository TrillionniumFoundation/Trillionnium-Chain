"""Compare actual original public Rust observations with both executed HIA backends."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from hia.platform.generation_streaming_checkpoint_v45.observe import CASE_COUNT, fixture_rows
from hia.platform.generation_streaming_prepare_v32.error_abi import CommitPhase, INVALID_REASONS, Kind, decode_error
from hia.platform.generation_streaming_checkpoint_v45.wire import checkpoint
from hia.platform.generation_streaming_checkpoint_v45 import run_original as original_reader
from hia.platform.generation_witness_constructor_v17 import link_readback
from hia.platform.generation_optimized_native_mutation_v31.elf_exports import public_exports
import subprocess
import tomllib

COMPARISON_ROSTER_SHA256 = "966ec7c67cdd638a772a69ec10ce26b97327a73cdc34292f0a8182e02b1948e4"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and path.resolve(strict=True) == path,
            "Use ordinary canonical observation files")
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def rows(path):
    return [json.loads(line) for line in Path(path).read_bytes().splitlines()]


def require_relative_input(relative):
    require(type(relative) is str and relative and "\\" not in relative and "\0" not in relative,
            "Qualified input path must be an ordinary relative POSIX path")
    path = PurePosixPath(relative)
    require(not path.is_absolute() and path.as_posix() == relative
            and path.parts and not any(part in (".", "..") for part in path.parts),
            "Qualified input path is noncanonical or escapes the source root")
    return relative


def require_input_rosters(native, manifest):
    """Require the explicit complete capture rosters and admit every extra identity."""
    require(isinstance(native, dict) and isinstance(manifest, dict), "Input inventories must be objects")
    require(manifest.get("schema") == "trnm.generation-streaming-checkpoint-comparison-inputs.v45",
            "Comparison input manifest schema differs")
    combined = {}
    for roster_name, inventory in (("source_paths", "source_sha256"),
                                   ("observation_paths", "observation_input_sha256")):
        roster = manifest.get(roster_name)
        require(isinstance(roster, list) and roster, "Required comparison roster is absent: " + roster_name)
        required = [require_relative_input(relative) for relative in roster]
        require(len(required) == len(set(required)), "Required comparison roster contains duplicate paths")
        declared = native.get(inventory)
        require(isinstance(declared, dict), "Qualified input inventory must be an object: " + inventory)
        require(set(required) == set(declared), "Qualified input inventory omits a required source: " + inventory)
        for relative, expected in declared.items():
            require_relative_input(relative)
            require(isinstance(expected, dict) and set(expected) == {"bytes", "sha256"},
                    "Qualified input identity must contain exactly bytes and sha256")
            require(type(expected["bytes"]) is int and expected["bytes"] > 0
                    and type(expected["sha256"]) is str
                    and re.fullmatch("[0-9a-f]{64}", expected["sha256"]) is not None,
                    "Qualified input identity has a noncanonical size or SHA-256")
            require(relative not in combined or combined[relative] == expected,
                    "Qualified inventories disagree on a shared input identity")
            combined[relative] = expected
    return combined


def require_qualified_metadata(native, original):
    """Admit only completed qualifications, before reading their case artifacts."""
    require(isinstance(native, dict) and isinstance(original, dict),
            "Qualification metadata must be JSON objects")
    require(native.get("status") == "ACTUAL_NATIVE_CHECKPOINT_AND_MACHINE_READBACK_PASS",
            "Native checkpoint qualification did not finish successfully")
    for name in ("producer_native_execution_qualified", "source_interval_unchanged",
                 "observer_and_readback_inputs_captured"):
        require(native.get(name) is True, "Native qualification flag must be true: " + name)
    require(original.get("status") == "ORIGINAL_PUBLIC_CHECKPOINT_EXECUTED",
            "Original public checkpoint qualification did not finish successfully")
    for name in ("strict_clippy_passed", "original_public_method_executed", "source_interval_unchanged",
                 "registry_interval_unchanged", "caller_inputs_captured", "original_public_checkpoint_fields_observed",
                 "read_only_database_unchanged",
                 "new_caller_compiled"):
        require(original.get(name) is True, "Original qualification flag must be true: " + name)
    require(original.get("original_head") == "a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c",
            "The original public implementation was not observed")
    require(original.get("rust_commit") == "59807616e1fa2540724bfbac14d7976d7e4a3860",
            "Original public observer compiler identity differs")
    profiles = original.get("build_profiles")
    require(isinstance(profiles, list) and len(profiles) == 1 and isinstance(profiles[0], dict),
            "Original public observer must have one profile object")
    profile = profiles[0]
    require(set(profile) == {"debug_assertions", "debuginfo", "opt_level", "overflow_checks", "test"}
            and type(profile["debuginfo"]) is int and profile["debuginfo"] == 2
            and profile["debug_assertions"] is True and profile["overflow_checks"] is True
            and profile["test"] is False and type(profile["opt_level"]) is str
            and profile["opt_level"] == "0", "Original public observer profile differs")
    require(original.get("protected_cache_inputs_unchanged") is True,
            "Previously executed cache artifacts were not preserved")
    count = original.get("actual_original_source_files")
    require(type(count) is int and count > 0, "Actual original source file count must be a positive integer")
    count = original.get("actual_compiled_dep_info")
    require(type(count) is int and count > 0, "Actual compiler dep-info inventory must be a positive integer")
    caller = original.get("actual_compiled_caller")
    require(isinstance(caller, list) and "src/main.rs" in caller,
            "Actual generated Rust caller inputs were not captured")
    require(CASE_COUNT == 96 and type(original.get("cases")) is int and original["cases"] == CASE_COUNT,
            "Original checkpoint case count differs")
    backends = native.get("backends")
    require(isinstance(backends, dict) and set(backends) == {"direct", "selfhost"},
            "Native backend inventory must be an exact object")
    for backend in backends.values():
        require(isinstance(backend, dict), "Native backend qualification must be an object")
        require(type(backend.get("cases")) is int and backend["cases"] == CASE_COUNT,
                "A native checkpoint case count differs")


def capture(inputs, path, expected=None):
    path = Path(path)
    current = identity(path)
    require(expected is None or current == expected, "An actual evidence input changed: " + str(path))
    require(path not in inputs or inputs[path] == current, "An input changed between reads: " + str(path))
    inputs[path] = current
    return path


def original_inputs(directory, original, inputs):
    """Reopen real original source, compiler dep-info and locked registry inputs."""
    project = Path(original["observer_project"])
    require(project.resolve(strict=True) == project, "Original caller project is noncanonical")
    caller = original["caller_input_sha256"]
    require(type(caller) is dict and set(caller) == {"Cargo.toml", "Cargo.lock", "src/main.rs"},
            "Original generated caller input inventory differs")
    for relative, expected in caller.items():
        capture(inputs, project / require_relative_input(relative), expected)
    manifest = tomllib.loads((project / "Cargo.toml").read_text())
    settlement = Path(manifest["dependencies"]["trnm-service-settlement"]["path"])
    root = settlement.parents[2]
    require(root.resolve(strict=True) == root and settlement == root / "trillionnium/crates/trnm-service-settlement",
            "Original public source root is noncanonical")
    require(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root).decode().strip() == original["original_head"],
            "The actual original checkout head changed")
    source_path = capture(inputs, directory / "original-source-before.json")
    source = json.loads(source_path.read_bytes())
    require(original_reader.source_snapshot(root) == source, "Actual original Git source inputs changed")
    for relative, expected in source.items():
        capture(inputs, root / require_relative_input(relative), {key: expected[key] for key in ("bytes", "sha256")})
    compiled_path = capture(inputs, directory / "actual-compiled-original-inputs.json")
    compiled = json.loads(compiled_path.read_bytes())
    require(type(compiled) is dict and len(compiled) == original["actual_original_source_files"]
            and all(relative in source and expected == source[relative] for relative, expected in compiled.items()),
            "Actual compiled original source inventory differs")
    dep_path = capture(inputs, directory / "actual-compiled-dep-info.json")
    deps = json.loads(dep_path.read_bytes())
    require(type(deps) is dict and len(deps) == original["actual_compiled_dep_info"],
            "Actual compiler dep-info inventory differs")
    for relative, expected in deps.items():
        capture(inputs, directory / "dep-info" / require_relative_input(relative), expected)
    metadata_path = capture(inputs, directory / "locked-metadata.stdout")
    metadata = json.loads(metadata_path.read_bytes())
    registry_path = capture(inputs, directory / "registry-before.json")
    registry = json.loads(registry_path.read_bytes())
    cargo_home = Path(original["explicit_environment"]["CARGO_HOME"])
    require(cargo_home.resolve(strict=True) == cargo_home, "Original registry root is noncanonical")
    lock = tomllib.loads((root / "trillionnium/Cargo.lock").read_text())
    locked = {(row["name"], row["version"]): row["checksum"] for row in lock["package"] if "checksum" in row}
    require(original_reader.registry_snapshot(metadata, locked, cargo_home) == registry,
            "Original locked registry inputs changed")
    rustc = Path(original["explicit_environment"]["RUSTC"])
    for name, expected in original["tools"].items():
        require(name in ("cargo", "rustc", "clippy-driver"), "Unexpected original compiler identity")
        capture(inputs, rustc.with_name(name), expected)
    return root, source, metadata, locked, cargo_home, registry


def machine_readback(directory, backend, inputs):
    """Read the complete emitted objects/archives and linked text; execute nothing."""
    checks = {}
    for role, build_key, archive in (
        ("checkpoint", "build", "libtrnm_generation_checkpoint_v45.a"),
        ("fold", "fold_build", "libtrnm_generation_bulk_fold_v34.a"),
    ):
        build = backend[build_key]
        folder = directory / role
        for filename, field in ((role + "-raw.o", "raw_sha256"), (role + ".o", "object_sha256"),
                                (archive, "archive_sha256")):
            path = capture(inputs, folder / filename)
            require(inputs[path]["sha256"] == build[field], "An actual emitted object/archive changed")
        linked = backend["linked_readback"][role]
        image = capture(inputs, folder / (role + ".so"), {key: linked[key] for key in ("bytes", "sha256")})
        capture(inputs, folder / "bridge.c", linked["bridge_source"])
        bridge = capture(inputs, folder / "bridge.o")
        raw = image.read_bytes()
        permitted = {"f0", build["public"]}
        require(public_exports(raw, permitted) == linked["exports"], "Linked native exports changed")
        objects = {name: link_readback.check_object(raw, path.read_bytes(), name, permitted)
                   for name, path in ((build["public"], folder / (role + ".o")), ("f0", bridge))}
        require(objects == linked["objects"], "Actual linked native object text or relocations changed")
        checks[role] = {"image": inputs[image], "objects": objects, "native_calls_added": 0}
    return checks


def compare(native_directory, original_directory, output):
    native_directory = Path(native_directory).resolve(strict=True)
    original_directory = Path(original_directory).resolve(strict=True)
    output = Path(output).absolute()
    require(not output.exists(), "Use a fresh comparison result")
    inputs = {}
    native_path = capture(inputs, native_directory / "result.json")
    original_path = capture(inputs, original_directory / "result.json")
    manifest_path = capture(inputs, HERE / "comparison-inputs.json")
    for path in (Path(__file__).resolve(), HERE / "observe.py", HERE / "wire.py"):
        capture(inputs, path)
    native, original = json.loads(native_path.read_bytes()), json.loads(original_path.read_bytes())
    require_qualified_metadata(native, original)
    require(inputs[manifest_path]["sha256"] == COMPARISON_ROSTER_SHA256,
            "The independent V45 comparison source roster changed")
    for relative, expected in require_input_rosters(native, json.loads(manifest_path.read_bytes())).items():
        capture(inputs, ROOT / relative, expected)
    require(Path(original_reader.__file__).resolve(strict=True) == HERE / "run_original.py",
            "Original source/registry reader belongs to another producer")
    capture(inputs, HERE / "run_original.py", original["runner"])
    capture(inputs, HERE / "checkpoint_original_observer.rs", original["observer"])
    original_bound = original_inputs(original_directory, original, inputs)
    for name in ("observations", "fixtures", "executable"):
        record = original[name]
        capture(inputs, Path(record["path"]), {key: record[key] for key in ("bytes", "sha256")})
    expected = list(fixture_rows())
    require(rows(original["fixtures"]["path"]) == expected, "Original did not receive the current exact fixtures")
    names = [row["name"] for row in expected]
    reference_rows = rows(original["observations"]["path"])
    require(len(names) == len(set(names)) == CASE_COUNT
            and [row["name"] for row in reference_rows] == names, "Original case inventory or order differs")
    reference = {row["name"]: row for row in reference_rows}
    fixtures = {row["name"]: row for row in expected}
    matched, inspected = {}, {}
    for name in ("direct", "selfhost"):
        backend = native["backends"][name]
        inspected[name] = machine_readback(native_directory / name, backend, inputs)
        stream = capture(inputs, native_directory / name / "cases.jsonl", backend["case_stream"])
        observed = rows(stream)
        require([row["name"] for row in observed] == names, "Executed HIA case inventory differs")
        calls = 0
        for row in observed:
            old, fixture = reference[row["name"]], fixtures[row["name"]]
            require(type(row["status"]) is int and type(old["status"]) is int,
                    "Result status must be an integer")
            require(type(row.get("native_calls")) is int and row["native_calls"] > 0,
                    "Actual native case calls must be a positive integer")
            calls += row["native_calls"]
            for key in ("status", "callbacks", "database", "checkpoint"):
                require(row[key] == old[key], row["name"] + ": actual original and HIA " + key + " differ")
            require(row["callbacks"] == [] and row.get("read_only_database_unchanged") is True
                    and old.get("read_only_database_unchanged") is True,
                    "Original checkpoint or native checkpoint was not read-only")
            packet = bytes.fromhex(row["packet"])
            if row["status"] == 0:
                require(old["kind"] == "Success" and old["reason"] == ""
                        and bytes.fromhex(old["packet"]) == packet
                        and checkpoint(packet) == old["checkpoint"],
                        row["name"] + ": original public checkpoint fields differ")
                require(row["commands"] == ["BEGIN DEFERRED", "COMMIT"],
                        "A successful checkpoint omitted its single read COMMIT")
                fence = bytes.fromhex(fixture["fence"])
                retained = None if int.from_bytes(fence[:8], "little") == 0 else {
                    "sequence": int.from_bytes(fence[8:16], "little"), "root": fence[16:].hex()}
                require(old["fence_result"] == retained,
                        row["name"] + ": original public checkpoint changed the outer committed fence")
            else:
                require(row["status"] == 1 and old["packet"] is None and old["checkpoint"] is None
                        and old["fence_result"] is None and row["checkpoint"] is None,
                        "Refused original checkpoint returned a success value")
                error = decode_error(packet)
                require(error.commit_phase == CommitPhase.NOT_ATTEMPTED and error.kind == Kind.INVALID
                        and old["kind"] == "Invalid" and old["reason"] == INVALID_REASONS[error.detail],
                        row["name"] + ": original typed Invalid or error priority differs")
                require(row["commands"] == ["BEGIN DEFERRED", "ROLLBACK"],
                        "Refused checkpoint did not release its read transaction")
        require(type(backend["native_calls"]) is int and calls == backend["native_calls"],
                "Native whole-stream call count differs")
        matched[name] = len(observed)
    root, source, metadata, locked, cargo_home, registry = original_bound
    require(original_reader.source_snapshot(root) == source,
            "Actual original source changed during comparison")
    require(original_reader.registry_snapshot(metadata, locked, cargo_home) == registry,
            "Actual original registry changed during comparison")
    require(all(identity(path) == expected for path, expected in inputs.items()),
            "A comparison input changed through the read interval")
    report = {"schema": "trnm.original-public-checkpoint-comparison.v45",
              "status": "ORIGINAL_PUBLIC_CHECKPOINT_AND_BOTH_NATIVE_BACKENDS_MATCH",
              "original_head": original["original_head"], "cases": matched,
              "strict_original_observer_clippy_passed": True,
              "both_public_checkpoint_fields_equal": True, "exact_private_packet_equal": True,
              "complete_persistent_database_equal": True, "public_invalid_errors_equal": True,
              "original_outer_fence_unchanged": True, "read_only_database_unchanged": True,
              "original_source_and_registry_reopened": True,
              "original_source_files": len(source), "compiled_original_source_files": original["actual_original_source_files"],
              "registry_packages_reopened": len(registry), "compiler_dep_info_files": original["actual_compiled_dep_info"],
              "native_input_rosters_complete": True, "native_source_inputs": len(native["source_sha256"]),
              "native_observation_inputs": len(native["observation_input_sha256"]),
              "actual_machine_readback": inspected, "new_native_calls_in_comparison": 0,
              "source_interval_unchanged": True,
              "input_sha256": {str(path): value for path, value in inputs.items()},
              "native_consumer_integrated": False, "whole_chain_native": False, "production_activation": False}
    output.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native-qualification", type=Path, required=True)
    parser.add_argument("--original-observation", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = compare(args.native_qualification, args.original_observation, args.output)
    print(json.dumps({key: result[key] for key in ("status", "cases", "source_interval_unchanged")}))
