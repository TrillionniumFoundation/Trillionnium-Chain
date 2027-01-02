"""Strict producer report shapes. Scalar checks, not these claims, determine readback status."""
from pft_probability_types_v1 import PROFILE, canonical, fields, integer, real, require

COUNT_KEYS = {
    "operation", "sample_rows", "raw_weight_total", "parent_sha256", "simplex_max_abs",
    "gate_sum_max_abs", "responsibility_sum_max_abs", "simplex_absolute_tolerance",
    "count_mass_absolute_error", "count_mass_relative_tolerance", "weighted_parent_raw_log_score",
    "zero_gate_entries", "source_authenticated",
}
UPDATE_KEYS = {
    "fixed_surrogate_ce_before", "fixed_surrogate_ce_after", "weighted_forward_readout_log_ratio",
    "weighted_reverse_readout_log_ratio", "surrogate_identity_residual",
    "surrogate_coefficient_stationarity_max_abs", "diagnostic_scale", "diagnostic_tolerance",
    "diagnostic_absolute_tolerance", "diagnostic_relative_tolerance", "exact_kl_interpretation_requires_exact_simplex",
    "operation", "retention", "parent_sha256", "row_totals", "globally_zero_count_rows",
    "untouched_zero_rows", "parent_simplex_max_abs", "candidate_simplex_max_abs",
    "simplex_absolute_tolerance", "minimum_coefficient_retention_gap", "source_authenticated",
    "neural_backward_calls", "gradient_optimizer_steps", "one_step_global_mle_claim",
}
POINT_KEYS = {
    "probability_z_scalar_entries", "probability_z_scalar_limit", "probability_sum_max_abs",
    "probability_sum_tolerance", "z_sum_max_abs", "z_scale", "z_sum_tolerance",
    "posthoc_output_normalization", "strict_categorical_kernel_claim", "all_input_libm_proof",
}


def count_report(report, packet, k):
    fields(report, COUNT_KEYS, "COUNT_REPORT_FIELDS")
    require(report["operation"] == "raw-fixed-parent-responsibility-counts"
            and report["parent_sha256"] == packet["parent_internal_sha256"]
            and report["source_authenticated"] is False, "COUNT_REPORT_IDENTITY")
    require(integer(report["sample_rows"], 1, 256) == packet["sample_rows"]
            and real(report["raw_weight_total"]) == real(packet["total_weight"]), "COUNT_REPORT_BINDING")
    integer(report["zero_gate_entries"], 0, packet["sample_rows"]*k)
    for name in COUNT_KEYS - {"operation", "parent_sha256", "source_authenticated", "sample_rows", "zero_gate_entries"}:
        real(report[name])
    require(report["simplex_absolute_tolerance"] == 1e-12
            and report["count_mass_relative_tolerance"] == 1e-11, "COUNT_REPORT_PROFILE")


def update_report(report, manifest, ctx):
    fields(report, UPDATE_KEYS, "UPDATE_REPORT_FIELDS")
    require(report["operation"] == "closed-fixed-parent-probability-update"
            and report["parent_sha256"] == ctx["parent_internal_sha256"]
            and real(report["retention"]) == real(manifest["retention"]), "UPDATE_REPORT_BINDING")
    for name in ("source_authenticated", "one_step_global_mle_claim"):
        require(report[name] is False, "UPDATE_REPORT_CLAIM")
    require(report["exact_kl_interpretation_requires_exact_simplex"] is True
            and report["untouched_zero_rows"] is True, "UPDATE_REPORT_CLAIM")
    integer(report["neural_backward_calls"], 0, 0)
    integer(report["gradient_optimizer_steps"], 0, 0)
    integer(report["globally_zero_count_rows"], 0, ctx["k"])
    totals = report["row_totals"]
    require(type(totals) is list and len(totals) == ctx["k"], "UPDATE_ROW_TOTALS")
    require(all(real(x) >= 0 for x in totals), "UPDATE_ROW_TOTALS")
    skip = {"operation", "parent_sha256", "source_authenticated", "one_step_global_mle_claim",
            "exact_kl_interpretation_requires_exact_simplex", "untouched_zero_rows", "row_totals"}
    for name in UPDATE_KEYS - skip:
        real(report[name])
    require(report["simplex_absolute_tolerance"] == 1e-12
            and report["diagnostic_absolute_tolerance"] == 1e-10
            and report["diagnostic_relative_tolerance"] == 1e-9, "UPDATE_REPORT_PROFILE")


