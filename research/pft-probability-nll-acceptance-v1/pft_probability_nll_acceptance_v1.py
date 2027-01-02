"""Additional strict reference conditional-NLL report; Stage1 remains unchanged."""
import time
MODULE_ENTRY = time.perf_counter_ns(), time.process_time_ns()
import argparse
from fractions import Fraction
import os
from pathlib import Path
import platform
import resource
import sys

from pft_probability_nll_runtime_v1 import (
    PROFILE, PROFILE_SHA256, AcceptanceBudgetError, AcceptanceError, admit_raw_inputs,
    canonical, effects, isolated_reference, require, sha, verify_own_source,
)
from pft_probability_nll_exact_v1 import Exact, LogBounds, reference_count_error, evaluate_bound


def measured(phases, name, invoke):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    returned = False
    try:
        value = invoke()
        returned = True
        return value
    finally:
        phases[name] = {"wall_ns": time.perf_counter_ns()-wall,
                        "cpu_ns": time.process_time_ns()-cpu, "returned": returned}


def observed_call(calls, name, invoke):
    item = calls.setdefault(name, {"attempts": 0, "returns": 0, "raises": 0})
    item["attempts"] += 1
    try:
        value = invoke()
        item["returns"] += 1
        return value
    except BaseException:
        item["raises"] += 1
        raise


def failure(error):
    return {"code": getattr(error, "code", "ACCEPTANCE_EXCEPTION"),
        "exception_type": type(error).__name__, "message": str(error)[:2048],
        "details": getattr(error, "details", {})}


def acceptance_from_bound(bound):
    if bound["lower"] >= 0:
        return "certified", ("exact-coefficient-identity" if bound["coefficient_identity"]
                             else "nonnegative-sufficient-lower-bound")
    if bound["upper"] >= 0:
        return "inconclusive", "sufficient-bound-interval-crosses-zero"
    return "inconclusive", "negative-sufficient-bound-does-not-prove-actual-NLL-increase"


