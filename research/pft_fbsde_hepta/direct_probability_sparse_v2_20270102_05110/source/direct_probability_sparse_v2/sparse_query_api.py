"""Bounded t=0 sparse semantic queries with actual output bytes."""
import hashlib
from common_dyadic_heat_v1.heat_independent_budget import OracleBudget, require_budget
from .sparse_types import QUERY_PROFILE, CODEC_BITS, CODEC_WORK
from .sparse_codec import integer_wire, rational_wire, encode_canonical
from .sparse_query_types import RESULT_SCHEMA
from .sparse_query_contract import decode_query_bytes
from .sparse_query_kernel import shifted_gate
from .sparse_query_semantic import semantic_probabilities
from .sparse_load import clock_pair, clock_report


def _wire_result(context, query, gate, semantic, budget):
    b = budget
    rat = lambda value: rational_wire(value, b)
    integer = lambda value: integer_wire(value, b)
    if gate is None:
        probabilities = ({"token_id": query.token_id, "actual": rat(context.beta),
                           "ideal_lower": rat(context.beta), "ideal_upper": rat(context.beta)},)
        kernel = None
        argmax = None
        derived = "exact_constant_inactive_column"
    else:
        if query.request_kind == "token_probability":
            columns = tuple(i for i, value in enumerate(context.active_label_ids)
                            if b.compare(value, query.token_id) == 0)
        else:
            columns = tuple(range(len(context.active_label_ids)))
        probabilities = tuple({
            "token_id": context.active_label_ids[i],
            "actual": rat(b.ratio(semantic["probability_numerators"][i],
                                 semantic["probability_denominator"])),
            "ideal_lower": rat(semantic["ideal_probability_lower"][i]),
            "ideal_upper": rat(semantic["ideal_probability_upper"][i])} for i in columns)
        kernel = {
            "minimum_distance": rat(gate["minimum_distance"]),
            "shifted_arguments": tuple(rat(v) for v in gate["shifted_arguments"]),
            "exp_intervals": tuple({"lower": rat(v["lower"]), "upper": rat(v["upper"]),
                                    "branch": v["branch"], "taylor_terms": v["taylor_terms"]}
                                   for v in gate["exp_intervals"]),
            "exp_branches": gate["exp_branches"],
            "gate_denominator": integer(gate["gate_denominator"]),
            "gate_numerators": tuple(integer(v) for v in gate["gate_numerators"]),
            "lr_selected_indices": gate["lr_selected_indices"],
            "ideal_gate_enclosures": tuple({"lower": rat(lo), "upper": rat(hi)}
                                           for lo, hi in zip(gate["ideal_gate_lower"],
                                                             gate["ideal_gate_upper"])),
            "gate_row_l1_error_upper": rat(gate["gate_row_l1_error_upper"]),
            "actual_active_columns_computed": len(context.active_label_ids),
        }
        argmax = semantic["argmax"] if query.request_kind == "argmax" else None
        derived = "shifted_gaussian_gate_and_actual_saved_active_columns"
    return {
        "schema": RESULT_SCHEMA, "numeric_profile": QUERY_PROFILE,
        "query_id": query.query_id, "query_sha256": query.sha256,
        "task_sha256": context.task_sha256, "dataset_sha256": context.dataset_sha256,
        "candidate_sha256": context.candidate_sha256, "encoder_sha256": context.encoder_sha256,
        "vocabulary_manifest_sha256": context.vocabulary_manifest_sha256,
        "time": {"n": "0", "d": "1"}, "request_kind": query.request_kind,
        "exp_bits": query.exp_bits, "gate_bits": query.gate_bits,
        "kernel": kernel, "probabilities": probabilities, "argmax": argmax,
        "implicit_vocabulary": {
            "vocabulary_size": context.vocabulary, "active_label_ids": context.active_label_ids,
            "inactive_count": context.inactive_count, "inactive_probability": rat(context.beta),
            "complete_simplex_verified_at_load": True,
            "active_plus_inactive_mass_rechecked_this_query": gate is not None,
            "floor": rat(context.delta), "full_dense_vector_exported": False,
            "inactive_classes_cannot_be_global_argmax": True},
        "scope": {"derivation": derived, "semantic_probabilities_only": True,
                  "physical_time_zero_only": True, "actual_saved_readout_used": True,
                  "ideal_probability_outward_bounds": True, "floating_exp_used": False,
                  "time_integration_used": False, "gradient_used": False,
                  "full_fbsde_trajectory_computed": False,
                  "tokenizer_behavior_authenticated": False, "encoder_semantics_authenticated": False,
                  "native_execution": False, "service_consumption_observed": False,
                  "payment_observed": False, "economic_credit_authorized": False}}


def query_sparse_field_bytes(context, query_bytes, *, budget=None):
    start = clock_pair()
    codec = OracleBudget(CODEC_BITS, CODEC_WORK)
    numeric = before = None
    stage, semantic_completed = "query_decode", False
    try:
        query = decode_query_bytes(context, query_bytes, codec)
        numeric = (OracleBudget(query.temporary_bits, query.work_units)
                   if budget is None else require_budget(budget))
        before = numeric.record()
        numeric.require(numeric.temporary_bits <= query.temporary_bits and
                        numeric.work_limit <= query.work_units,
                        "sparse_query_numeric_cap", "budget", "retained bounded budget")
        numeric.start("active_label_lookup", 16)
        inactive_request = (query.request_kind == "token_probability" and
                            query.token_id not in context.active_label_ids)
        numeric.finish("active_label_lookup", inactive_request)
        if inactive_request:
            stage = "exact_inactive_column"
            gate = semantic = None
        else:
            stage = "shifted_gate"
            gate = shifted_gate(context, query, numeric)
            stage = "semantic_probability"
            semantic = semantic_probabilities(context, gate, numeric)
        semantic_completed = True
        stage = "result_serialization"
        wire = _wire_result(context, query, gate, semantic, numeric)
        raw = encode_canonical(wire, query.document_bytes, numeric)
        numeric.start("sha256_result_bytes", 256)
        digest = numeric.finish("sha256_result_bytes", hashlib.sha256(raw).hexdigest())
        after = numeric.record()
        execution = {"codec_accounting": codec.record(), "numeric_before": before,
                     "numeric_after": after,
                     "new_numeric_admitted_operations": after["admitted"] - before["admitted"],
                     "result_sha256": digest, "result_bytes": len(raw),
                     "kernel_evaluated": not inactive_request,
                     "exact_inactive_branch": inactive_request,
                     "load_cost_included": False, "load_repeated": False,
                     "context_reused_explicitly": True, "disk_readback_performed": False,
                     "native_execution": False, "economic_credit_authorized": False}
        execution["timing"] = clock_report(start)
        return {"result_bytes": raw, "execution": execution}
    except BaseException as error:
        try:
            error.sparse_query_progress = {
                "stage": stage, "semantic_completed_before_raise": semantic_completed,
                "codec_accounting": codec.record(), "numeric_before": before,
                "numeric_after": None if numeric is None else numeric.record(),
                "timing": clock_report(start), "original_exception_preserved": True}
        except Exception:
            pass
        raise
