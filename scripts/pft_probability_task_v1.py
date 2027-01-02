"""Separate probability FieldTask API/CLI; Stage 1 does not implement a strict NLL gate."""
import argparse
from pathlib import Path
import platform
import sys
import time

from pft_probability_types_v1 import (
    PROFILE, PROFILE_SHA256, BudgetError, ContractError, bounded_output, canonical, decode,
    effects, fields, read_bounded, require, sha,
)
from pft_probability_contract_v1 import validate_task, unpack
from pft_probability_arithmetic_v1 import Arithmetic
from pft_probability_reports_v1 import validate_reports
from pft_probability_scalar_v1 import verify_science

_RESULT_PAYLOAD_KEYS = {"field", "per_shard_counts", "global_counts", "merge_report", "update_report",
                        "point_values", "point_diagnostics", "producer_operation_receipt"}


def _binding(manifest, manifest_hash):
    return {"profile_sha256": PROFILE_SHA256, "manifest_sha256": manifest_hash,
            "task_id": manifest["task_id"], "task_kind": manifest["task_kind"], "family": PROFILE["family"],
            "class_ids_sha256": manifest["class_ids_sha256"],
            "base_code_sha256": manifest["base_code_sha256"],
            "probability_code_sha256": manifest["probability_code_sha256"]}


def execute_task(task, *, base_module=None, probability_module=None):
    """Runs the pinned real producer. No standalone fit, SVD or ridge adapter is substituted."""
    manifest, _payloads, ctx = unpack(task)
    from pft_probability_adapter_v1 import ExecutionError, produce
    produced = produce(manifest, ctx, base_module, probability_module)
    try:
        answer = dict(schema=PROFILE["result_schema"], **_binding(manifest, task.expected_manifest_sha256),
                      **produced)
        raw = bounded_output(answer)
        require(len(raw) <= manifest["budget"]["max_result_bytes"], "DECLARED_RESULT_BUDGET", budget=True)
        return raw
    except BaseException as error:
        # A serialization refusal must not erase already observed producer calls.
        raise ExecutionError(error, produced["producer_operation_receipt"]) from error


def verify_result(task, result_raw):
    """Independent scalar/count reader. Producer modules and NumPy are never loaded here."""
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    arithmetic, metrics, manifest, ctx = None, {}, None, None
    report = {"schema": PROFILE["readback_schema"], "profile_sha256": PROFILE_SHA256,
              "numerical_task": "refused", "metrics": {}, "effects": effects(),
              "strict_log_nll_gate_implemented": False,
              "ideal_gaussian_training_bound": "not-certified-by-this-profile",
              "deployed_libm_all_input_bound": "not-certified-by-this-profile",
              "source_consistency_is_not_external_provenance": True}
    try:
        manifest, _payloads, ctx = unpack(task)
        report.update(_binding(manifest, task.expected_manifest_sha256))
        require(type(result_raw) is bytes and 0 < len(result_raw) <= manifest["budget"]["max_result_bytes"],
                "RESULT_BYTE_BUDGET", budget=True)
        report["result_sha256"] = sha(result_raw)
        result = decode(result_raw, manifest["budget"]["max_result_bytes"])
        fields(result, {"schema"} | set(_binding(manifest, task.expected_manifest_sha256)) | _RESULT_PAYLOAD_KEYS,
               "RESULT_FIELDS")
        require(result["schema"] == PROFILE["result_schema"], "RESULT_SCHEMA")
        for key, value in _binding(manifest, task.expected_manifest_sha256).items():
            require(result[key] == value, "RESULT_BINDING", {"field": key})
        arithmetic = Arithmetic(manifest["budget"]["max_reference_checkpoints"])
        metrics = verify_science(result, manifest, ctx, arithmetic)
        validate_reports(result, manifest, ctx)
        report.update(numerical_task="verified", acceptance="declared-stage1-numerics-only",
                      metrics=metrics, producer_diagnostics_scope="shape/domain claims; not independent NLL evidence")
    except BaseException as error:
        report["numerical_task"] = "indeterminate" if isinstance(error, BudgetError) else "refused"
        report["failure"] = {"code": getattr(error, "code", "REFERENCE_EXCEPTION"),
                             "exception_type": type(error).__name__, "message": str(error)[:2048],
                             "details": getattr(error, "details", {})}
        report["metrics"] = metrics
    report["reference_operation_observation"] = {
        "wall_ns_before_final_serialization": time.perf_counter_ns()-wall,
        "cpu_ns_before_final_serialization": time.process_time_ns()-cpu,
        "arithmetic": arithmetic.metadata() if arithmetic is not None else None,
        "runtime": {"python": platform.python_version(), "implementation": platform.python_implementation(),
                    "platform": sys.platform, "math_library_scope": "host stdlib math; no cross-host libm identity"},
        "source_execution_authenticated": False, "counts_are_not_billable_work": True}
    try:
        raw = bounded_output(report)
        if manifest is not None:
            require(len(raw) <= manifest["budget"]["max_result_bytes"], "DECLARED_READBACK_BUDGET", budget=True)
    except BaseException as error:
        # Preserve phase/cost observations on evidence-encoding refusal. No success certificate is returned.
        report["numerical_task"] = "indeterminate"
        report["metrics"] = {}
        report["failure"] = {"code": "READBACK_EVIDENCE_SERIALIZATION_REFUSED",
                             "exception_type": type(error).__name__, "message": str(error)[:2048],
                             "computed_metrics_not_returned": True}
        bounded_output(report)
    return report


