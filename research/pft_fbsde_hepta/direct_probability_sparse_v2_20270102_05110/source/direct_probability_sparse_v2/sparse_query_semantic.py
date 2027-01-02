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
    qb = context.readout_denominator
    denominator = b.mul(qg, qb)
    numerators, lower, upper, spans = [], [], [], []
    floor_upper = qsub(Fraction(1), qmul(Fraction(context.vocabulary - 1),
                                         context.delta, b), b)
    for column in range(len(context.active_label_ids)):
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
        b.require(qcmp(lo, hi, b) <= 0, "sparse_query_semantic_enclosure",
                  str(column), "intersection of proved enclosing intervals")
        b.require(qcmp(saved, context.delta, b) >= 0 and qcmp(saved, floor_upper, b) <= 0,
                  "sparse_query_saved_floor", str(column), "actual saved probability")
        lower.append(lo); upper.append(hi); spans.append(span)
    inactive_total = b.mul(context.inactive_count, b.mul(context.inactive_readout_numerator, qg))
    b.require(b.add(b.total(numerators), inactive_total) == denominator, "sparse_query_saved_simplex",
              "semantic", "exact output row sum")
    b.require(b.compare(b.mul(context.vocabulary, context.inactive_readout_numerator), qb) < 0,
              "sparse_query_inactive_max", "beta", "max active strictly exceeds every inactive")
    argmax = _argmax(tuple(numerators), tuple(lower), tuple(upper), b)
    ids = context.active_label_ids
    full_argmax = {"status": argmax["status"],
                   "unique_token_id": (None if argmax["unique_index"] is None else
                                       ids[argmax["unique_index"]]),
                   "proved_tie_token_ids": tuple(ids[v] for v in argmax["proved_tie_indices"]),
                   "possible_token_ids": tuple(ids[v] for v in argmax["possible_indices"]),
                   "actual_saved_argmax_token_ids": tuple(ids[v] for v in argmax["saved_argmax_indices"]),
                   "inactive_classes_excluded_by_full_mass": True}
    return {"probability_denominator": denominator, "probability_numerators": tuple(numerators),
            "ideal_probability_lower": tuple(lower), "ideal_probability_upper": tuple(upper),
            "readout_column_spans": tuple(spans), "simplex_verified": True,
            "floor_verified": True, "floor": context.delta,
            "argmax": full_argmax, "active_label_ids": ids,
            "inactive_count": context.inactive_count, "inactive_probability": context.beta}
