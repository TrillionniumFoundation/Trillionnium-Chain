"""Strict Gaussian midpoints and actual row-stochastic dyadic gates."""
from fractions import Fraction

from common_dyadic_heat_v1.heat_independent_budget import require_budget
from common_dyadic_heat_v1.heat_reference_log_bounds import qmul, qdiv
from heat_gate_origin_v1.origin_rational_exp import stable_exp_bounds, qcmp, total, midpoint, qmax
from .direct_arithmetic import largest_remainder


def build_gate_matrix(request, matrix_plan, budget):
    b = require_budget(budget)
    distances = matrix_plan["distances"]
    count, qg = len(distances), matrix_plan["gate_denominator"]
    zeta = b.ratio(1, b.power_two(request.plan.exp_bits))
    rows, selections = [], []
    branches = {"zero_anchor": 0, "proved_tail": 0, "finite_taylor": 0}
    maximum_width, taylor_terms, exp_calls = Fraction(0), 0, 0
    try:
        for i, row in enumerate(distances):
            raw = []
            for j, distance in enumerate(row):
                argument = qmul(matrix_plan["scale"], distance, b)
                interval = stable_exp_bounds(argument, request.plan.exp_bits, b)
                exp_calls += 1
                branches[interval["branch"]] += 1
                taylor_terms += interval["taylor_terms"]
                b.require(qcmp(interval["width"], zeta, b) <= 0,
                          "producer_exp_width", "gate", "fixed interval width")
                if i == j:
                    b.require(interval["lower"] == Fraction(1) and interval["upper"] == Fraction(1),
                              "producer_exact_diagonal", "exp(0)", "exact positive anchor")
                maximum_width = qmax(maximum_width, interval["width"], b)
                raw.append(midpoint(interval, b))
            normalizer = total(raw, b)
            b.require(qcmp(normalizer, Fraction(1), b) >= 0,
                      "producer_gate_normalizer", "G", "diagonal anchor")
            probabilities = tuple(qdiv(value, normalizer, b) for value in raw)
            saved, details = largest_remainder(probabilities, qg, b)
            b.require(b.total(saved) == qg and all(value >= 0 for value in saved),
                      "producer_gate_row_mass", "A", "actual nonnegative stochastic row")
            b.require(b.compare(b.mul(6, b.sub(qg, saved[i])), qg) <= 0,
                      "producer_gate_near_identity", "A", "actual row ||I-A/Qg||1 <= 1/3")
            rows.append(saved)
            selections.append(details["selected_indices"])
    except Exception as error:
        error.gate_progress = {"completed_rows": len(rows), "completed_exp_calls": exp_calls,
                               "completed_taylor_terms": taylor_terms,
                               "branch_counts": dict(branches)}
        raise
    if count == 1:
        b.require(rows[0] == (qg,), "producer_constant_gate", "A", "exact single-state gate")
    return {"numerators": tuple(rows), "denominator": qg,
            "source_l1_sufficient_upper": matrix_plan["gate_l1_sufficient_upper"],
            "actual_maximum_exp_width": maximum_width, "exp_calls_completed": exp_calls,
            "exp_branch_counts": branches, "taylor_terms_completed": taylor_terms,
            "lr_selected_indices": tuple(selections), "diagonal_anchors_exact": True,
            "midpoints_used_before_normalization": True, "floating_exp_used": False,
            "independent_reader_performed": False}
