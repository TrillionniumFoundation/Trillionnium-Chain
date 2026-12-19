"""Compare actual original public Rust observations with both executed HIA backends."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from hia.platform.generation_streaming_payment_v41.observe import fixture_rows
from hia.platform.generation_streaming_prepare_v32.error_abi import CommitPhase, INVALID_REASONS, Kind, decode_error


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


def require_qualified_metadata(native, original):
    """Admit only completed qualifications, before reading their case artifacts."""
    require(isinstance(native, dict) and isinstance(original, dict),
            "Qualification metadata must be JSON objects")
    require(native.get("status") == "ACTUAL_NATIVE_PAYMENT_AND_MACHINE_READBACK_PASS",
            "Native payment qualification did not finish successfully")
    for name in ("producer_native_execution_qualified", "source_interval_unchanged",
                 "observer_and_readback_inputs_captured"):
        require(native.get(name) is True, "Native qualification flag must be true: " + name)
    require(original.get("status") == "ORIGINAL_PUBLIC_PAYMENT_EXECUTED",
            "Original public payment qualification did not finish successfully")
    for name in ("strict_clippy_passed", "original_public_method_executed", "source_interval_unchanged",
                 "registry_interval_unchanged", "caller_inputs_captured"):
        require(original.get(name) is True, "Original qualification flag must be true: " + name)
    require(original.get("original_head") == "a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c",
            "The original public implementation was not observed")
    count = original.get("actual_original_source_files")
    require(type(count) is int and count > 0, "Actual original source file count must be a positive integer")
    caller = original.get("actual_compiled_caller")
    require(isinstance(caller, list) and "src/main.rs" in caller,
            "Actual generated Rust caller inputs were not captured")
    require(type(original.get("cases")) is int and original["cases"] == 40,
            "Original payment case count differs")
    backends = native.get("backends")
    require(isinstance(backends, dict) and set(backends) == {"direct", "selfhost"},
            "Native backend inventory differs")
    for backend in backends.values():
        require(isinstance(backend, dict) and type(backend.get("cases")) is int
                and backend["cases"] == 40, "A native payment case count differs")


def compare(native_directory, original_directory, output):
    native_directory = Path(native_directory).resolve(strict=True)
    original_directory = Path(original_directory).resolve(strict=True)
    output = Path(output).absolute()
    require(not output.exists(), "Use a fresh comparison result")
    native_path, original_path = native_directory / "result.json", original_directory / "result.json"
    inputs = {native_path: identity(native_path), original_path: identity(original_path),
              Path(__file__).resolve(): identity(Path(__file__).resolve()), HERE / "observe.py": identity(HERE / "observe.py")}
    native, original = json.loads(native_path.read_bytes()), json.loads(original_path.read_bytes())
    require_qualified_metadata(native, original)
    for relative, expected in native["source_sha256"].items():
        path = ROOT / relative
        require(identity(path) == expected, "Qualified HIA input changed: " + relative)
        inputs[path] = expected
    observer = HERE / "payment_original_observer.rs"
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
    require(len(names) == len(set(names)) == 40 and [row["name"] for row in actual_original] == names,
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
            packet = bytes.fromhex(row["packet"])
            if row["status"] == 0:
                meta = old["metadata"]
                wanted = bytes.fromhex(fixture["record"]) + meta["sequence"].to_bytes(8, "little") + bytes.fromhex(meta["root"])
                require(old["kind"] == "Success" and old["reason"] == "" and packet == wanted,
                        row["name"] + ": original success/head differs")
            else:
                error = decode_error(packet)
                require(error.commit_phase == CommitPhase.NOT_ATTEMPTED, "Unexpected failed-call COMMIT phase")
                if error.kind == Kind.INVALID:
                    require(old["kind"] == "Invalid" and old["reason"] == INVALID_REASONS[error.detail],
                            row["name"] + ": original Invalid identity differs")
                else:
                    require(error.kind == Kind.CALLBACK and error.arg0 == 7 and old["kind"] == "Owner"
                            and old["reason"] == "payment-observer-callback" and fixture["callback_failure"],
                            row["name"] + ": original owner cause differs")
        matched[backend] = len(observed)
    require(all(identity(path) == expected for path, expected in inputs.items()), "A comparison input changed")
    report = {"schema": "trnm.original-public-payment-comparison.v41",
              "status": "ORIGINAL_PUBLIC_PAYMENT_AND_BOTH_NATIVE_BACKENDS_MATCH",
              "original_head": original["original_head"], "cases": matched,
              "strict_original_observer_clippy_passed": original["strict_clippy_passed"],
              "original_source_files": original["actual_original_source_files"],
              "actual_registry_packages": original["actual_registry_packages"],
              "complete_persistent_metadata_and_journal_equal": True,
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
