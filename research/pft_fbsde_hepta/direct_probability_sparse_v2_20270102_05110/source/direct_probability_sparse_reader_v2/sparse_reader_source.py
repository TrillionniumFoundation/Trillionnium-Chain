"""Original-state Gaussian enclosure; no producer gate or posterior kernel."""
from fractions import Fraction

from common_dyadic_heat_v1.heat_reference_log_bounds import qadd, qsub, qmul, qdiv
from heat_gate_origin_v1.origin_rational_exp import (qabs, qcmp, qmax, qmin,
                                                     stable_exp_bounds)


def reserve_fraction(q, b):
    bits = abs(q.numerator).bit_length() + q.denominator.bit_length()
    b.reserve_evidence((bits * 30103) // 100000 + 192)


def _sum(values, b):
    value = Fraction(0)
    for item in values:
        value = qadd(value, item, b)
    return value


def _square_distance(left, right, b):
    value = Fraction(0)
    for x, y in zip(left, right):
        difference = qsub(x, y, b)
        value = qadd(value, qmul(difference, difference, b), b)
    return value


def verify_gaussian_rows(parsed, rebuilt, saved, b):
    states, scale = rebuilt["states"], rebuilt["scale"]
    n, qg = len(states), rebuilt["Qg"]
    rows, errors, branches = [], [], {}
    for i, state in enumerate(states):
        if n == 1:
            lows = highs = (Fraction(1),)
        else:
            intervals = []
            for center in states:
                argument = qmul(scale, _square_distance(state, center, b), b)
                enclosure = stable_exp_bounds(argument, parsed["task"]["plan"]["exp_bits"], b)
                branch = enclosure["branch"]
                branches[branch] = branches.get(branch, 0) + 1
                intervals.append((enclosure["lower"], enclosure["upper"]))
            lower_sum = _sum((x[0] for x in intervals), b)
            upper_sum = _sum((x[1] for x in intervals), b)
            b.require(qcmp(lower_sum, Fraction(1), b) >= 0,
                      "reader_source_anchor", "Gaussian", "exact self-center exp(0)=1")
            lows = tuple(qdiv(x[0], upper_sum, b) for x in intervals)
            highs = tuple(qdiv(x[1], lower_sum, b) for x in intervals)
        error = Fraction(0)
        for j in range(n):
            b.require(qcmp(lows[j], highs[j], b) <= 0 and
                      qcmp(lows[j], Fraction(0), b) >= 0 and
                      qcmp(highs[j], Fraction(1), b) <= 0,
                      "reader_source_interval", "Gaussian", "ordered probability bounds")
            point = b.ratio(saved["A"][i][j], qg)
            deviation = qmax(qabs(qsub(point, lows[j], b), b),
                             qabs(qsub(point, highs[j], b), b), b)
            error = qadd(error, deviation, b)
            reserve_fraction(lows[j], b); reserve_fraction(highs[j], b)
        error = qmin(Fraction(2), error, b)
        reserve_fraction(error, b)
        errors.append(error)
        rows.append({"state_index": i, "probability_lower": lows,
                     "probability_upper": highs, "saved_gate_l1_upper": error})
    return {"rows": tuple(rows), "l1_error_upper": tuple(errors),
            "exp_branches": branches, "exp_calls": sum(branches.values()),
            "source": "original_exact_states_scale_and_strict_rational_exp",
            "training_time": Fraction(0), "gaussian_source_verified": True,
            "actual_saved_gate_generation_history_verified": False,
            "positive_rational_mass_profile_claimed": False,
            "log_mass_heat_t0_cancellation": True, "floating_exp_used": False}