def _create(path, value):
    raw = bounded_output(value)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        import os
        os.fsync(stream.fileno())


def _rss_observation():
    try:
        import resource
    except ImportError:
        return {"available": False, "reason": "stdlib resource unavailable on this platform"}
    unit = "KiB" if sys.platform.startswith("linux") else ("bytes" if sys.platform == "darwin" else "platform-defined")
    return {"available": True, "process_lifetime_peak": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "unit": unit, "scope": "whole process lifetime; not a fresh per-call peak"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("validate", "execute", "verify"))
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--expected-manifest-sha256", required=True)
    parser.add_argument("--payload", action="append", default=[], help="name=/absolute/or/relative/path")
    parser.add_argument("--base-module")
    parser.add_argument("--probability-module")
    parser.add_argument("--result")
    parser.add_argument("--output", required=True, help="new absolute directory; never overwrite")
    args = parser.parse_args(argv)
    out = Path(args.output)
    require(out.is_absolute() and not out.exists(), "OUTPUT_MUST_BE_NEW_ABSOLUTE_DIRECTORY")
    out.mkdir(mode=0o700)
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    status, code, observation = "failed", 1, {}
    try:
        _create(out/"REQUEST.json", {"operation": args.operation,
            "expected_manifest_sha256": args.expected_manifest_sha256, "profile_sha256": PROFILE_SHA256})
        payloads = {}
        for assignment in args.payload:
            require("=" in assignment, "PAYLOAD_ASSIGNMENT")
            name, path = assignment.split("=", 1)
            require(name not in payloads, "DUPLICATE_PAYLOAD_ASSIGNMENT")
            payloads[name] = read_bounded(path)
        task = validate_task(read_bounded(args.manifest, PROFILE["max_manifest_bytes"]),
                             args.expected_manifest_sha256, payloads)
        if args.operation == "execute":
            require(args.result is None, "UNEXPECTED_RESULT_INPUT")
            raw = execute_task(task, base_module=args.base_module, probability_module=args.probability_module)
            observation = {"result_sha256": sha(raw), "result_bytes": len(raw),
                           "producer_operation_receipt": decode(raw)["producer_operation_receipt"]}
            with (out/"RESULT.json").open("xb") as stream:
                stream.write(raw)
                stream.flush()
                import os
                os.fsync(stream.fileno())
            status, code = "producer-returned", 0
        else:
            require(args.base_module is None and args.probability_module is None, "UNUSED_PRODUCER_MODULE")
            if args.operation == "verify":
                require(args.result is not None, "RESULT_INPUT_REQUIRED")
                result = verify_result(task, read_bounded(args.result))
                _create(out/"READBACK.json", result)
                status = result["numerical_task"]
                code = 0 if status == "verified" else 2
            else:
                require(args.result is None, "UNEXPECTED_RESULT_INPUT")
                _create(out/"VALIDATED.json", {"manifest_sha256": task.expected_manifest_sha256,
                        "profile_sha256": PROFILE_SHA256, "producer_executed": False})
                status, code = "validated", 0
    except BaseException as error:
        previous_observation = observation
        observation = {"exception_type": type(error).__name__, "message": str(error)[:2048],
                       "code": getattr(error, "code", "ENTRY_EXCEPTION"),
                       "details": getattr(error, "details", {})}
        if previous_observation:
            observation["completed_operation_observation"] = previous_observation
        if hasattr(error, "receipt"):
            observation["producer_operation_receipt"] = error.receipt
        _create(out/"ERROR.json", observation)
    finally:
        _create(out/"RUN_RECEIPT.json", {"status": status, "exit_code": code, "observation": observation,
            "wall_ns_until_receipt": time.perf_counter_ns()-wall,
            "cpu_ns_until_receipt": time.process_time_ns()-cpu,
            "rss": _rss_observation(),
            "platform": sys.platform, "receipt_encoding_excluded": True,
            "effects": effects(), "source_execution_authenticated": False})
    return code


if __name__ == "__main__":
    raise SystemExit(main())
