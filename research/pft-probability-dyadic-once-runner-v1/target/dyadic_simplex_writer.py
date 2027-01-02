"""Deterministic exact-rational dyadic simplex writer; no numerical import work."""
from dataclasses import dataclass
from fractions import Fraction
from functools import cmp_to_key
import json
import math

from dyadic_simplex_common import (
    Budget, DyadicError, PROFILE, RECORD_SCHEMA, bounded_json, prepare,
    rational_record,
)


@dataclass(frozen=True)
class Allocation:
    values: tuple
    units: tuple
    binary64_values: tuple
    binary64_hex: tuple
    inner_gap: object
    record: dict


def _parts(values, denominator, budget):
    floors, remainders = [], []
    for value in values:
        whole, remainder = divmod(
            budget.scaled_numerator(value, denominator), value.denominator)
        floors.append(whole)
        remainders.append(budget.fraction(remainder, value.denominator))
    return tuple(floors), tuple(remainders)


def _rank(remainders, budget):
    def compare(i, j):
        order = budget.compare(remainders[i], remainders[j])
        return -order if order else (i > j) - (i < j)
    return tuple(sorted(range(len(remainders)), key=cmp_to_key(compare)))


def _errors(saved, candidate, prepared, budget):
    differences = []
    for x, q in zip(saved, candidate):
        difference = budget.sub(x, q)
        differences.append(budget.fraction(abs(difference.numerator),
                                            difference.denominator))
    maximum = Fraction(0)
    for value in differences:
        if budget.compare(value, maximum) > 0:
            maximum = value
    total = budget.total(differences)
    if prepared.slack == 0:
        if maximum != 0 or total != 0:
            budget.fail("zero_slack_error", "zero-slack output must be exact",
                        "arithmetic_invalid")
        infinity_bound = one_bound = None
    else:
        infinity_bound = budget.add(prepared.e, Fraction(1, prepared.denominator))
        one_bound = budget.add(budget.mul(Fraction(2), prepared.e),
                               Fraction(len(saved), prepared.denominator))
        if budget.compare(maximum, infinity_bound) >= 0 or budget.compare(
                total, one_bound) >= 0:
            budget.fail("allocation_error_bound", "strict transfer bound failed",
                        "arithmetic_invalid")
    return {"linf": rational_record(maximum), "l1": rational_record(total),
            "e": rational_record(prepared.e),
            "strict_linf_bound": None if infinity_bound is None else
            rational_record(infinity_bound),
            "strict_l1_bound": None if one_bound is None else rational_record(one_bound)}


def _gap(saved, lower, coefficients, budget):
    if coefficients is None:
        return None
    if any(value <= 0 for value in saved):
        budget.fail("saved_nonpositive", "inner-gap derivative requires positive saved row",
                    "domain_invalid")
    gradient = tuple(budget.div(budget.sub(Fraction(0), a), x)
                     for a, x in zip(coefficients, saved))
    minimum = gradient[0]
    for value in gradient[1:]:
        if budget.compare(value, minimum) < 0:
            minimum = value
    terms = tuple(budget.mul(budget.sub(x, ell), budget.sub(g, minimum))
                  for x, ell, g in zip(saved, lower, gradient))
    gap = budget.total(terms)
    if gap < 0:
        budget.fail("negative_gap", "negative exact inner gap", "arithmetic_invalid")
    return gap


def _binary64(values, budget):
    floats, hexes = [], []
    for value in values:
        budget.tick("binary64_conversion")
        actual = float(value)
        if not math.isfinite(actual) or Fraction.from_float(actual) != value:
            budget.fail("binary64_roundtrip", "saved grid value changed in binary64",
                        "profile_unsupported")
        floats.append(actual)
        hexes.append(actual.hex())
    for sequence in (floats, list(reversed(floats))):
        total = 0.0
        for value in sequence:
            budget.tick("binary64_nonnegative_add")
            total += value
        if total != 1.0:
            budget.fail("binary64_row_mass", "binary64 row sum differs from one",
                        "profile_unsupported")
    return tuple(floats), tuple(hexes)


def quantize_row(anchor, candidate, lower, p, *, coefficients=None,
                 delta=None, retention=None):
    """Return Allocation or raise DyadicError/BudgetError with refusal receipt.

    Optional probability contract uses retention=c, requires lower=max(delta,c*b).
    Coefficients are the caller's exact a; their statistical provenance is external.
    """
    budget = Budget()
    data = prepare(anchor, candidate, lower, p, budget, coefficients=coefficients,
                   delta=delta, retention=retention)
    floors, remainders = _parts(data.z, data.denominator, budget)
    remaining = data.denominator - sum(floors)
    if not 0 <= remaining < len(floors):
        budget.fail("remaining_units", "largest-remainder count outside 0..V-1",
                    "arithmetic_invalid")
    selected = _rank(remainders, budget)[:remaining] if remaining else ()
    if any(remainders[i] <= 0 for i in selected):
        budget.fail("selected_zero_remainder", "selected remainder is not positive",
                    "arithmetic_invalid")
    chosen = set(selected)
    units = tuple(value + int(index in chosen) for index, value in enumerate(floors))
    if sum(units) != data.denominator or any(
            value < low for value, low in zip(units, data.lower_units)):
        budget.fail("saved_grid_feasibility", "saved units violate simplex/lower",
                    "arithmetic_invalid")
    saved = tuple(budget.fraction(value, data.denominator) for value in units)
    gap = _gap(saved, data.lower, data.coefficients, budget)
    errors = _errors(saved, data.candidate, data, budget)
    floats, hexes = _binary64(saved, budget)
    record = {
        "schema": RECORD_SCHEMA, "profile": PROFILE,
        "request_sha256": data.request_sha256, "p": data.p, "dimension": len(saved),
        "units": list(units), "values": [rational_record(value) for value in saved],
        "binary64_hex": list(hexes),
        "inner_gap": None if gap is None else rational_record(gap),
        "allocation": {"case": data.case, "lower_units": list(data.lower_units),
                       "base_floor_units": list(floors), "remainder_units": remaining,
                       "selected_indices": sorted(selected)},
        "errors": errors,
        "feasibility": {"exact_simplex": True, "dyadic_grid": True, "lower": True,
                        "delta_floor": None if data.delta is None else True,
                        "retention": None if data.retention is None else True},
        "writer_receipt": budget.receipt(),
    }
    bounded_json(record, budget)
    record["writer_receipt"] = budget.receipt()
    return Allocation(saved, units, floats, hexes, gap, record)


def to_record(allocation):
    """Return a bounded detached JSON-safe record; it is not independent verification.

    writer_receipt describes quantize_row helpers only, not this serialization call
    or CPU cost. Refusal during serialization retains its own budget receipt.
    """
    budget = Budget()
    if type(allocation) is not Allocation:
        budget.fail("allocation_type", "expected Allocation from this writer")
    return json.loads(bounded_json(allocation.record, budget).decode("utf-8"))
