"""Rational Y and ideal Z enclosures from one exact saved probability row."""
from fractions import Fraction
from common_dyadic_heat_v1.heat_reference_log_bounds import qadd, qsub, qmul, qdiv
from heat_gate_origin_v1.origin_rational_exp import qcmp, qmin, qmax, total
from direct_probability_inference_v1.inference_semantic import semantic_probabilities


def _spans(rows, width, b):
    spans = []
    for k in range(width):
        lo = hi = rows[0][k]
        for row in rows[1:]:
            lo, hi = qmin(lo, row[k], b), qmax(hi, row[k], b)
        spans.append(qsub(hi, lo, b))
    return tuple(spans)


def _box(center, radius, b):
    b.require(qcmp(radius, Fraction(0), b) >= 0,
              "alltime_nonnegative_radius", "enclosure", "proved outward radius")
    return qsub(center, radius, b), qadd(center, radius, b)


def field_values(context, query, geometry, budget):
    b = budget
    gate, centers = geometry["gate"], geometry["canonical_centers"]
    qg, nums = gate["gate_denominator"], gate["gate_numerators"]
    b.require(type(qg) is int and qg > 0 and len(nums) == len(centers)
              and all(type(n) is int and n >= 0 for n in nums),
              "alltime_saved_gate_contract", "gate", "matching nonnegative exact numerators")
    b.require(b.total(nums) == qg, "alltime_saved_gate_simplex", "gate", "exact sum")
    weights = tuple(b.ratio(n, qg) for n in nums)
    error = gate["gate_row_l1_error_upper"]
    b.require(qcmp(error, Fraction(0), b) >= 0 and qcmp(error, Fraction(2), b) <= 0,
              "alltime_gate_error_range", "gate", "recorded independent L1 bound")
    semantic = semantic_probabilities(context, gate, b)
    qb = b.power_two(context.readout_bits)
    readout = tuple(tuple(b.ratio(n, qb) for n in row) for row in context.readout_numerators)
    mean_c = tuple(total((qmul(weight, row[k], b) for weight, row in zip(weights, centers)), b)
                   for k in range(context.dimension))
    mean_b = tuple(b.ratio(n, semantic["probability_denominator"])
                   for n in semantic["probability_numerators"])
    centered_c = tuple(tuple(qsub(row[k], mean_c[k], b) for k in range(context.dimension))
                       for row in centers)
    centered_b = tuple(tuple(qsub(row[v], mean_b[v], b) for v in range(context.vocabulary))
                       for row in readout)
    cspans = _spans(centers, context.dimension, b)
    bspans = semantic["readout_column_spans"]
    lam, w, sigma = geometry["lambda"], geometry["w"], geometry["sigma"]
    w2 = qmul(w, w, b)
    control, control_lo, control_hi = [], [], []
    for k in range(context.dimension):
        value = qdiv(qmul(lam, qsub(query.inputs[k], mean_c[k], b), b), w, b)
        radius = qdiv(qmul(qmul(lam, error, b), cspans[k], b), qmul(Fraction(2), w, b), b)
        lo, hi = _box(value, radius, b)
        control.append(value); control_lo.append(lo); control_hi.append(hi)
    zc, zc_lo, zc_hi, covc = [], [], [], []
    for k in range(context.dimension):
        row, lo_row, hi_row, covariance_row = [], [], [], []
        for l in range(context.dimension):
            covariance = total((qmul(weight, qmul(center[k], center[l], b), b)
                                for weight, center in zip(weights, centered_c)), b)
            diagonal = qdiv(Fraction(int(k == l)), w, b)
            value = qmul(qmul(sigma, lam, b), qsub(diagonal, qdiv(covariance, w2, b), b), b)
            radius = qdiv(qmul(qmul(qmul(qmul(sigma, lam, b), error, b), cspans[k], b),
                                cspans[l], b), qmul(Fraction(2), w2, b), b)
            lo, hi = _box(value, radius, b)
            covariance_row.append(covariance); row.append(value); lo_row.append(lo); hi_row.append(hi)
        covc.append(tuple(covariance_row)); zc.append(tuple(row))
        zc_lo.append(tuple(lo_row)); zc_hi.append(tuple(hi_row))
    zs, zs_lo, zs_hi, covbc = [], [], [], []
    for v in range(context.vocabulary):
        row, lo_row, hi_row, covariance_row = [], [], [], []
        for k in range(context.dimension):
            covariance = total((qmul(weight, qmul(brow[v], crow[k], b), b)
                                for weight, brow, crow in zip(weights, centered_b, centered_c)), b)
            value = qdiv(qmul(sigma, covariance, b), w, b)
            radius = qdiv(qmul(qmul(qmul(sigma, error, b), bspans[v], b), cspans[k], b),
                          qmul(Fraction(2), w, b), b)
            lo, hi = _box(value, radius, b)
            covariance_row.append(covariance); row.append(value); lo_row.append(lo); hi_row.append(hi)
        covbc.append(tuple(covariance_row)); zs.append(tuple(row))
        zs_lo.append(tuple(lo_row)); zs_hi.append(tuple(hi_row))
    return {"semantic": semantic, "mean_centers": mean_c, "center_coordinate_spans": cspans,
            "semantic_approx": mean_b, "control_approx": tuple(control),
            "ideal_control_lower": tuple(control_lo), "ideal_control_upper": tuple(control_hi),
            "control_z_approx": tuple(zc), "ideal_control_z_lower": tuple(zc_lo),
            "ideal_control_z_upper": tuple(zc_hi), "semantic_z_approx": tuple(zs),
            "ideal_semantic_z_lower": tuple(zs_lo), "ideal_semantic_z_upper": tuple(zs_hi),
            "saved_weight_center_covariance": tuple(covc),
            "saved_weight_semantic_center_covariance": tuple(covbc),
            "ideal_derivative_not_derivative_of_rounded_query": True}