def accept_conditional_nll(manifest_raw, expected_manifest_sha256, payloads, result_raw, *,
        stage1_root, interval_module, expected_acceptance_freeze_sha256):
    """Recompute Stage1 from complete bound raw inputs; never accepts an external epsilon/readback."""
    started = time.perf_counter_ns(), time.process_time_ns()
    phases, calls, exact, logs = {}, {}, Exact(), None
    budget_errors = (AcceptanceBudgetError,)
    report = {"schema": PROFILE["report_schema"], "acceptance_profile_sha256": PROFILE_SHA256,
        "acceptance": "refused", "reason": "not-completed",
        "stage1_profile_sha256": PROFILE["stage1_profile_sha256"],
        "stage1_source_freeze_sha256": PROFILE["stage1_freeze_sha256"],
        "interval_source_sha256": PROFILE["interval_source_sha256"],
        "reference_conditional_nll_nonincrease_certified": False,
        "strict_reference_improvement_certified": False, "stage1_profile_promoted_or_modified": False,
        "ideal_gaussian_exp_interval_proof": False, "deployed_libm_all_input_bound": "not-certified",
        "same_bsde_after_output_normalization_claim": False, "effects": effects(),
        "reference_scope": PROFILE["reference_gate_semantics"],
        "normalized_decoder": "q_v=sum_j p_j*B_jv / sum_jw p_j*B_jw",
        "bound_scope": PROFILE["bound_semantics"],
        "source_count_intervals_are_not_producer_update_envelopes": True}
    try:
        measured(phases, "own_source_verification",
            lambda: verify_own_source(expected_acceptance_freeze_sha256))
        report["acceptance_source_freeze_sha256"] = expected_acceptance_freeze_sha256
        measured(phases, "raw_input_admission",
            lambda: admit_raw_inputs(manifest_raw, expected_manifest_sha256, payloads, result_raw))
        report["bindings"] = {"manifest_sha256": sha(manifest_raw), "result_sha256": sha(result_raw),
                              "payload_sha256": {name: sha(raw) for name, raw in sorted(payloads.items())}}
        with isolated_reference(stage1_root, interval_module, phases, measured) as (modules, engine):
            contract, task_api, types_api = [modules["pft_probability_"+name+"_v1"]
                                            for name in ("contract", "task", "types")]
            budget_errors += (types_api.BudgetError,)
            task = measured(phases, "stage1_validate_task", lambda: observed_call(calls,
                "stage1.validate_task", lambda: contract.validate_task(
                    manifest_raw, expected_manifest_sha256, payloads)))
            readback = measured(phases, "stage1_verify_result", lambda: observed_call(calls,
                "stage1.verify_result", lambda: task_api.verify_result(task, result_raw)))
            report["stage1_readback"] = readback
            report["stage1_readback_sha256"] = sha(canonical(readback))
            if readback["numerical_task"] != "verified":
                report.update(acceptance=("inconclusive" if readback["numerical_task"] == "indeterminate" else "refused"),
                              reason="stage1-readback-not-verified")
            else:
                manifest, _parsed, ctx = measured(phases, "stage1_context_unpack", lambda: observed_call(calls,
                    "stage1.unpack", lambda: contract.unpack(task)))
                result = measured(phases, "stage1_result_decode", lambda: observed_call(calls,
                    "stage1.decode_result", lambda: types_api.decode(result_raw)))
                report["bindings"].update(task_id=manifest["task_id"],
                    parent_internal_sha256=ctx["parent_internal_sha256"],
                    class_ids_sha256=manifest["class_ids_sha256"])
                if manifest["task_kind"] != "FieldUpdate":
                    report.update(acceptance="not-applicable", reason="FieldEvaluate-has-no-training-objective")
                else:
                    counts_report = readback["metrics"]["count_source_consistency"]
                    weight = exact.record_value(counts_report["exact_global_raw_weight"])
                    weight_again = exact.total(exact.f(row["weight"]) for row in ctx["rows"])
                    require(weight == weight_again, "NLL_BOUND_WEIGHT_IDENTITY")
                    if weight == 0:
                        require(result["field"]["base_field"]["readout"] == ctx["base"]["readout"],
                                "NLL_ZERO_WEIGHT_IDENTITY")
                        report.update(acceptance="not-applicable", reason="zero-total-weight-mean-undefined",
                                      coefficient_identity_verified=True)
                    else:
                        counts, errors, origin = measured(phases, "trusted_error_rederivation",
                            lambda: reference_count_error(result, ctx, counts_report, exact))
                        report["trusted_count_error"] = origin
                        logs = LogBounds(engine, exact)
                        bound = measured(phases, "strict_rational_bound", lambda: evaluate_bound(
                            ctx["base"]["readout"], result["field"]["base_field"]["readout"],
                            counts, errors, logs, exact))
                        status, reason = acceptance_from_bound(bound)
                        lower, upper = bound.pop("lower"), bound.pop("upper")
                        proof = dict(bound, reference_nll_gain_lower_bound=exact.record(lower),
                                     sufficient_bound_interval_upper=exact.record(upper),
                                     upper_bounds_only_sufficient_functional=not bound["coefficient_identity"],
                                     actual_nll_gain_enclosed=bound["coefficient_identity"])
                        report.update(acceptance=status, reason=reason, proof=proof,
                            reference_conditional_nll_nonincrease_certified=status == "certified",
                            strict_reference_improvement_certified=status == "certified" and lower > 0)
    except BaseException as error:
        report.update(acceptance=("inconclusive" if isinstance(error, budget_errors) else "refused"),
                      reason="acceptance-layer-error", failure=failure(error),
                      reference_conditional_nll_nonincrease_certified=False,
                      strict_reference_improvement_certified=False)
    report["operation_observation"] = {
        "phases": phases, "explicit_stage1_calls": calls, "outer_arithmetic": exact.metadata(),
        "outward_log": logs.metadata() if logs is not None else None,
        "interval_engine_import_completed": phases.get("isolated_log_engine_import", {}).get("returned", False),
        "stage1_validation_repeats": "validate_task, verify_result internal unpack, explicit context unpack when verified",
        "producer_calls": 0, "fit_calls": 0, "svd_calls": 0, "qr_calls": 0, "neural_backprop_calls": 0,
        "wall_ns_before_report_encoding": time.perf_counter_ns()-started[0],
        "cpu_ns_before_report_encoding": time.process_time_ns()-started[1],
        "report_encoding_excluded_from_these_totals": True, "counts_are_not_billable_work": True,
        "runtime": {"python": platform.python_version(), "platform": sys.platform}}
    encode_start = time.perf_counter_ns(), time.process_time_ns()
    try:
        raw = canonical(report)
        require(len(raw) <= PROFILE["max_report_bytes"]-16384, "ACCEPTANCE_REPORT_BYTE_BUDGET", budget=True)
    except BaseException as error:
        report.pop("proof", None)
        report.update(acceptance="inconclusive", reason="acceptance-evidence-serialization-refused",
            reference_conditional_nll_nonincrease_certified=False, strict_reference_improvement_certified=False,
            failure=failure(error), computed_proof_not_returned=True)
    report["operation_observation"]["report_validation_encoding"] = {
        "wall_ns": time.perf_counter_ns()-encode_start[0], "cpu_ns": time.process_time_ns()-encode_start[1],
        "final_caller_encoding_excluded": True}
    return report


