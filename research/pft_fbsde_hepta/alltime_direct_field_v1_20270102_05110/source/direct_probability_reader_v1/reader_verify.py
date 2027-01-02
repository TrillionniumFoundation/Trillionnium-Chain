"""Bytes-bound independent reader; no producer implementation or supplied error shortcut."""
from common_dyadic_heat_v1.heat_independent_budget import OracleBudget, require_budget
from heat_gate_origin_v1.origin_rational_exp import qcmp
from .reader_contract import decode_task_bytes, decode_dataset_bytes, decode_candidate_bytes
from .reader_targets import rebuild_empirical_targets
from .reader_plan import verify_solver_plan
from .reader_origin import validate_integer_rows, verify_gaussian_matrix, derive_heat_model
from .reader_residual import residual_and_original_risk


def _bind_reconstruction(saved, rebuilt, plan, b):
    states = rebuilt["positive_states"]
    b.require(len(saved["states"]) == len(states), "reader_group_count_binding", "states",
              "actual basis matches original positive-weight groups")
    for i, row in enumerate(states):
        for j, value in enumerate(row):
            b.require(qcmp(saved["states"][i][j], value, b) == 0,
                      "reader_group_state_binding", "states", "exact original rational state")
    b.require(saved["raw_to_group"] == rebuilt["raw_to_group"], "reader_mapping_binding",
              "raw_to_group", "zero rows and first-positive order")
    for actual, expected in zip(saved["group_weights"], rebuilt["group_weights"]):
        b.require(expected.denominator == 1 and b.compare(actual, expected.numerator) == 0,
                  "reader_group_weight_binding", "group_weights", "original integer masses")
    denominator = rebuilt["target_denominator"]
    b.require(denominator.bit_length() <= 8192, "reader_derived_width", "Qt", "artifact width")
    b.require(b.compare(saved["target_denominator"], denominator) == 0,
              "reader_target_denominator_binding", "Qt", "independent minimum LCM")
    for left, right in zip(saved["target_numerators"], rebuilt["target_numerators"]):
        for actual, expected in zip(left, right):
            b.require(b.compare(actual, expected) == 0, "reader_target_binding", "Cq",
                      "independent floor optimum and original-label target")
    b.require(qcmp(saved["scale"], plan["scale"], b) == 0,
              "reader_scale_binding", "scale", "k/separation or constant placeholder")
    if plan["separation_squared"] is None:
        b.require(saved["separation_squared"] is None,
                  "reader_separation_binding", "separation_squared", "one-state null")
    else:
        b.require(saved["separation_squared"] is not None and
                  qcmp(saved["separation_squared"], plan["separation_squared"], b) == 0,
                  "reader_separation_binding", "separation_squared", "original geometry")
    qg, count = plan["gate_denominator"], len(states)
    validate_integer_rows(saved["gate_numerators"], count, count, qg, b, "A")
    for i, row in enumerate(saved["gate_numerators"]):
        b.require(b.compare(b.mul(6, b.sub(qg, row[i])), qg) <= 0,
                  "reader_saved_near_identity", "A", "actual integer row bound")
    return {"data_target_and_model_parameters_bound": True,
            "canonical_target_denominator": denominator, "group_count": count,
            "producer_execution_history_verified": False}


def verify_field_bytes(task_bytes, dataset_bytes, candidate_bytes, *, budget=None):
    """Rebuild data, scalar plan, ideal origin and residual from actual byte strings."""
    codec = OracleBudget(65536, 20000000)
    numeric, numeric_before = None, None
    try:
        task = decode_task_bytes(task_bytes, codec)
        numeric = (OracleBudget(task["limits"]["temporary_bits"], task["limits"]["work_units"])
                   if budget is None else require_budget(budget))
        numeric_before = numeric.record()
        numeric.require(numeric.temporary_bits <= task["limits"]["temporary_bits"] and
                        numeric.work_limit <= task["limits"]["work_units"],
                        "reader_numeric_budget_cap", "budget", "retained task-bounded budget")
        dataset = decode_dataset_bytes(dataset_bytes, task, codec)
        rebuilt = rebuild_empirical_targets(
            dataset["states"], dataset["labels"], dataset["raw_weights"],
            task["vocabulary"], task["delta"], task["plan"]["tau"], numeric)
        plan = verify_solver_plan(task, rebuilt, numeric)
        saved = decode_candidate_bytes(candidate_bytes, task, dataset, codec)
        binding = _bind_reconstruction(saved, rebuilt, plan, numeric)
        origin = verify_gaussian_matrix(
            saved["states"], saved["scale"], saved["gate_numerators"],
            task["plan"]["gate_bits"], task["plan"]["exp_bits"], numeric)
        physics = saved["physics"]
        derived = derive_heat_model(
            saved["states"], saved["scale"], physics["ell"], physics["sigma"],
            physics["T"], physics["nu"], numeric)
        result = residual_and_original_risk(
            saved["gate_numerators"], task["plan"]["gate_bits"],
            saved["readout_numerators"], task["plan"]["readout_bits"],
            rebuilt["target_numerators"], rebuilt["target_denominator"],
            task["delta"], task["plan"]["tau"], task["epsilon"], origin["e_phi"], numeric)
        after = numeric.record()
        return {"status": result["status"], "accepted": result["accepted"],
                "scope": "provided_fixed_encoder_integer_weight_hard_label_empirical_mean_nll",
                "task_sha256": task["sha256"], "dataset_sha256": dataset["sha256"],
                "candidate_sha256": saved["sha256"], "encoder_sha256": task["encoder_sha256"],
                "operation_id": task["operation_id"], "raw_example_ids": dataset["ids"],
                "total_weight": rebuilt["total_weight"], "targets": rebuilt,
                "plan_check": plan, "binding_check": binding, "gaussian_origin": origin,
                "canonical_heat_model": derived, "risk": result,
                "codec_accounting": codec.record(), "numeric_before": numeric_before,
                "numeric_after": after,
                "new_numeric_admitted_operations": after["admitted"] - numeric_before["admitted"],
                "actual_supplied_bytes_bound": True, "stored_bytes_authenticated": False,
                "disk_readback_performed_by_this_function": False,
                "encoder_execution_authenticated": False, "external_data_authenticated": False,
                "producer_execution_history_verified": False,
                "native_execution": False, "economic_credit_authorized": False}
    except BaseException as error:
        try:
            error.reader_codec_accounting_at_raise = codec.record()
            error.reader_numeric_accounting_at_raise = None if numeric is None else numeric.record()
            error.reader_numeric_before = numeric_before
        except Exception:
            pass
        raise
