"""Saved residual and signed log-risk acceptance against the original-label optimum."""
from fractions import Fraction

from common_dyadic_heat_v1.heat_reference_log_bounds import (log_ratio_bounds,
                                                           qadd, qsub, qmul, qdiv)
from heat_gate_origin_v1.origin_rational_exp import qcmp, qmax
from .sparse_reader_source import reserve_fraction


def _integer_absolute(value, b):
    b.start("reader_residual_absolute", abs(value).bit_length())
    return b.finish("reader_residual_absolute", abs(value))


def _column_spans(z, qb, b):
    spans = []
    for j in range(len(z[0])):
        low = high = z[0][j]
        for row in z[1:]:
            if b.compare(row[j], low) < 0:
                low = row[j]
            if b.compare(row[j], high) > 0:
                high = row[j]
        spans.append(b.ratio(b.sub(high, low), qb))
    return tuple(spans)


def _saved_products(rebuilt, saved, b):
    a, z = saved["A"], saved["Z"]
    denominator = b.mul(saved["Qg"], saved["QB"])
    residual_denominator = b.mul(saved["Qt"], denominator)
    products, residuals, radius = [], [], 0
    for i, row in enumerate(a):
        product_row, residual_row = [], []
        for j in range(len(z[0])):
            value = 0
            for k, gate in enumerate(row):
                value = b.add(value, b.mul(gate, z[k][j]))
                b.require(0 <= value <= denominator, "reader_product_bound",
                          "AZ", "nonnegative partial sum <= Qg*QB")
            residual = b.sub(b.mul(saved["Qt"], value),
                             b.mul(denominator, rebuilt["Cq"][i][j]))
            absolute = _integer_absolute(residual, b)
            if b.compare(absolute, radius) > 0:
                radius = absolute
            product_row.append(value)
            residual_row.append(residual)
        products.append(tuple(product_row)); residuals.append(tuple(residual_row))
    max_error = b.ratio(radius, residual_denominator)
    reserve_fraction(max_error, b)
    for row in residuals:
        for integer in row:
            b.reserve_evidence((abs(integer).bit_length() * 30103) // 100000 + 96)
    return tuple(products), {"numerators": tuple(residuals),
                            "denominator": residual_denominator,
                            "max_abs": max_error,
                            "inactive_residual_exactly_zero": True,
                            "not_a_neumann_generation_history_check": True}


def verify_saved_risk(parsed, rebuilt, saved, source, b):
    task = parsed["task"]
    products, residual = _saved_products(rebuilt, saved, b)
    denominator = b.mul(saved["Qg"], saved["QB"])
    spans = _column_spans(saved["Z"], saved["QB"], b)
    for span in spans:
        reserve_fraction(span, b)
    weighted_lower = weighted_upper = Fraction(0)
    rows = []
    for i, counts in enumerate(rebuilt["counts"]):
        for j, count in enumerate(counts):
            if count == 0:
                continue
            point = b.ratio(products[i][j], denominator)
            source_radius = qdiv(qmul(source["l1_error_upper"][i], spans[j], b),
                                 Fraction(2), b)
            probability_lower = qmax(task["delta"], qsub(point, source_radius, b), b)
            b.require(qcmp(probability_lower, task["delta"], b) >= 0 and
                      qcmp(probability_lower, Fraction(1), b) <= 0,
                      "reader_probability_lower", "risk", "actual floor lower bound")
            ratio = qdiv(rebuilt["p_star"][i][j], probability_lower, b)
            interval = log_ratio_bounds(ratio.numerator, ratio.denominator,
                                        task["plan"]["log_terms"], b)
            weight = Fraction(count)
            weighted_lower = qadd(weighted_lower, qmul(weight, interval["lower"], b), b)
            weighted_upper = qadd(weighted_upper, qmul(weight, interval["upper"], b), b)
            for value in (point, source_radius, probability_lower, ratio,
                          interval["lower"], interval["upper"]):
                reserve_fraction(value, b)
            rows.append({"group": i, "full_label_id": rebuilt["labels"][j],
                         "original_integer_count": count,
                         "floor_optimum_probability": rebuilt["p_star"][i][j],
                         "saved_gate_prediction": point,
                         "ideal_source_probability_radius": source_radius,
                         "ideal_probability_lower": probability_lower,
                         "log_ratio_argument": ratio,
                         "log_ratio_lower": interval["lower"],
                         "log_ratio_upper": interval["upper"]})
    w = Fraction(rebuilt["W"])
    lower, upper = qdiv(weighted_lower, w, b), qdiv(weighted_upper, w, b)
    b.require(qcmp(lower, upper, b) <= 0 and qcmp(upper, Fraction(0), b) >= 0,
              "reader_risk_consistency", "risk", "signed upper bound on nonnegative excess")
    accepted = qcmp(upper, task["epsilon"], b) <= 0
    reserve_fraction(lower, b); reserve_fraction(upper, b)
    reserve_fraction(weighted_lower, b); reserve_fraction(weighted_upper, b)
    return {"accepted": accepted, "risk_upper": upper,
            "lower_bound_on_computed_comparison": lower,
            "comparison_lower_is_not_a_population_or_model_risk_lower_bound": True,
            "epsilon": task["epsilon"], "global_integer_weight": rebuilt["W"],
            "weighted_log_lower": weighted_lower, "weighted_log_upper": weighted_upper,
            "log_terms": 32, "signed_terms_retained": True,
            "target": "original_empirical_labels_vs_full_V_delta_floor_optimum",
            "normalization": "original_integer_counts_then_one_global_W",
            "observed_terms": tuple(rows), "actual_saved_column_spans": spans,
            "residual": residual, "floating_log_used": False,
            "smoothed_target_quadratic_KL_bound_used": False}
