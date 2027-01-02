"""Independent output certificate reader; never imports/calls the writer.

Shared: bounded Fraction infrastructure, input validation, exact z construction.
Independent: saved units, rounding winner certificate, gap formula, error and
binary64 checks. Coefficient/statistics provenance is not established here.
"""
from fractions import Fraction
import math

from dyadic_simplex_common import (
    Budget, DyadicError, PROFILE, RECORD_SCHEMA, MAX_OPERATIONS,
    bounded_json, prepare, rational_from_record, rational_record,
)


def _require(condition, budget, code, detail):
    if not condition:
        budget.fail(code, detail, "output_invalid")


def _keys(value, expected, budget, name):
    _require(type(value) is dict and set(value) == set(expected), budget,
             "record_fields", name + " fields differ")


def _same(actual, expected, budget, name):
    _require(bounded_json(actual, budget) == bounded_json(expected, budget),
             budget, "record_value", name + " does not match exact recomputation")


def _integer_vector(value, dimension, budget, name):
    _require(type(value) is list and len(value) == dimension, budget,
             "record_vector", name + " length/type")
    _require(all(type(x) is int for x in value), budget,
             "record_integer", name + " requires exact integer entries")
    return tuple(value)


def _check_writer_receipt(receipt, budget):
    expected = Budget().receipt()
    _keys(receipt, expected, budget, "writer_receipt")
    _same(receipt["limits"], expected["limits"], budget, "writer_receipt limits")
    _require(receipt["schema"] == expected["schema"] and receipt["cpu_units"] is False,
             budget, "receipt_scope", "helper counts are not CPU units")
    operations, categories = receipt["operations"], receipt["categories"]
    _require(type(operations) is int and 0 <= operations <= MAX_OPERATIONS,
             budget, "receipt_operations", "invalid reported operation count")
    _require(type(categories) is dict and all(type(key) is str and
             type(value) is int and 0 < value <= MAX_OPERATIONS
             for key, value in categories.items()), budget,
             "receipt_categories", "invalid reported helper categories")
    _require(sum(categories.values()) == operations, budget,
             "receipt_sum", "reported categories must sum to reported count")


def _rounding_certificate(data, record, saved_units, budget):
    allocation = record["allocation"]
    _keys(allocation, ("case", "lower_units", "base_floor_units", "remainder_units",
                       "selected_indices"), budget, "allocation")
    dimension, D = len(data.anchor), data.denominator
    floors, remainder = [], []
    for value in data.z:
        numerator = budget.scaled_numerator(value, D)
        integer, residual = divmod(numerator, value.denominator)
        floors.append(integer)
        remainder.append(budget.fraction(residual, value.denominator))
    R = D - sum(floors)
    _require(0 <= R < dimension, budget, "reference_remainder", "invalid reference R")
    increments = tuple(unit - base for unit, base in zip(saved_units, floors))
    _require(all(increment in (0, 1) for increment in increments) and
             sum(increments) == R, budget, "rounding_increment",
             "each saved coordinate must add zero or one to floor(D*z)")
    selected = tuple(i for i, increment in enumerate(increments) if increment)
    unselected = tuple(i for i, increment in enumerate(increments) if not increment)
    for i in selected:
        _require(remainder[i] > 0, budget, "zero_remainder_winner",
                 "selected coordinate has zero remainder")
        for j in unselected:
            order = budget.compare(remainder[i], remainder[j])
            _require(order > 0 or (order == 0 and i < j), budget,
                     "rounding_order", "selected set violates remainder/index order")
    expected = {"case": data.case, "lower_units": list(data.lower_units),
                "base_floor_units": floors, "remainder_units": R,
                "selected_indices": list(selected)}
    _same(allocation, expected, budget, "allocation certificate")


def _independent_gap(data, saved, budget):
    if data.coefficients is None:
        return None
    _require(all(value > 0 for value in saved), budget, "saved_nonpositive",
             "gap requires every saved coordinate to be positive")
    gradient = []
    for coefficient, value in zip(data.coefficients, saved):
        gradient.append(budget.div(budget.fraction(-coefficient.numerator,
                                                  coefficient.denominator), value))
    least = gradient[0]
    for value in gradient[1:]:
        if budget.compare(value, least) < 0:
            least = value
    at_saved = budget.total(tuple(budget.mul(g, x) for g, x in zip(gradient, saved)))
    at_lower = budget.total(tuple(budget.mul(g, x)
                                  for g, x in zip(gradient, data.lower)))
    mass = budget.sub(Fraction(1), budget.total(data.lower))
    minimum_linear = budget.add(at_lower, budget.mul(mass, least))
    gap = budget.sub(at_saved, minimum_linear)
    _require(gap >= 0, budget, "negative_reference_gap", "negative exact gap")
    return gap


def _independent_errors(data, saved, budget):
    largest, total = Fraction(0), Fraction(0)
    for value, candidate in zip(saved, data.candidate):
        difference = budget.sub(value, candidate)
        magnitude = budget.fraction(abs(difference.numerator), difference.denominator)
        if budget.compare(magnitude, largest) > 0:
            largest = magnitude
        total = budget.add(total, magnitude)
    infinity = one = None
    if data.slack == 0:
        _require(largest == 0 and total == 0, budget, "zero_slack_identity",
                 "saved value changed a zero-slack row")
    else:
        infinity = budget.add(data.e, Fraction(1, data.denominator))
        one = budget.add(budget.mul(Fraction(2), data.e),
                         Fraction(len(saved), data.denominator))
        _require(budget.compare(largest, infinity) < 0 and
                 budget.compare(total, one) < 0, budget, "transfer_bound",
                 "strict rational transfer error bound violated")
    return {"linf": rational_record(largest), "l1": rational_record(total),
            "e": rational_record(data.e),
            "strict_linf_bound": None if infinity is None else rational_record(infinity),
            "strict_l1_bound": None if one is None else rational_record(one)}


