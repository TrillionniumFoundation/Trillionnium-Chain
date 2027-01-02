"""Exact completing-the-square reduction on the whole saved time interval."""
from fractions import Fraction
from common_dyadic_heat_v1.heat_reference_log_bounds import qadd, qsub, qmul, qdiv
from heat_gate_origin_v1.origin_rational_exp import qcmp
from direct_probability_inference_v1.inference_kernel import shifted_gate
from .alltime_types import KernelGeometry, ShiftedQuery


def alltime_gate(context, query, budget):
    b = budget
    ell, sigma, horizon, nu = context.physics
    sigma2, ell2 = qmul(sigma, sigma, b), qmul(ell, ell, b)
    w0 = qadd(ell2, qmul(sigma2, horizon, b), b)
    w = qadd(ell2, qmul(sigma2, qsub(horizon, query.moment, b), b), b)
    two_a_w0 = qmul(Fraction(2), qmul(context.scale, w0, b), b)
    denominator = qadd(w, qmul(two_a_w0, qmul(sigma2, query.moment, b), b), b)
    b.require(qcmp(w, Fraction(0), b) > 0 and qcmp(denominator, Fraction(0), b) > 0,
              "alltime_positive_width", "geometry", "saved positive heat width")
    effective_scale = qdiv(qmul(context.scale, denominator, b), w, b)
    coordinate_scale = qdiv(w0, denominator, b)
    inputs = tuple(qmul(coordinate_scale, x, b) for x in query.inputs)
    geometry_view = KernelGeometry(context.states, effective_scale)
    query_view = ShiftedQuery(inputs, query.exp_bits, query.gate_bits)
    gate = shifted_gate(geometry_view, query_view, b)
    centers = tuple(tuple(qmul(two_a_w0, x, b) for x in row) for row in context.states)
    return {"w0": w0, "w": w, "D": denominator,
            "lambda": qdiv(sigma2, nu, b), "sigma": sigma, "nu": nu,
            "effective_scale": effective_scale, "coordinate_scale": coordinate_scale,
            "effective_inputs": inputs, "canonical_centers": centers,
            "source_context_mutated": False, "gate": gate}