def read_bounded(path, maximum):
    with Path(path).open("rb") as stream:
        raw = stream.read(maximum+1)
    require(0 < len(raw) <= maximum, "ACCEPTANCE_FILE_BYTE_BUDGET", budget=True)
    return raw


def create_json(path, value):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    raw = canonical(value)
    require(len(raw) <= PROFILE["max_report_bytes"], "ACCEPTANCE_REPORT_BYTE_BUDGET", budget=True)
    encoding = {"wall_ns": time.perf_counter_ns()-wall, "cpu_ns": time.process_time_ns()-cpu}
    started = time.perf_counter_ns(), time.process_time_ns()
    with path.open("xb") as stream:
        require(stream.write(raw) == len(raw), "ACCEPTANCE_EVIDENCE_SHORT_WRITE")
        stream.flush()
        os.fsync(stream.fileno())
    return {"bytes": len(raw), "sha256": sha(raw), "encoding": encoding,
            "write_wall_ns": time.perf_counter_ns()-started[0],
            "write_cpu_ns": time.process_time_ns()-started[1]}


def main(argv=None):
    imported = {"wall_ns": time.perf_counter_ns()-MODULE_ENTRY[0],
                "cpu_ns": time.process_time_ns()-MODULE_ENTRY[1]}
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "expected-manifest-sha256", "result", "stage1-root",
                 "interval-module", "expected-acceptance-freeze-sha256", "output"):
        parser.add_argument("--"+name, required=True)
    parser.add_argument("--payload", action="append", default=[])
    args = parser.parse_args(argv)
    out = Path(args.output)
    require(out.is_absolute() and not out.exists(), "ACCEPTANCE_NEW_ABSOLUTE_OUTPUT_REQUIRED")
    resolved = out.resolve()
    require(not resolved.is_relative_to(Path(__file__).resolve().parent)
            and not resolved.is_relative_to(Path(args.stage1_root).resolve()),
            "ACCEPTANCE_OUTPUT_MUST_BE_OUTSIDE_SOURCE")
    out.mkdir(mode=0o700)
    started = time.perf_counter_ns(), time.process_time_ns()
    observation, code = {}, 1
    try:
        create_json(out/"REQUEST.json", {"manifest": args.manifest,
            "expected_manifest_sha256": args.expected_manifest_sha256,
            "expected_acceptance_freeze_sha256": args.expected_acceptance_freeze_sha256,
            "profile_sha256": PROFILE_SHA256})
        payloads = {}
        for assignment in args.payload:
            require("=" in assignment, "ACCEPTANCE_PAYLOAD_ASSIGNMENT")
            name, path = assignment.split("=", 1)
            require(name not in payloads, "ACCEPTANCE_DUPLICATE_PAYLOAD_ASSIGNMENT")
            payloads[name] = read_bounded(path, 2097152)
        report = accept_conditional_nll(read_bounded(args.manifest, 65536),
            args.expected_manifest_sha256, payloads, read_bounded(args.result, 2097152),
            stage1_root=args.stage1_root, interval_module=args.interval_module,
            expected_acceptance_freeze_sha256=args.expected_acceptance_freeze_sha256)
        observation["completed_report_status"] = report["acceptance"]
        observation["completed_operation_observation"] = report["operation_observation"]
        observation["report_persistence"] = create_json(out/"ACCEPTANCE_REPORT.json", report)
        code = 0 if report["acceptance"] == "certified" else 2
    except BaseException as error:
        observation["failure"] = failure(error)
        create_json(out/"ERROR.json", observation)
    finally:
        create_json(out/"RUN_RECEIPT.json", {"exit_code": code, "observation": observation,
            "module_import_observation": imported, "wall_ns_until_receipt": time.perf_counter_ns()-started[0],
            "cpu_ns_until_receipt": time.process_time_ns()-started[1],
            "process_lifetime_peak_rss": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "rss_unit": "KiB-on-Linux; platform-resource-unit-otherwise",
            "receipt_encoding_excluded": True, "automatic_retry": False, "effects": effects()})
    return code


if __name__ == "__main__":
    raise SystemExit(main())
