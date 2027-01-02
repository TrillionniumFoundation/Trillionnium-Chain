"""Exact shifted exponents, saved LR gate and a recipe-independent ideal enclosure."""
from fractions import Fraction

from common_dyadic_heat_v1.heat_independent_budget import require_budget
from common_dyadic_heat_v1.heat_reference_log_bounds import qadd, qsub, qmul, qdiv
from heat_gate_origin_v1.origin_rational_exp import (
    stable_exp_bounds, qcmp, qmin, qmax, qabs, midpoint, total,
)
from direct_probability_field_v1.direct_arithmetic import largest_remainder


def shifted_gate(context, query, budget):
    b = require_budget(budget)
    distances = []
    for state in context.states:
        squared = Fraction(0)
        for value, center in zip(query.inputs, state):
            difference = qsub(value, center, b)
            squared = qadd(squared, qmul(difference, difference, b), b)
        distances.append(qmul(context.scale, squared, b))
    minimum = distances[0]
    for distance in distances[1:]:
        minimum = qmin(minimum, distance, b)
    arguments = tuple(qsub(value, minimum, b) for value in distances)
    b.require(any(value.numerator == 0 for value in arguments),
              "inference_missing_shift_anchor", "kernel", "at least one exact minimum")
    intervals, branches = [], {"zero_anchor": 0, "proved_tail": 0, "finite_taylor": 0}
    for value in arguments:
        interval = stable_exp_bounds(value, query.exp_bits, b)
        branches[interval["branch"]] += 1
        intervals.append(interval)
    midpoints = tuple(midpoint(value, b) for value in intervals)
    normalizer = total(midpoints, b)
    b.require(qcmp(normalizer, Fraction(1), b) >= 0,
              "inference_midpoint_anchor", "normalizer", "shift keeps exact exp(0)=1")
    probabilities = tuple(qdiv(value, normalizer, b) for value in midpoints)
    denominator = b.power_two(query.gate_bits)
    numerators, lr = largest_remainder(probabilities, denominator, b)
    lower_mass = total((value["lower"] for value in intervals), b)
    upper_mass = total((value["upper"] for value in intervals), b)
    lower, upper, error = [], [], Fraction(0)
    for index, interval in enumerate(intervals):
        other_upper = qsub(upper_mass, interval["upper"], b)
        other_lower = qsub(lower_mass, interval["lower"], b)
        low_denominator = qadd(interval["lower"], other_upper, b)
        high_denominator = qadd(interval["upper"], other_lower, b)
        # The global zero anchor ensures both denominators are strictly positive.
        lo = qdiv(interval["lower"], low_denominator, b)
        hi = qdiv(interval["upper"], high_denominator, b)
        b.require(qcmp(lo, Fraction(0), b) >= 0 and qcmp(lo, hi, b) <= 0 and
                  qcmp(hi, Fraction(1), b) <= 0,
                  "inference_gate_enclosure", str(index), "ordered probability interval")
        saved = b.ratio(numerators[index], denominator)
        deviation = qmax(qabs(qsub(saved, lo, b), b), qabs(qsub(saved, hi, b), b), b)
        error = qadd(error, deviation, b)
        lower.append(lo); upper.append(hi)
    return {"minimum_distance": minimum, "shifted_arguments": arguments,
            "exp_intervals": tuple(intervals), "exp_branches": branches,
            "gate_denominator": denominator, "gate_numerators": numerators,
            "lr_selected_indices": lr["selected_indices"],
            "ideal_gate_lower": tuple(lower), "ideal_gate_upper": tuple(upper),
            "gate_row_l1_error_upper": qmin(Fraction(2), error, b),
            "floating_exp_used": False, "time_integration_used": False}
