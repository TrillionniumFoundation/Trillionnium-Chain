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
from hia.platform.generation_streaming_readback_v44.observe import CASE_COUNT, fixture_rows
from hia.platform.generation_streaming_prepare_v32.error_abi import CommitPhase, INVALID_REASONS, Kind, decode_error
from hia.platform.generation_streaming_readback_v44.wire import FIELD_NAMES, publication

COMPARISON_ROSTER_SHA256 = "aed9aa4e428bcec21681fce1c9f48ee759550378d147474ba9e944dd2ac8968c"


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
    require(manifest.get("schema") == "trnm.generation-streaming-readback-comparison-inputs.v44",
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
    require(native.get("status") == "ACTUAL_NATIVE_READBACK_AND_MACHINE_READBACK_PASS",
            "Native readback qualification did not finish successfully")
    for name in ("producer_native_execution_qualified", "source_interval_unchanged",
                 "observer_and_readback_inputs_captured"):
        require(native.get(name) is True, "Native qualification flag must be true: " + name)
    require(original.get("status") == "ORIGINAL_PUBLIC_READBACK_EXECUTED",
            "Original public readback qualification did not finish successfully")
    for name in ("strict_clippy_passed", "original_public_method_executed", "source_interval_unchanged",
                 "registry_interval_unchanged", "caller_inputs_captured", "original_public_nine_fields_observed",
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
    require(CASE_COUNT == 60 and type(original.get("cases")) is int and original["cases"] == CASE_COUNT,
            "Original readback case count differs")
    backends = native.get("backends")
    require(isinstance(backends, dict) and set(backends) == {"direct", "selfhost"},
            "Native backend inventory must be an exact object")
    for backend in backends.values():
        require(isinstance(backend, dict), "Native backend qualification must be an object")
        require(type(backend.get("cases")) is int and backend["cases"] == CASE_COUNT,
                "A native readback case count differs")


def compare(native_directory, original_directory, output):
    native_directory = Path(native_directory).resolve(strict=True)
    original_directory = Path(original_directory).resolve(strict=True)
    output = Path(output).absolute()
    require(not output.exists(), "Use a fresh comparison result")
    native_path, original_path = native_directory / "result.json", original_directory / "result.json"
    manifest_path = HERE / "comparison-inputs.json"
    inputs = {native_path: identity(native_path), original_path: identity(original_path),
              manifest_path: identity(manifest_path),
              Path(__file__).resolve(): identity(Path(__file__).resolve()), HERE / "observe.py": identity(HERE / "observe.py")}
    native, original = json.loads(native_path.read_bytes()), json.loads(original_path.read_bytes())
    require_qualified_metadata(native, original)
    require(identity(manifest_path)["sha256"] == COMPARISON_ROSTER_SHA256,
            "The independent V44 comparison input roster changed")
    manifest = json.loads(manifest_path.read_bytes())
    for relative, expected in require_input_rosters(native, manifest).items():
        path = ROOT / relative
        require(path.is_relative_to(ROOT) and identity(path) == expected,
                "Qualified HIA input changed: " + relative)
        require(path not in inputs or inputs[path] == expected, "Captured comparison input identity differs")
        inputs[path] = expected
    runner = HERE / "run_original.py"
    require(identity(runner) == original["runner"], "Original qualification runner changed")
    inputs[runner] = original["runner"]
    observer = HERE / "readback_original_observer.rs"
    require(identity(observer) == original["observer"], "Original caller source changed")
    inputs[observer] = original["observer"]
    for relative, expected in original["caller_input_sha256"].items():
        path = Path(original["observer_project"]) / relative
        require(identity(path) == expected, "Generated original caller input changed: " + relative)
        inputs[path] = identity(path)
    for name in ("observations", "fixtures", "executable"):
        record = original[name]
        path = Path(record["path"])
        require(identity(path) == {k: record[k] for k in ("bytes", "sha256")}, "Original executed artifact changed: " + name)
        inputs[path] = identity(path)
    expected = list(fixture_rows())
    require(rows(original["fixtures"]["path"]) == expected, "Reference did not receive the current exact fixtures")
    actual_original = rows(original["observations"]["path"])
    names = [row["name"] for row in expected]
    require(len(names) == len(set(names)) == CASE_COUNT and [row["name"] for row in actual_original] == names,
            "Original case names or order differ")
    reference = {row["name"]: row for row in actual_original}
    fixtures = {row["name"]: row for row in expected}
    matched = {}
    for backend in ("direct", "selfhost"):
        path = native_directory / backend / "cases.jsonl"
        require(identity(path) == native["backends"][backend]["case_stream"], "Executed HIA case stream changed")
        inputs[path] = identity(path)
        observed = rows(path)
        require([row["name"] for row in observed] == names, "Executed HIA case inventory differs")
        for row in observed:
            old = reference[row["name"]]
            fixture = fixtures[row["name"]]
            for key in ("status", "callbacks", "metadata", "journal"):
                require(row[key] == old[key], row["name"] + ": actual original and HIA " + key + " differ")
            require(type(row["status"]) is int and type(old["status"]) is int,
                    row["name"] + ": result status must be an integer")
            require(old["callbacks"] == [] and old.get("read_only_database_unchanged") is True,
                    row["name"] + ": original public readback was not read-only")
            packet = bytes.fromhex(row["packet"])
            if row["status"] == 0:
                fields = publication(packet, journal=bytes.fromhex(old["metadata"]["journal"]),
                                     record=bytes.fromhex(fixture["record"]),
                                     sequence=old["metadata"]["sequence"],
                                     root=bytes.fromhex(old["metadata"]["root"]))
                require(old["kind"] == "Success" and old["reason"] == ""
                        and bytes.fromhex(old["packet"]) == packet[112:],
                        row["name"] + ": original complete public body differs")
                require(type(old["fields"]) is dict and set(old["fields"]) == set(FIELD_NAMES)
                        and row["fields"] == old["fields"]
                        and {name: raw.hex() for name, raw in fields.items()} == old["fields"],
                        row["name"] + ": one of the nine original public fields differs")
            else:
                require(row["status"] == 1 and old["packet"] is None
                        and old["fields"] is None and row["fields"] is None,
                        row["name"] + ": refused original readback carried a success value")
                error = decode_error(packet)
                require(error.commit_phase == CommitPhase.NOT_ATTEMPTED,
                        "Unexpected read-only failed-call COMMIT phase")
                require(error.kind == Kind.INVALID and old["kind"] == "Invalid"
                        and old["reason"] == INVALID_REASONS[error.detail],
                        row["name"] + ": original Invalid identity differs")
        matched[backend] = len(observed)
    require(all(identity(path) == expected for path, expected in inputs.items()), "A comparison input changed")
    report = {"schema": "trnm.original-public-readback-comparison.v44",
              "status": "ORIGINAL_PUBLIC_READBACK_AND_BOTH_NATIVE_BACKENDS_MATCH",
              "original_head": original["original_head"], "cases": matched,
              "strict_original_observer_clippy_passed": original["strict_clippy_passed"],
              "original_source_files": original["actual_original_source_files"],
              "actual_registry_packages": original["actual_registry_packages"],
              "complete_persistent_metadata_and_journal_equal": True,
              "complete_public_readback_body_equal": True,
              "all_nine_public_fields_equal": True,
              "public_invalid_errors_equal": True,
              "original_read_only_database_unchanged": True,
              "native_input_rosters_complete": True,
              "native_source_inputs": len(native["source_sha256"]),
              "native_observation_inputs": len(native["observation_input_sha256"]),
              "input_sha256": {str(path): value for path, value in inputs.items()},
              "native_consumer_integrated": False, "whole_chain_native": False, "production_activation": False}
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native-qualification", type=Path, required=True)
    parser.add_argument("--original-observation", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = compare(args.native_qualification, args.original_observation, args.output)
    print(json.dumps({key: report[key] for key in ("status", "cases", "complete_persistent_metadata_and_journal_equal")}))