def _independent_binary64(saved, hexes, budget):
    _require(type(hexes) is list and len(hexes) == len(saved), budget,
             "binary64_vector", "binary64 hex vector length")
    values = []
    for rational, token in zip(saved, hexes):
        _require(type(token) is str and len(token) <= 64, budget,
                 "binary64_hex", "bounded hexadecimal float required")
        try:
            actual = float.fromhex(token)
        except (ValueError, OverflowError):
            budget.fail("binary64_hex", "invalid hexadecimal float", "output_invalid")
        budget.tick("binary64_readback")
        _require(math.isfinite(actual) and 0.0 <= actual <= 1.0 and
                 actual.hex() == token and Fraction.from_float(actual) == rational,
                 budget, "binary64_roundtrip", "hex does not preserve exact saved value")
        values.append(actual)
    for order in (values, list(reversed(values))):
        running = 0.0
        for value in order:
            budget.tick("binary64_nonnegative_add")
            running += value
        _require(running == 1.0, budget, "binary64_row_mass", "saved row lost unit mass")


def _verify(anchor, candidate, lower, p, record, budget, coefficients, delta, retention):
    data = prepare(anchor, candidate, lower, p, budget, coefficients=coefficients,
                   delta=delta, retention=retention)
    bounded_json(record, budget)
    _keys(record, ("schema", "profile", "request_sha256", "p", "dimension", "units",
                   "values", "binary64_hex", "inner_gap", "allocation", "errors",
                   "feasibility", "writer_receipt"), budget, "allocation record")
    dimension, D = len(data.anchor), data.denominator
    _require(record["schema"] == RECORD_SCHEMA and record["profile"] == PROFILE,
             budget, "profile_binding", "unsupported schema/profile")
    _require(record["request_sha256"] == data.request_sha256, budget,
             "request_binding", "record is bound to different input bytes/semantics")
    _require(type(record["p"]) is int and record["p"] == p and
             type(record["dimension"]) is int and record["dimension"] == dimension,
             budget, "shape_binding", "precision/dimension mismatch")
    units = _integer_vector(record["units"], dimension, budget, "units")
    _require(all(0 <= unit <= D for unit in units) and sum(units) == D,
             budget, "saved_simplex", "integer grid row must sum exactly to D")
    _require(all(unit >= low for unit, low in zip(units, data.lower_units)),
             budget, "saved_lower", "saved coordinate violates rounded lower")
    saved = tuple(budget.fraction(unit, D) for unit in units)
    _require(type(record["values"]) is list and len(record["values"]) == dimension,
             budget, "saved_values", "exact value vector length")
    decoded = tuple(rational_from_record(value, budget) for value in record["values"])
    _require(decoded == saved, budget, "saved_values", "values disagree with units/D")
    _rounding_certificate(data, record, units, budget)
    gap = _independent_gap(data, saved, budget)
    if gap is None:
        _require(record["inner_gap"] is None, budget, "gap_scope",
                 "gap was not requested with explicit coefficients")
    else:
        _require(rational_from_record(record["inner_gap"], budget) == gap, budget,
                 "inner_gap", "saved-value gap differs from independent exact formula")
    _same(record["errors"], _independent_errors(data, saved, budget), budget, "errors")
    _independent_binary64(saved, record["binary64_hex"], budget)
    if data.delta is not None:
        for value, parent in zip(saved, data.anchor):
            _require(budget.compare(value, data.delta) >= 0 and budget.compare(
                     value, budget.mul(data.retention, parent)) >= 0, budget,
                     "probability_saved_feasibility", "saved floor/retention violated")
    feasibility = {"exact_simplex": True, "dyadic_grid": True, "lower": True,
                   "delta_floor": None if data.delta is None else True,
                   "retention": None if data.retention is None else True}
    _same(record["feasibility"], feasibility, budget, "feasibility")
    _check_writer_receipt(record["writer_receipt"], budget)
    return {"status": "verified", "profile": PROFILE,
            "request_sha256": data.request_sha256, "p": p, "units": list(units),
            "saved_values": [rational_record(value) for value in saved],
            "inner_gap": None if gap is None else rational_record(gap),
            "feasibility": feasibility,
            "probability_contract": {
                "delta": None if data.delta is None else rational_record(data.delta),
                "retention": None if data.retention is None else
                rational_record(data.retention),
                "parent_anchor": [rational_record(value) for value in data.anchor],
                "lower_is_maximum": None if data.delta is None else True},
            "shared_components": ["Fraction", "bounded arithmetic/input validation",
                                  "exact z construction", "input identity"],
            "writer_receipt_truth_verified": False,
            "coefficient_statistics_origin_verified": False,
            "candidate_optimality_asserted": False,
            "model_quality_evaluated": False, "native_pon_eligible": False,
            "economic_credit": 0}


def verify_row(anchor, candidate, lower, p, record, *, coefficients=None,
               delta=None, retention=None):
    """Never call the writer; return verified/refused/budget_exhausted.

    Unexpected implementation exceptions propagate. A verified report certifies
    this rational allocation, not a Gaussian reference or a convergence run.
    """
    budget = Budget()
    try:
        report = _verify(anchor, candidate, lower, p, record, budget,
                         coefficients, delta, retention)
    except DyadicError as error:
        return error.to_record()
    report["receipt"] = budget.receipt()
    return report
