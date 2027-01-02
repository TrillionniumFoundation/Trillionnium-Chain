"""Pointwise coupled forward drift and BSDE driver with interval propagation."""
from fractions import Fraction
from common_dyadic_heat_v1.heat_reference_log_bounds import qadd, qsub, qmul, qdiv
from heat_gate_origin_v1.origin_rational_exp import qmin, qmax, total


def _product(left, right, b):
    values = tuple(qmul(a, c, b) for a in left for c in right)
    lo = hi = values[0]
    for value in values[1:]:
        lo, hi = qmin(lo, value, b), qmax(hi, value, b)
    return lo, hi


def _sum(intervals, b):
    lo = hi = Fraction(0)
    for a, c in intervals:
        lo, hi = qadd(lo, a, b), qadd(hi, c, b)
    return lo, hi


def coupled_values(context, query, geometry, fields, budget):
    """b_H=-nu*y_control+H*y_semantic; f_H=-(z H y_semantic)/sigma."""
    b = budget
    h = query.coupling
    semantic = fields["semantic"]
    sy = fields["semantic_approx"]
    sy_boxes = tuple(zip(semantic["ideal_probability_lower"], semantic["ideal_probability_upper"]))
    hy = tuple(total((qmul(a, c, b) for a, c in zip(row, sy)), b) for row in h)
    hy_boxes = tuple(_sum((_product((a, a), box, b) for a, box in zip(row, sy_boxes)), b)
                     for row in h)
    minus_nu = qsub(Fraction(0), geometry["nu"], b)
    forward, forward_lo, forward_hi = [], [], []
    for k in range(context.dimension):
        value = qadd(qmul(minus_nu, fields["control_approx"][k], b), hy[k], b)
        control_box = (fields["ideal_control_lower"][k], fields["ideal_control_upper"][k])
        a, c = _sum((_product((minus_nu, minus_nu), control_box, b), hy_boxes[k]), b)
        forward.append(value); forward_lo.append(a); forward_hi.append(c)
    z = fields["control_z_approx"] + fields["semantic_z_approx"]
    zlo = fields["ideal_control_z_lower"] + fields["ideal_semantic_z_lower"]
    zhi = fields["ideal_control_z_upper"] + fields["ideal_semantic_z_upper"]
    driver, driver_lo, driver_hi = [], [], []
    for row, lows, highs in zip(z, zlo, zhi):
        product = total((qmul(a, c, b) for a, c in zip(row, hy)), b)
        value = qdiv(qsub(Fraction(0), product, b), geometry["sigma"], b)
        a, c = _sum((_product((lo, hi), box, b) for lo, hi, box in zip(lows, highs, hy_boxes)), b)
        lo = qdiv(qsub(Fraction(0), c, b), geometry["sigma"], b)
        hi = qdiv(qsub(Fraction(0), a, b), geometry["sigma"], b)
        driver.append(value); driver_lo.append(lo); driver_hi.append(hi)
    return {"coupling": h, "coupled_semantic_approx": hy,
            "ideal_coupled_semantic_lower": tuple(a for a, _ in hy_boxes),
            "ideal_coupled_semantic_upper": tuple(c for _, c in hy_boxes),
            "forward_drift_approx": tuple(forward),
            "ideal_forward_drift_lower": tuple(forward_lo), "ideal_forward_drift_upper": tuple(forward_hi),
            "backward_driver_approx": tuple(driver),
            "ideal_backward_driver_lower": tuple(driver_lo), "ideal_backward_driver_upper": tuple(driver_hi),
            "bsde_sign_convention": "dY=-f_H*dt+Z*dW",
            "state_and_Y_row_order": "Y_control_then_Y_semantic",
            "coupling_is_bound_to_query_bytes": True,
            "trajectory_integration_performed": False}