def point_report(report, ctx):
    fields(report, POINT_KEYS, "POINT_DIAGNOSTIC_FIELDS")
    require(integer(report["probability_z_scalar_entries"], 1, PROFILE["max_array_elements"]) ==
            len(ctx["query"]["x"])*ctx["v"]*ctx["d"], "POINT_DIAGNOSTIC_SHAPE")
    require(report["probability_z_scalar_limit"] == 4194304
            and report["probability_sum_tolerance"] == 5e-12, "POINT_DIAGNOSTIC_PROFILE")
    for key in ("posthoc_output_normalization", "strict_categorical_kernel_claim", "all_input_libm_proof"):
        require(report[key] is False, "POINT_DIAGNOSTIC_CLAIM")
    for key in ("probability_sum_max_abs", "z_sum_max_abs", "z_scale", "z_sum_tolerance"):
        require(real(report[key]) >= 0, "POINT_DIAGNOSTIC_DOMAIN")


def operation_receipt(receipt, manifest, ctx):
    fields(receipt, {"scope", "events", "attempted_calls", "returned_calls", "raised_calls",
        "elapsed_wall_ns_before_final_serialization", "elapsed_cpu_ns_before_final_serialization",
        "runtime", "physical_execution_authenticated", "billable_work_claim"}, "OPERATION_RECEIPT_FIELDS")
    require(receipt["scope"] == "in-process-top-level-API-observations-including-nested-cost"
            and receipt["physical_execution_authenticated"] is False
            and receipt["billable_work_claim"] is False, "OPERATION_RECEIPT_CLAIM")
    expected = [("load_base_source", {}), ("load_probability_source", {}), ("GaussianField.from_dict", {})]
    if manifest["task_kind"] == "FieldUpdate":
        expected += [("responsibility_counts", {"shard_id": shard["shard_id"],
                     "rows": len(shard["ordered_sample_ids"]), "fit_time": 0.0}) for shard in ctx["shards"]]
        expected += [("merge_counts", {"shards": len(ctx["shards"]), "local_normalization": False}),
                     ("update_from_counts", {"updates": 1, "uses_global_raw_counts": True})]
    expected += [("probability_outputs", {"query_rows": len(ctx["query"]["x"]), "computes_z": True})]
    events = receipt["events"]
    require(type(events) is list and len(events) == len(expected), "OPERATION_EVENT_COUNT")
    for i, (event, (operation, metadata)) in enumerate(zip(events, expected), 1):
        fields(event, {"sequence", "operation", "status", "metadata", "inclusive_wall_ns", "inclusive_cpu_ns"},
               "OPERATION_EVENT_FIELDS")
        require(integer(event["sequence"], 1, len(expected)) == i and event["operation"] == operation
                and event["status"] == "returned" and canonical(event["metadata"]) == canonical(metadata),
                "OPERATION_EVENT_ORDER")
        integer(event["inclusive_wall_ns"], 0, 10**18)
        integer(event["inclusive_cpu_ns"], 0, 10**18)
    require(integer(receipt["attempted_calls"], 0, 32) == len(expected)
            and integer(receipt["returned_calls"], 0, 32) == len(expected)
            and integer(receipt["raised_calls"], 0, 0) == 0, "OPERATION_TOTALS")
    for name in ("elapsed_wall_ns_before_final_serialization", "elapsed_cpu_ns_before_final_serialization"):
        integer(receipt[name], 0, 10**18)
    fields(receipt["runtime"], {"python", "implementation", "numpy", "scipy"}, "RUNTIME_FIELDS")
    require(all(type(x) is str and 1 <= len(x) <= 128 for x in receipt["runtime"].values()), "RUNTIME_STRING")


def validate_reports(result, manifest, ctx):
    point_report(result["point_diagnostics"], ctx)
    operation_receipt(result["producer_operation_receipt"], manifest, ctx)
    if manifest["task_kind"] == "FieldEvaluate":
        require(result["per_shard_counts"] == [] and result["global_counts"] is None
                and result["merge_report"] is None and result["update_report"] is None, "EVALUATE_HAS_UPDATE_RESULT")
        return
    require(type(result["per_shard_counts"]) is list
            and len(result["per_shard_counts"]) == len(ctx["shards"]), "SHARD_RESULT_COUNT")
    for packet in result["per_shard_counts"]:
        count_report(packet["report"], packet, ctx["k"])
    report = result["merge_report"]
    fields(report, {"operation", "shards", "parent_sha256", "sample_rows", "raw_weight_total",
                    "local_normalization", "source_authenticated"}, "MERGE_REPORT_FIELDS")
    packet = result["global_counts"]
    require(report["operation"] == "raw-count-addition"
            and integer(report["shards"], 1, 16) == len(ctx["shards"])
            and report["parent_sha256"] == ctx["parent_internal_sha256"]
            and integer(report["sample_rows"], 1, 256) == len(ctx["rows"])
            and real(report["raw_weight_total"]) == real(packet["total_weight"])
            and report["local_normalization"] is False and report["source_authenticated"] is False,
            "MERGE_REPORT_BINDING")
    update_report(result["update_report"], manifest, ctx)
