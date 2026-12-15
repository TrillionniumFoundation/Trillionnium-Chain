"""Fresh repository native builds versus actual original public constructors."""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from hia.platform.generation_sqlite_readback_current_v11 import qualify as original
from hia.platform.generation_witness_binding_v15.binding import bind_sources, frozen_inputs, REFERENCE
from hia.platform.generation_witness_binding_v15.build import build
from hia.tools.toolchain import HIA_ROOT, pinned_toolchain
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
REVISION = "f33d8da316de8fdf27b504371f1a5310997ff548"
CASE_NAMES = (
    "generation_one", "generation_two", "generation_256", "generation_i64_max",
    "last_context_byte", "role_order_reversed", "second_key_pair", "first_context_byte",
    "context_zero", "generation_zero", "generation_above_i64", "generation_u64_max",
    "witness_truncated", "witness_appended", "witness_der_prefix",
    "writer_truncated", "writer_appended", "writer_der_prefix",
    "identity_not_separated", "witness_before_writer", "context_before_der",
    "writer_der_before_separation", "generation_before_identity",
    "writer_pin_matches", "writer_pin_mismatch", "second_writer_pin_matches",
    "second_writer_pin_mismatch",
)


def require(value, message):
    if not value:
        raise AssertionError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def regular(path):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path
            and path.is_file() and not path.is_symlink(), "Canonical regular input required: " + str(path))
    return path


def file_identity(path):
    return identity(regular(path).read_bytes())


def unique_keys(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, "Duplicate JSON key: " + key)
        value[key] = item
    return value


def read_json(path):
    return json.loads(regular(path).read_bytes(), object_pairs_hook=unique_keys)


