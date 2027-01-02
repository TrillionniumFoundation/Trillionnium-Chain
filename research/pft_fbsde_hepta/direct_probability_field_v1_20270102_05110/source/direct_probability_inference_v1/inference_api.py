"""One strict t=0 query; output encoding failures retain completed work."""
import hashlib

from common_dyadic_heat_v1.heat_independent_budget import OracleBudget, require_budget
from direct_probability_field_v1.direct_contract import (
    integer_wire, rational_wire, encode_canonical,
)
from .inference_types import RESULT_SCHEMA, PROFILE, CODEC_BITS, CODEC_WORK
from .inference_contract import decode_query_bytes
from .inference_kernel import shifted_gate
from .inference_semantic import semantic_probabilities
from .inference_load import clock_pair, clock_report


def _wire_result(context, query, gate, semantic, b):
    def rat(value):
        return rational_wire(value, b)
    def integer(value):
        return integer_wire(value, b)
    return {
        "schema": RESULT_SCHEMA, "numeric_profile": PROFILE,
        "query_id": query.query_id, "query_sha256": query.sha256,
        "task_sha256": context.task_sha256, "dataset_sha256": context.dataset_sha256,
        "candidate_sha256": context.candidate_sha256, "encoder_sha256": context.encoder_sha256,
        "time": {"n": "0", "d": "1"},
        "exp_bits": query.exp_bits, "gate_bits": query.gate_bits,
        "kernel": {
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
        },
        "semantic": {
            "probability_denominator": integer(semantic["probability_denominator"]),
            "probability_numerators": tuple(integer(v) for v in semantic["probability_numerators"]),
            "ideal_probability_enclosures": tuple({"lower": rat(lo), "upper": rat(hi)}
                                                  for lo, hi in zip(
                                                      semantic["ideal_probability_lower"],
                                                      semantic["ideal_probability_upper"])),
            "readout_column_spans": tuple(rat(v) for v in semantic["readout_column_spans"]),
            "simplex_verified": True, "floor_verified": True, "floor": rat(context.delta),
        },
        "argmax": semantic["argmax"],
        "scope": {"semantic_probabilities_only": True, "physical_time_zero_only": True,
                  "actual_saved_readout_used": True, "ideal_probability_outward_bounds": True,
                  "floating_exp_used": False, "time_integration_used": False,
                  "gradient_used": False, "full_fbsde_trajectory_computed": False,
                  "encoder_execution_authenticated": False, "external_data_authenticated": False,
                  "native_execution": False, "economic_credit_authorized": False},
    }


def query_field_bytes(context, query_bytes, *, budget=None):
    start = clock_pair()
    codec = OracleBudget(CODEC_BITS, CODEC_WORK)
    numeric, before, stage, semantic_completed = None, None, "query_decode", False
    try:
        query = decode_query_bytes(context, query_bytes, codec)
        numeric = (OracleBudget(query.temporary_bits, query.work_units)
                   if budget is None else require_budget(budget))
        before = numeric.record()
        numeric.require(numeric.temporary_bits <= query.temporary_bits and
                        numeric.work_limit <= query.work_units,
                        "inference_numeric_budget_cap", "budget", "retained request-bounded budget")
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
                     "load_cost_included_in_query_totals": False,
                     "load_repeated": False, "context_reused_explicitly": True,
                     "disk_readback_performed": False, "native_execution": False,
                     "economic_credit_authorized": False}
        execution["timing"] = clock_report(start)
        return {"result_bytes": raw, "execution": execution}
    except BaseException as error:
        try:
            error.inference_query_stage = stage
            error.inference_semantic_completed_before_raise = semantic_completed
            error.inference_query_codec_accounting_at_raise = codec.record()
            error.inference_query_numeric_before = before
            error.inference_query_numeric_accounting_at_raise = (
                None if numeric is None else numeric.record())
            error.inference_query_timing = clock_report(start)
        except Exception:
            pass
        raise
