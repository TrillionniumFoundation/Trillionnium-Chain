"""Single direct all-time query with retained late-failure accounting."""
import hashlib
from common_dyadic_heat_v1.heat_independent_budget import OracleBudget, require_budget
from direct_probability_field_v1.direct_contract import encode_canonical
from direct_probability_inference_v1.inference_types import CODEC_BITS, CODEC_WORK
from direct_probability_inference_v1.inference_load import clock_pair, clock_report
from .alltime_contract import decode_alltime_query
from .alltime_geometry import alltime_gate
from .alltime_fields import field_values
from .alltime_coupling import coupled_values
from .alltime_wire import alltime_wire


def query_alltime_field_bytes(context, query_bytes, *, budget=None):
    start = clock_pair()
    codec = OracleBudget(CODEC_BITS, CODEC_WORK)
    numeric, before, stage = None, None, "alltime_query_decode"
    fields_completed = coupling_completed = False
    try:
        query = decode_alltime_query(context, query_bytes, codec)
        stage = "alltime_numeric_budget"
        numeric = (OracleBudget(query.temporary_bits, query.work_units)
                   if budget is None else require_budget(budget))
        before = numeric.record()
        numeric.require(numeric.temporary_bits <= query.temporary_bits and
                        numeric.work_limit <= query.work_units,
                        "alltime_numeric_budget_cap", "budget", "retained request-bounded budget")
        stage = "alltime_geometry_and_gate"
        geometry = alltime_gate(context, query, numeric)
        stage = "alltime_Y_and_Z"
        fields = field_values(context, query, geometry, numeric)
        fields_completed = True
        stage = "alltime_coupled_drift_and_driver"
        coupling = coupled_values(context, query, geometry, fields, numeric)
        coupling_completed = True
        stage = "alltime_result_serialization"
        wire = alltime_wire(context, query, geometry, fields, coupling, numeric)
        raw = encode_canonical(wire, query.document_bytes, numeric)
        numeric.start("sha256_result_bytes", 256)
        digest = numeric.finish("sha256_result_bytes", hashlib.sha256(raw).hexdigest())
        after = numeric.record()
        execution = {"codec_accounting": codec.record(), "numeric_before": before,
                     "numeric_after": after, "new_numeric_admitted_operations": after["admitted"] - before["admitted"],
                     "result_sha256": digest, "result_bytes": len(raw),
                     "load_cost_included_in_query_totals": False, "load_repeated": False,
                     "context_reused_explicitly": True, "source_context_mutated": False,
                     "disk_readback_performed": False, "native_execution": False,
                     "economic_credit_authorized": False, "timing": clock_report(start)}
        return {"result_bytes": raw, "execution": execution}
    except BaseException as error:
        try:
            error.alltime_query_stage = stage
            error.alltime_fields_completed_before_raise = fields_completed
            error.alltime_coupling_completed_before_raise = coupling_completed
            error.alltime_codec_accounting_at_raise = codec.record()
            error.alltime_numeric_before = before
            error.alltime_numeric_accounting_at_raise = None if numeric is None else numeric.record()
            error.alltime_query_timing = clock_report(start)
        except Exception:
            pass
        raise