def save(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def toolchain_snapshot(root, reference_root):
    # Use the existing exact public-CI contract unchanged. It requires every
    # hepta/ and tools/ input plus original bootstrap pins, checks actual Git
    # blob identities/modes, and records that historical payload is not complete.
    source = reference_root / "scripts/ci/hia_exact_ci_inputs.py"
    spec = importlib.util.spec_from_file_location("original_v15_exact_ci_inputs", source)
    require(spec is not None and spec.loader is not None, "Actual original CI input helper missing")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = module.hepta_snapshot(root)
    return {"original_method": "scripts/ci/hia_exact_ci_inputs.py::hepta_snapshot",
            "original_helper": file_identity(source), "capture": result}


def original_reference(original, output, execute):
    oracle = output / "original-generation-binding-v15-reference"
    oracle_record = None

    def paired(argv, **options):
        nonlocal oracle_record
        result = execute(argv, **options)
        args = [os.fspath(value) for value in argv]
        source = str(original.REFERENCE)
        if source in args:
            require(args.count(source) == 1 and args[-3] == source and args[-2] == "-o"
                    and oracle_record is None, "Original reference link shape changed")
            command = [*args[:-3], str(REFERENCE), "-o", str(oracle)]
            execute(command, **options)
            oracle_record = {"image": file_identity(oracle), "path": str(oracle),
                             "source": file_identity(REFERENCE), "argv": command,
                             "same_actual_fresh_original_libraries": True,
                             "original_reference_source_and_command_unchanged": True}
        return result

    original_binary, receipt = original.original_reference(output, paired)
    require(oracle_record is not None and oracle.is_file(), "Actual v15 oracle link did not run")
    return oracle, {"unchanged_original_reference": receipt,
                    "unchanged_original_binary": file_identity(original_binary), "oracle": oracle_record}


def native_cases(inputs):
    require(inputs["schema"] == "trnm.generation-witness-binding-inputs.v15"
            and inputs["oracle_results_included"] is False
            and inputs["actual_original_key_provisioning"] is True
            and inputs["production_authority_pins"] is False,
            "Original input-only provisioning claim differs")
    rows = inputs["cases"]
    require(tuple(row["case"] for row in rows) == CASE_NAMES, "Fixed semantic case roster differs")
    result = []
    for row in rows:
        op = row["op"]
        raw = b"GWB15V1\0" + op.to_bytes(8, "little")
        if op == 0:
            context = bytes.fromhex(row["context"])
            witness, writer = bytes.fromhex(row["witness_spki"]), bytes.fromhex(row["writer_spki"])
            require(len(context) == 64, "Fixture context extent differs")
            raw += (row["generation"].to_bytes(8, "big") + context
                    + len(witness).to_bytes(8, "little") + len(writer).to_bytes(8, "little")
                    + witness + writer)
        else:
            require(op == 1, "Unknown original fixture operation")
            expected, actual = bytes.fromhex(row["expected_writer_id"]), bytes.fromhex(row["actual_writer_id"])
            require(len(expected) == len(actual) == 32, "Owned-key fixture ID extent differs")
            raw += expected + actual
        result.append({"case": row["case"], "op": op, "request_hex": raw.hex()})
    return result


def compare(original_result, observations, original_directory, requests):
    require(original_result["schema"] == "trnm.generation-witness-binding-original.v15"
            and original_result["status"] == "ORIGINAL_OBSERVED"
            and original_result["actual_original_public_methods"] is True
            and original_result["candidate_image_loaded"] is False
            and original_result["candidate_results_read"] is False,
            "Actual independent original constructor observations are missing")
    require(all(original_result[name] is True for name in (
        "verifier_expansion_retained", "signing_key_custody_retained", "transport_owner_retained"))
        and original_result["production_authority_pins"] is False,
        "Retained original constructor boundary changed")
    rows = original_result["cases"]
    require(tuple(row["case"] for row in rows) == CASE_NAMES,
            "Actual original constructor case roster changed")
    require(Counter(row["status"] for row in rows) == {0: 10, 101: 6, 102: 4, 103: 4, 104: 1, 105: 2},
            "Actual original semantic outcome census changed")
    expected_outputs = []
    for index, row in enumerate(rows):
        require(row["op"] == requests[index]["op"], "Original fixture operation changed")
        expected = bytearray(8192)
        if row["status"] == 0:
            expected[:8] = b"GWB15R1\0"
            expected[8:16] = row["op"].to_bytes(8, "little")
            if row["op"] == 0:
                canonical = bytes.fromhex(row["canonical"])
                require(len(canonical) == 4071 and all(row[name] is True for name in (
                    "canonical_persisted", "actual_original_verifier_expansion",
                    "actual_original_durable_registration")), "Actual original canonical ownership missing")
                persisted = regular(original_directory / row["case"] / "original-canonical.bin").read_bytes()
                require(persisted == canonical, "Persisted original SQLite canonical bytes differ")
                expected[16:24] = len(canonical).to_bytes(8, "little")
                for key, start, extent in (("binding_id", 24, 64), ("witness_id", 88, 32), ("writer_id", 120, 32)):
                    raw = bytes.fromhex(row[key])
                    require(len(raw) == extent, "Actual original digest extent changed")
                    expected[start:start + extent] = raw
                expected[152:152 + len(canonical)] = canonical
        if row["op"] == 0:
            require(row["original_generation_constructor"] is True,
                    "Actual public generation constructor was not called")
        else:
            require(all(row[name] is True for name in ("actual_original_client_constructor",
                        "actual_owned_signing_key", "actual_unix_stream_owner"))
                    and row["transport_exchanges"] == 0,
                    "Actual public owned-client constructor was not called")
        expected_outputs.append(bytes(expected))
    comparisons = {}
    for backend, (native, directory) in observations.items():
        require(native["schema"] == "trnm.generation-witness-binding-native-observation.v15"
                and native["status"] == "NATIVE_OBSERVED" and native["sealed_memfd"] is True
                and native["host_business_modules_loaded"] == []
                and native["original_oracle_result_available"] is False,
                "Independent native observation boundary changed")
        require(tuple(row["case"] for row in native["cases"]) == CASE_NAMES,
                "Actual native case roster changed")
        comparisons[backend] = []
        for observed, reference, request, expected in zip(
                native["cases"], rows, requests, expected_outputs, strict=True):
            actual = regular(directory / observed["output_file"]).read_bytes()
            raw = regular(directory / observed["request_file"]).read_bytes()
            require(raw.hex() == request["request_hex"]
                    and identity(raw) == {"bytes": observed["request_bytes"], "sha256": observed["request_sha256"]}
                    and identity(actual) == {"bytes": observed["output_bytes"], "sha256": observed["output_sha256"]},
                    "Actual retained native input/output bytes changed")
            require(observed["op"] == reference["op"]
                    and observed["abi_status"] == 0 and observed["full_return"] == reference["status"]
                    and observed["status"] == reference["status"]
                    and all(observed[name] is True for name in ("input_unchanged", "output_guard", "scratch_guard"))
                    and actual == expected,
                    "Actual native/original semantic difference: " + backend + ":" + reference["case"])
            comparisons[backend].append({"case": reference["case"], "op": reference["op"],
                "status": reference["status"], "whole_output_equal": True,
                "actual_native_output": identity(actual), "actual_original_framed_output": identity(expected)})
    return comparisons


def source_snapshot(execute):
    result = original.source_snapshot(execute)
    for path, raw in bind_sources().items():
        require(path.read_bytes() == raw, "Repository binding source changed during capture")
        key = path.relative_to(ROOT).as_posix()
        value = identity(raw)
        require(key not in result or result[key] == value, "Nested source intervals disagree")
        result[key] = value
    return result


def qualify(output):
    output = Path(output)
    require(output.is_absolute() and output.resolve() == output and not output.exists()
            and output != ROOT and ROOT not in output.parents,
            "Fresh canonical qualification output outside source required")
    output.mkdir(mode=0o700, parents=True)
    require(original.ROOT == ROOT, "Actual original qualifier belongs to another repository")
    execute = original.Commands(output)
    report = {"schema": "trnm.generation-witness-binding-normal-gate.v15", "status": "FAIL",
              "actual_reference_root": str(ROOT), "source_layout": "repository",
              "semantic_binding_qualified": False, "fresh_native_builds": False,
              "previous_native_images_reused": False, "previous_results_reused": False,
              "native_constructor_authentication_retired": False, "full_constructor_retired": False,
              "verifier_expansion_and_custody_retained": True, "production_activation": False,
              "whole_chain_native": False, "runtime_hashes_in_hia": True,
              "normal_constructor_validation_only": True, "all_input_domains_proven": False}
    started = time.monotonic()
    try:
        execute(["bash", ROOT / "scripts/project-preflight.sh", "--dev"], timeout=180)
        require(not sys.flags.optimize and not os.environ.get("PYTHONOPTIMIZE"),
                "Ordinary Python semantics required")
        report["source_before"] = source_snapshot(execute)
        report["git_before"] = execute(["git", "rev-parse", "HEAD", "HEAD^{tree}"]).stdout.decode().splitlines()
        report["git_worktree_before"] = execute([
            "git", "status", "--porcelain=v1", "--untracked-files=all"]).stdout.decode().splitlines()
        report["source_commit_matches_entire_worktree"] = not report["git_worktree_before"]
        compiler = os.environ.get("HIA_NATIVE_COMPILER")
        require(compiler and os.environ.get("HIA_NATIVE_COMPILER_SHA256") == COMPILER_SHA256,
                "Explicit fixed HIA compiler required")
        compiler = Path(compiler)
        compiler_before = file_identity(compiler)
        require(compiler_before["sha256"] == COMPILER_SHA256, "Actual fixed HIA compiler bytes changed")
        tool_root, _ = pinned_toolchain()
        report["toolchain_before"] = toolchain_snapshot(tool_root, ROOT)
        frozen = frozen_inputs()
        report["layout_transition"] = {
            "original_draft_result_provenance_only": frozen["qualified_draft_result"],
            "changes": frozen["layout_changes"],
            "unchanged_qualified_sources": frozen["qualified_draft_sources"],
            "qualified_draft_manifest_sha256": frozen["qualified_draft_manifest_sha256"],
            "current_component_manifest": file_identity(HIA_ROOT / "components.json"),
            "adapted_source_identities": {name: file_identity(HERE / name)
                                          for name in ("build.py", "qualify.py", "authoring/generate_owner.py")},
        }
        oracle, reference = original_reference(original, output, execute)
        report["original_build"] = reference
        oracle_image = file_identity(oracle)
        inputs_directory = output / "inputs"
        original_directory = output / "original"
        execute([oracle, "--inputs", inputs_directory], timeout=90)
        inputs_path = inputs_directory / "cases.json"
        input_identity = file_identity(inputs_path)
        requests = native_cases(read_json(inputs_path))
        report["inputs"] = input_identity
        builds, observations, order = {}, {}, []
        for backend in ("direct", "selfhost"):
            require(not original_directory.exists(), "Original acceptance output predates native observation")
            build_directory = output / (backend + "-build")
            image, emitted = build(backend, build_directory)
            require(emitted["status"] == "NATIVE_EMITTED_NOT_QUALIFIED"
                    and emitted["fresh_native_emission"] is True
                    and emitted["qualified_hia_program_preserved"] is True,
                    "Actual repository native emission is missing")
            builds[backend] = {"image": str(image), "image_identity": file_identity(image),
                "build_receipt": file_identity(build_directory / "build.json"),
                "native_receipt": file_identity(build_directory / "native-build.json"),
                "actual_build": emitted, "fresh_emission": True}
            directory = output / ("native-" + backend)
            request_path = output / (backend + "-request.json")
            save(request_path, {"image": str(image), "sha256": builds[backend]["image_identity"]["sha256"],
                                "output": str(directory), "cases": requests})
            begin = time.monotonic_ns()
            result = execute([sys.executable, "-I", "-B", HERE / "native_host.py", request_path], timeout=90)
            end = time.monotonic_ns()
            actual = read_json(directory / "result.json")
            require(not result.stderr and json.loads(result.stdout) == actual
                    and actual["image_sha256"] == builds[backend]["image_identity"]["sha256"]
                    and actual["image_bytes"] == builds[backend]["image_identity"]["bytes"],
                    "Native observer bytes or actual image binding differ")
            observations[backend] = (actual, directory)
            order.append({"operation": "native_" + backend, "start_monotonic_ns": begin,
                          "end_monotonic_ns": end, "original_acceptance_directory_absent": True})
        report["builds"] = builds
        require(not original_directory.exists(), "Original acceptance output already exists")
        begin = time.monotonic_ns()
        result = execute([oracle, "--oracle", inputs_directory, original_directory], timeout=120)
        end = time.monotonic_ns()
        original_result = read_json(original_directory / "result.json")
        require(not result.stderr and json.loads(result.stdout) == original_result,
                "Original observer bytes or diagnostics differ")
        order.append({"operation": "actual_original_constructors", "start_monotonic_ns": begin,
                      "end_monotonic_ns": end})
        require(order[0]["end_monotonic_ns"] <= order[1]["start_monotonic_ns"]
                and order[1]["end_monotonic_ns"] <= order[2]["start_monotonic_ns"],
                "Native-before-original execution order differs")
        report["execution_order"] = order
        report["comparisons"] = compare(original_result, observations, original_directory, requests)
        require(file_identity(inputs_path) == input_identity and file_identity(oracle) == oracle_image,
                "Actual original input or executable changed")
        for backend, bound in builds.items():
            directory = output / (backend + "-build")
            require(file_identity(Path(bound["image"])) == bound["image_identity"]
                    and file_identity(directory / "build.json") == bound["build_receipt"]
                    and file_identity(directory / "native-build.json") == bound["native_receipt"],
                    "Actual fresh artifact or receipt changed")
        report["source_after"] = source_snapshot(execute)
        report["git_after"] = execute(["git", "rev-parse", "HEAD", "HEAD^{tree}"]).stdout.decode().splitlines()
        report["git_worktree_after"] = execute([
            "git", "status", "--porcelain=v1", "--untracked-files=all"]).stdout.decode().splitlines()
        report["toolchain_after"] = toolchain_snapshot(tool_root, ROOT)
        require(report["source_before"] == report["source_after"]
                and report["git_before"] == report["git_after"]
                and report["git_worktree_before"] == report["git_worktree_after"]
                and report["toolchain_before"] == report["toolchain_after"]
                and file_identity(compiler) == compiler_before,
                "Actual source, compiler or Git interval changed")
        report.update(status="SEMANTIC_DOMAIN_PASS", semantic_binding_qualified=True,
                      fresh_native_builds=True, qualified_hia_program_preserved=True,
                      original_oracle_source_unchanged=True,
                      actual_original_cases=27, actual_native_calls=54, actual_native_binding_calls=46,
                      actual_native_writer_pin_calls=8, actual_original_persisted_canonical_rows=8,
                      actual_original_owned_client_constructors=4,
                      actual_native_successful_canonical_outputs=16,
                      source_interval_unchanged=True, both_native_observations_before_original=True,
                      original_oracle_results_supplied_to_native=False, production_authority_pins=False,
                      compiler={"path": str(compiler), **compiler_before})
    except BaseException as error:
        report["error"] = repr(error)
        (output / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        report["elapsed_seconds"] = time.monotonic() - started
        report["commands"] = execute.rows
        save(output / "result.json", report)
        print(json.dumps({key: report[key] for key in (
            "status", "actual_original_cases", "actual_native_calls", "actual_original_persisted_canonical_rows",
            "semantic_binding_qualified", "full_constructor_retired", "error") if key in report}, sort_keys=True))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    qualify(args.output)


if __name__ == "__main__":
    main()

