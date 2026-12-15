"""Run both real native prepared-owner backends on the fixed normal corpus.

The frozen v1 retainer supplies data, never archived executable code. This gate
calls the existing v2 builders and observer without changing their acceptance
rules. Original Rust observations are retained comparisons, not a fresh run.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("TRNM_PQ_V2_SOURCE_ROOT") or HERE.parents[2]).resolve()
PREPARED_ANCHOR = "19e2d770576b0cd4fe9d9060b4a6493c88f92667"
INPUT_ANCHOR = "d7624f818394c5d365f5d610dbd125396aa3cf7d"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
RETAINER = "hia/platform/pq_release_prepared_owner_v1/retain_normal_inputs.py"
TEST = "hia/tests/test_pq_release_prepared_owner_v2.py"
INPUTS = {
    "corpus.json": "f263391e60acb90719218f478fb072927274bf1d7a3a80e2e80ac83ce61a71b3",
    "original/observations.json": "448b3bf8fa8f47b6f7917cfa3277eac605b6753286d7d0f002bcd7b84e548c82",
    "original/receipt.json": "f01c94e015a2fd570def2e19561ec4afcf14dab5562b055f6de372b0aff8e158",
}
ARCHIVES = {
    "hia/qualification/pq-release-bundle-v1/runtime-acc7/complete-native-and-normal.tar.gz":
        "3de6d056bfdef0c8f03ccc8e2bbcf645f0b125a501b0f4a64f1f99149fa20c35",
    "hia/qualification/pq-release-bundle-v1/original-api-acc7/complete-observations.tar.gz":
        "d4dcec6735b0dcde90b75902c66f6067e5fc1db7fc5c49b88483e70ac736c9b9",
}
BACKENDS = ("selfhost", "direct")
COUNTS = {
    "same_call_accepted": 5,
    "ordinary_accepted": 2,
    "root_rotations": 1,
    "original_native_recoveries": 1,
    "public_states_compared": 10,
    "public_return_projections_compared": 7,
    "root_return_projections_compared": 1,
}
NORMAL_TRUE = (
    "normal_inputs_only", "signature_execution", "cache_immutable_through_accepts",
    "generation_bound_cache_rotation", "independent_cache_recovery_equal",
    "normal_shared_initial_handle_drop_observation",
    "normal_shared_map_refcount_and_cache_binding_observation",
    "retained_original_public_api_comparison",
)
OPEN_SCOPE = (
    "fresh_original_rust_execution", "complete_original_gate", "whole_owner_gate",
    "constant_time_qualified", "all_error_equivalence_qualified",
    "complete_last_owner_leak_qualification", "shared_material_cache_reuse_executed",
    "production_activation", "retirement_accepted",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def file_identity(path):
    return identity(Path(path).read_bytes())


def save(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def wrapper_sources():
    return {str(path): file_identity(path) for path in (
        Path(__file__).resolve(), HERE.parents[2] / TEST, ROOT / RETAINER,
        HERE / "observe_normal.py",
    )}


def qualify(output, *, compiler=None):
    if not __debug__:
        raise RuntimeError("The normal regression gate requires non-optimized Python")
    output = Path(output)
    require(output.is_absolute(), "Evidence output must be absolute and fresh")
    output.mkdir(parents=True, exist_ok=False)
    (output / "commands").mkdir()
    started = time.monotonic()
    report = {
        "schema": "trnm.pq-prepared-owner-normal-gate.v2", "status": "FAIL",
        "normal_inputs_only": True, "fresh_original_rust_execution": False,
        "complete_original_gate": False, "whole_owner_gate": False,
        "constant_time_qualified": False, "all_error_equivalence_qualified": False,
        "production_activation": False, "retirement_accepted": False,
        "native_regression_executed": False, "executed_backends": [],
        "commands": [], "backends": {},
    }

    def command(phase, argv, timeout):
        entry = {"phase": phase, "argv": [str(arg) for arg in argv],
                 "cwd": str(ROOT), "timeout_seconds": timeout, "status": "STARTED"}
        report["commands"].append(entry)
        save(output / "result.json", report)
        stdout, stderr = b"", b""
        before = time.monotonic()
        try:
            environment = dict(os.environ)
            environment.update(PYTHONDONTWRITEBYTECODE="1",
                               TRNM_PQ_V2_SOURCE_ROOT=str(ROOT))
            completed = subprocess.run(entry["argv"], cwd=ROOT, env=environment,
                                       capture_output=True, timeout=timeout)
            stdout, stderr = completed.stdout, completed.stderr
            entry.update(returncode=completed.returncode, timed_out=False,
                         status="PASS" if completed.returncode == 0 else "FAIL")
            require(completed.returncode == 0, "Normal gate command failed: " + phase)
            return stdout
        except subprocess.TimeoutExpired as error:
            stdout, stderr = error.stdout or b"", error.stderr or b""
            entry.update(returncode=None, timed_out=True, status="FAIL",
                         traceback=traceback.format_exc())
            raise
        except BaseException:
            entry["status"] = "FAIL"
            entry["traceback"] = traceback.format_exc()
            raise
        finally:
            for stream, raw in (("stdout", stdout), ("stderr", stderr)):
                path = output / "commands" / (phase + "." + stream)
                path.write_bytes(raw)
                entry[stream] = {"path": path.relative_to(output).as_posix(), **identity(raw)}
            entry["seconds"] = time.monotonic() - before
            save(output / "result.json", report)

    try:
        selected = compiler or os.environ.get("HIA_NATIVE_COMPILER")
        require(bool(selected), "HIA_NATIVE_COMPILER must name the actual fixed native compiler")
        compiler = Path(selected).resolve(strict=True)
        require(os.environ.get("HIA_NATIVE_COMPILER_SHA256") == COMPILER_SHA256
                and file_identity(compiler)["sha256"] == COMPILER_SHA256,
                "The exact fixed native compiler and its declared digest are required")
        report["compiler"] = {"path": str(compiler), **file_identity(compiler)}
        report["source_before"] = wrapper_sources()
        frozen = command("retainer-source", [
            "git", "-C", ROOT, "cat-file", "blob", PREPARED_ANCHOR + ":" + RETAINER,
        ], 30)
        require((ROOT / RETAINER).read_bytes() == frozen, "The frozen input retainer differs")
        report["retainer"] = {"path": RETAINER, "anchor": PREPARED_ANCHOR, **identity(frozen)}
        command("retain-inputs", [
            sys.executable, "-B", ROOT / RETAINER, "--output", output / "inputs",
        ], 180)
        retained = json.loads((output / "inputs/input-receipt.json").read_bytes())
        require(retained["schema"] == "trnm.pq-prepared-owner-normal-inputs.v1"
                and retained["anchor"] == INPUT_ANCHOR
                and retained["archived_code_executed"] is False,
                "The normal input provenance differs")
        require(set(retained["archives"]) == set(ARCHIVES)
                and all(retained["archives"][name]["sha256"] == expected
                        for name, expected in ARCHIVES.items()),
                "The fixed historical archives differ")
        require(set(retained["files"]) == set(INPUTS), "The retained input member set differs")
        actual_inputs = {name: file_identity(output / "inputs" / name) for name in INPUTS}
        require(all(actual_inputs[name]["sha256"] == expected
                    and all(retained["files"][name][key] == actual_inputs[name][key]
                            for key in ("bytes", "sha256"))
                    for name, expected in INPUTS.items()), "The retained exact normal inputs differ")
        report["inputs"] = actual_inputs
        report["input_receipt"] = file_identity(output / "inputs/input-receipt.json")
        report["archives"] = retained["archives"]

        builds, normals, objects = {}, {}, {}
        for backend in BACKENDS:
            (output / backend).mkdir()
            build_directory = output / backend / "build"
            normal_directory = output / backend / "normal"
            arguments = [sys.executable, "-B", HERE / "build.py",
                         "--output", build_directory, "--backend", backend]
            if backend == "selfhost":
                arguments.extend(("--compiler", compiler))
            command(backend + "-build", arguments, 900)
            build = json.loads((build_directory / "build.json").read_bytes())
            image = build_directory / "pq-prepared-owner-v2.so"
            require(build["schema"] == "trnm.pq-prepared-owner-build.v2"
                    and build["status"] == "LINKED_NOT_EXECUTED"
                    and build["backend"] == backend
                    and build["native_compiled"] is True
                    and build["source_unchanged"] is True
                    and build["owner_sidecar_integrated"] is True
                    and build["authored_isa_emitted_by_hia"] is True
                    and build["c_runtime_bridges_linked"] is False
                    and build["fallback_used"] is False
                    and build["runtime_image_mutation"] is False
                    and build["image"] == file_identity(image),
                    "A real source-bound native build is required: " + backend)
            command(backend + "-normal", [
                sys.executable, "-B", HERE / "observe_normal.py", "--library", image,
                "--corpus", output / "inputs/corpus.json",
                "--original-observations", output / "inputs/original",
                "--output", normal_directory,
            ], 180)
            normal = json.loads((normal_directory / "result.json").read_bytes())
            require(normal["schema"] == "trnm.pq-prepared-owner-normal.v2"
                    and normal["status"] == "NORMAL_DOMAIN_PASS"
                    and normal["library"]["backend"] == backend
                    and normal["library"]["image"] == build["image"]
                    and normal["library"]["build"] == file_identity(build_directory / "build.json")
                    and normal["corpus"] == actual_inputs["corpus.json"]
                    and normal["original_observations"] == actual_inputs["original/observations.json"]
                    and normal["original_receipt"] == actual_inputs["original/receipt.json"]
                    and normal["runner"] == file_identity(HERE / "observe_normal.py"),
                    "The actual native normal comparison differs: " + backend)
            require(all(normal[name] is True for name in NORMAL_TRUE)
                    and all(normal[name] is False for name in OPEN_SCOPE)
                    and all(normal[name] == expected for name, expected in COUNTS.items())
                    and normal["shared_material_reference_observations"] == [3, 2, 1]
                    and normal["live_public_handles_remaining"] == 0
                    and normal["source_before"] == normal["source_after"],
                    "Normal execution, final cleanup or evidence scope differs: " + backend)
            objects[backend] = {}
            for kind in ("lifetime", "bundle_bridge"):
                emitted = build_directory / (kind + "-owner.o")
                independent = build_directory / (kind + "-reference.o")
                require(emitted.read_bytes() == independent.read_bytes(),
                        "Actual HIA emission differs from independent assembly: " + kind)
                expected = {key: build["native_bridge_objects"][kind][key]
                            for key in ("bytes", "sha256")}
                require(file_identity(emitted) == expected, "Emitted object identity differs")
                objects[backend][kind] = expected
            builds[backend], normals[backend] = build, normal
            report["native_regression_executed"] = True
            report["executed_backends"].append(backend)
            report["backends"][backend] = {
                "build_receipt": file_identity(build_directory / "build.json"),
                "normal_receipt": file_identity(normal_directory / "result.json"),
                "image": build["image"], "build_status": build["status"],
                "native_compiled": build["native_compiled"],
                "authored_isa_emitted_by_hia": build["authored_isa_emitted_by_hia"],
                "c_runtime_bridges_linked": build["c_runtime_bridges_linked"],
                "native_object_identities": objects[backend],
                "exports": len(build["exports"]), "imports": build["imports"],
                "normal": {key: normal[key] for key in (
                    "status", *COUNTS, *NORMAL_TRUE, *OPEN_SCOPE,
                    "shared_material_reference_observations", "live_public_handles_remaining",
                )},
            }
            save(output / "result.json", report)

        require(objects["selfhost"] == objects["direct"],
                "The two actual HIA backends emitted different bridge objects")
        for key in ("rows", "cache_snapshots", "shared_material_reference_observations",
                    "source_before", "source_after"):
            require(normals["selfhost"][key] == normals["direct"][key],
                    "The two executed native backends disagree: " + key)
        for backend, build in builds.items():
            base = output / backend / "build"
            require(all(file_identity(path) == expected
                        for path, expected in normals[backend]["source_before"].items())
                    and all(file_identity(path) == expected for path, expected in build["inputs"].items())
                    and all(file_identity(base / path) == expected
                            for path, expected in build["artifacts"].items())
                    and file_identity(base / "build.json") == report["backends"][backend]["build_receipt"]
                    and file_identity(base.parent / "normal/result.json")
                        == report["backends"][backend]["normal_receipt"],
                    "A source, native artifact or raw receipt changed in the complete gate interval")
        require(all(file_identity(output / "inputs" / name) == expected
                    for name, expected in actual_inputs.items())
                and file_identity(output / "inputs/input-receipt.json") == report["input_receipt"],
                "The retained inputs changed during the native gate")
        report["source_after"] = wrapper_sources()
        require(report["source_after"] == report["source_before"]
                and file_identity(compiler) == {key: report["compiler"][key]
                                               for key in ("bytes", "sha256")},
                "The wrapper source or fixed compiler changed during the native gate")
        report.update(
            status="NORMAL_DOMAIN_PASS", source_unchanged=True,
            normal_rows_equal=True, cache_snapshots_equal=True,
            shared_material_observations_equal=True, emitted_bridge_objects_equal=True,
        )
    except BaseException:
        report.update(status="FAIL", traceback=traceback.format_exc())
        raise
    finally:
        report["seconds"] = time.monotonic() - started
        save(output / "result.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--compiler", type=Path)
    arguments = parser.parse_args()
    report = qualify(arguments.output, compiler=arguments.compiler)
    print(json.dumps({key: report[key] for key in (
        "status", "executed_backends", "native_regression_executed", "seconds",
    )}, sort_keys=True))


if __name__ == "__main__":
    main()
