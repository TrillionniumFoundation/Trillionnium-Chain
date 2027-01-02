"""Saved probabilities and rigorous column-span propagation of gate L1 error."""
from fractions import Fraction

from common_dyadic_heat_v1.heat_reference_log_bounds import qadd, qsub, qmul, qdiv
from heat_gate_origin_v1.origin_rational_exp import qcmp, qmin, qmax


def _argmax(numerators, lower, upper, b):
    largest = numerators[0]
    for value in numerators[1:]:
        if b.compare(value, largest) > 0:
            largest = value
    saved = tuple(i for i, value in enumerate(numerators) if b.compare(value, largest) == 0)
    maximum_lower = lower[0]
    for value in lower[1:]:
        maximum_lower = qmax(maximum_lower, value, b)
    possible = tuple(i for i, value in enumerate(upper)
                     if qcmp(value, maximum_lower, b) >= 0)
    for i in possible:
        if all(qcmp(lower[i], upper[j], b) > 0 for j in range(len(upper)) if j != i):
            return {"status": "unique", "unique_index": i, "proved_tie_indices": (),
                    "possible_indices": possible, "saved_argmax_indices": saved}
    if len(possible) > 1 and all(
            qcmp(lower[i], upper[i], b) == 0 and qcmp(lower[i], maximum_lower, b) == 0
            for i in possible):
        return {"status": "proved_tie", "unique_index": None, "proved_tie_indices": possible,
                "possible_indices": possible, "saved_argmax_indices": saved}
    return {"status": "inconclusive", "unique_index": None, "proved_tie_indices": (),
            "possible_indices": possible, "saved_argmax_indices": saved}


def semantic_probabilities(context, gate, budget):
    b = budget
    qg = gate["gate_denominator"]
    qb = b.power_two(context.readout_bits)
    denominator = b.mul(qg, qb)
    numerators, lower, upper, spans = [], [], [], []
    floor_upper = qsub(Fraction(1), qmul(Fraction(context.vocabulary - 1),
                                         context.delta, b), b)
    for column in range(context.vocabulary):
        numerator = b.total(b.mul(weight, row[column]) for weight, row
                            in zip(gate["gate_numerators"], context.readout_numerators))
        numerators.append(numerator)
        saved = b.ratio(numerator, denominator)
        col_min = col_max = context.readout_numerators[0][column]
        for row in context.readout_numerators[1:]:
            if b.compare(row[column], col_min) < 0:
                col_min = row[column]
            if b.compare(row[column], col_max) > 0:
                col_max = row[column]
        minimum, maximum = b.ratio(col_min, qb), b.ratio(col_max, qb)
        span = qsub(maximum, minimum, b)
        radius = qdiv(qmul(gate["gate_row_l1_error_upper"], span, b), Fraction(2), b)
        lo = qmax(qmax(qsub(saved, radius, b), minimum, b), context.delta, b)
        hi = qmin(qmin(qadd(saved, radius, b), maximum, b), floor_upper, b)
        b.require(qcmp(lo, hi, b) <= 0, "inference_semantic_enclosure",
                  str(column), "intersection of proved enclosing intervals")
        b.require(qcmp(saved, context.delta, b) >= 0 and qcmp(saved, floor_upper, b) <= 0,
                  "inference_saved_floor", str(column), "actual saved probability")
        lower.append(lo); upper.append(hi); spans.append(span)
    b.require(b.total(numerators) == denominator, "inference_saved_simplex",
              "semantic", "exact output row sum")
    return {"probability_denominator": denominator, "probability_numerators": tuple(numerators),
            "ideal_probability_lower": tuple(lower), "ideal_probability_upper": tuple(upper),
            "readout_column_spans": tuple(spans), "simplex_verified": True,
            "floor_verified": True, "floor": context.delta,
            "argmax": _argmax(tuple(numerators), tuple(lower), tuple(upper), b)}
