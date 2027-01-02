"""Exact saved residual and linear transfer to the original-label empirical risk."""
from fractions import Fraction

from common_dyadic_heat_v1.heat_independent_budget import require_budget
from common_dyadic_heat_v1.heat_reference_log_bounds import qadd, qmul, qdiv
from heat_gate_origin_v1.origin_rational_exp import qcmp
from .reader_targets import exact_input, MAX_ROWS, MAX_VOCABULARY
from .reader_origin import validate_integer_rows, MAX_GATE_BITS

MAX_READOUT_BITS = 53


def residual_and_original_risk(gate_numerators, gate_bits, readout_numerators,
                              readout_bits, target_numerators, target_denominator,
                              delta, tau, epsilon, independent_origin_error, budget):
    """Arithmetic subroutine; the bytes reader must obtain origin error itself."""
    b = require_budget(budget)
    b.require(type(target_numerators) is tuple and
              1 <= len(target_numerators) <= MAX_ROWS and
              type(target_numerators[0]) is tuple and
              2 <= len(target_numerators[0]) <= MAX_VOCABULARY,
              "reader_residual_shape", "Cq", "bounded nonempty target")
    count, vocabulary = len(target_numerators), len(target_numerators[0])
    b.integer(target_denominator, "Qt")
    b.require(target_denominator > 0, "reader_target_denominator", "Qt", "positive")
    b.require(type(gate_bits) is int and 0 <= gate_bits <= MAX_GATE_BITS,
              "reader_gate_bits", "gate_bits", "fixed profile")
    b.require(type(readout_bits) is int and 0 <= readout_bits <= MAX_READOUT_BITS,
              "reader_readout_bits", "readout_bits", "dyadic with at most 53 bits")
    for name, value in (("delta", delta), ("tau", tau), ("epsilon", epsilon)):
        exact_input(value, b, name)
    b.require(delta.numerator > 0 and
              qcmp(qmul(Fraction(vocabulary), delta, b), Fraction(1), b) < 0,
              "reader_floor", "delta", "0 < V delta < 1")
    b.require(tau.numerator > 0 and qcmp(tau, Fraction(1, 2), b) <= 0,
              "reader_smoothing", "tau", "0 < tau <= 1/2")
    b.require(epsilon.numerator > 0, "reader_epsilon", "epsilon", "positive")
    b.require(type(independent_origin_error) is Fraction,
              "reader_origin_error_type", "e_phi", "independently calculated Fraction")
    b.integer(independent_origin_error.numerator)
    b.integer(independent_origin_error.denominator)
    b.require(independent_origin_error.numerator >= 0 and
              qcmp(independent_origin_error, Fraction(2), b) <= 0,
              "reader_origin_error_range", "e_phi", "stochastic row L1 bound")
    qg, qb = b.power_two(gate_bits), b.power_two(readout_bits)
    validate_integer_rows(gate_numerators, count, count, qg, b, "A")
    validate_integer_rows(readout_numerators, count, vocabulary, qb, b, "Z")
    validate_integer_rows(target_numerators, count, vocabulary, target_denominator, b, "Cq")
    floor_right = b.mul(qb, delta.numerator)
    for row in readout_numerators:
        for value in row:
            b.require(b.compare(b.mul(value, delta.denominator), floor_right) >= 0,
                      "reader_saved_floor", "Z", "actual saved probability floor")
    product_cap = b.mul(qg, qb)
    denominator = b.mul(product_cap, target_denominator)
    max_abs, residual_integers, products = 0, [], []
    for i in range(count):
        residual_row, product_row = [], []
        for v in range(vocabulary):
            accumulator = 0
            for j in range(count):
                term = b.mul(gate_numerators[i][j], readout_numerators[j][v])
                b.require(b.compare(term, b.sub(product_cap, accumulator)) <= 0,
                          "reader_product_partial_sum", "AZ", "verified nonnegative row cap")
                accumulator = b.add(accumulator, term)
            left = b.mul(target_denominator, accumulator)
            right = b.mul(product_cap, target_numerators[i][v])
            value = b.sub(left, right)
            b.start("residual_absolute", value.bit_length())
            magnitude = b.finish("residual_absolute", abs(value))
            if b.compare(magnitude, max_abs) > 0:
                max_abs = magnitude
            residual_row.append(value)
            product_row.append(accumulator)
        residual_integers.append(tuple(residual_row))
        products.append(tuple(product_row))
    residual = b.ratio(max_abs, denominator)
    prediction_bound = qadd(residual, independent_origin_error, b)
    smoothing_bound = qmul(Fraction(2), tau, b)
    transfer_bound = qdiv(prediction_bound, delta, b)
    risk_upper = qadd(smoothing_bound, transfer_bound, b)
    accepted = qcmp(risk_upper, epsilon, b) <= 0
    return {"status": "accepted" if accepted else "inconclusive",
            "accepted": accepted, "AZ": tuple(products),
            "residual_numerators": tuple(residual_integers),
            "residual_denominator": denominator, "residual_max_abs": max_abs,
            "residual_bound": residual, "e_phi": independent_origin_error,
            "prediction_error_upper": prediction_bound,
            "smoothing_excess_upper": smoothing_bound,
            "original_label_transfer_upper": transfer_bound,
            "original_label_nll_excess_upper": risk_upper, "epsilon": epsilon,
            "mean_objective": "original_weighted_hard_labels_after_exact_collision_merge",
            "q_tau_quadratic_kl_used": False, "matrix_inverse_used": False,
            "producer_algorithm_execution_verified": False,
            "origin_argument_is_conditional_here": True}
