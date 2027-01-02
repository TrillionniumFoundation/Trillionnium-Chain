"""Bounded producer arithmetic; no KKT or matrix solver is shared."""
from fractions import Fraction

from common_dyadic_heat_v1.heat_independent_budget import require_budget
from common_dyadic_heat_v1.heat_reference_log_bounds import qadd, qsub, qmul, qdiv
from heat_gate_origin_v1.origin_rational_exp import qcmp, total
from .sparse_types import MAX_ARTIFACT_BITS, MAX_ACTIVE


def checked_fraction(value, b, field):
    b.require(type(value) is Fraction, "sparse_fraction_type", field, "exact Fraction")
    b.integer(value.numerator, field + ".n")
    b.integer(value.denominator, field + ".d")
    return value


def absolute(value, b):
    b.integer(value)
    b.start("signed_absolute", abs(value).bit_length())
    return b.finish("signed_absolute", abs(value))


def artifact_integer(value, b, field, nonnegative=False):
    b.integer(value, field)
    b.require(abs(value).bit_length() <= MAX_ARTIFACT_BITS and
              (not nonnegative or value >= 0),
              "sparse_artifact_bits", field, "fixed output width/sign")
    return value


def artifact_fraction(value, b, field):
    checked_fraction(value, b, field)
    artifact_integer(value.numerator, b, field + ".n")
    artifact_integer(value.denominator, b, field + ".d", True)
    return value


def dyadic(value, b, field):
    checked_fraction(value, b, field)
    denominator = value.denominator
    b.start("dyadic_denominator_check", denominator.bit_length())
    is_power = denominator > 0 and (denominator & (denominator - 1)) == 0
    b.finish("dyadic_denominator_check", is_power)
    b.require(value.numerator > 0 and is_power,
              "sparse_positive_dyadic", field, "positive rational on a power-two grid")


def rational_order(values, b, descending=False):
    """Bottom-up merge sort; equal values retain ascending original indices."""
    b = require_budget(b)
    b.require(type(values) is tuple and 1 <= len(values) <= MAX_ACTIVE,
              "sparse_sort_shape", "values", "bounded tuple")
    for i, value in enumerate(values):
        checked_fraction(value, b, "sort." + str(i))
    order, width = list(range(len(values))), 1
    while width < len(order):
        merged = []
        for start in range(0, len(order), 2 * width):
            left, right = order[start:start + width], order[start + width:start + 2 * width]
            i = j = 0
            while i < len(left) and j < len(right):
                comparison = qcmp(values[left[i]], values[right[j]], b)
                if descending:
                    comparison = -comparison
                take_left = comparison < 0 or (
                    comparison == 0 and b.compare(left[i], right[j]) < 0)
                if take_left:
                    merged.append(left[i]); i += 1
                else:
                    merged.append(right[j]); j += 1
            merged.extend(left[i:]); merged.extend(right[j:])
        order, width = merged, 2 * width
    return tuple(order)


def largest_remainder(probabilities, denominator, b):
    """Exact LR with charged divisions, deterministic ties and saved-error check."""
    b = require_budget(b)
    b.require(type(probabilities) is tuple and 1 <= len(probabilities) <= MAX_ACTIVE,
              "sparse_lr_shape", "row", "bounded complete probability row")
    b.integer(denominator)
    b.require(denominator > 0, "sparse_lr_denominator", "grid", "positive")
    floors, remainders = [], []
    for i, value in enumerate(probabilities):
        checked_fraction(value, b, "lr." + str(i))
        b.require(0 <= value.numerator <= value.denominator,
                  "sparse_lr_probability", "row", "probability in [0,1]")
        quotient, remainder = b.divmod(b.mul(denominator, value.numerator), value.denominator)
        floors.append(quotient)
        remainders.append(b.ratio(remainder, value.denominator))
    b.require(qcmp(total(probabilities, b), Fraction(1), b) == 0,
              "sparse_lr_mass", "row", "exact input simplex")
    missing = b.sub(denominator, b.total(floors))
    b.require(0 <= missing < len(probabilities), "sparse_lr_remainder", "row", "finite LR mass")
    order = rational_order(tuple(remainders), b, descending=True)
    saved = list(floors)
    for index in order[:missing]:
        saved[index] = b.add(saved[index], 1)
    b.require(b.total(saved) == denominator, "sparse_lr_saved_mass", "row", "exact saved simplex")
    for value, numerator in zip(probabilities, saved):
        difference = absolute(b.sub(b.mul(numerator, value.denominator),
                                    b.mul(denominator, value.numerator)), b)
        b.require(b.compare(difference, value.denominator) <= 0,
                  "sparse_lr_error", "row", "coordinate error at most one grid step")
    return tuple(saved), {"selected_indices": order[:missing], "row_sum_verified": True}


def gcd(left, right, b):
    b.integer(left); b.integer(right)
    b.require(left > 0 and right > 0, "sparse_gcd_input", "integers", "positive")
    for unused in range(2 * MAX_ARTIFACT_BITS + 2):
        if right == 0:
            return left
        _, remainder = b.divmod(left, right)
        left, right = right, remainder
    b.fail("sparse_gcd_budget", "LCM", "fixed Euclidean step cap")


def common_sparse_target(target, beta, inactive_count, b):
    """LCM of active columns and the one actual constant inactive value."""
    denominator = 1
    values = [value for row in target for value in row]
    if inactive_count:
        values.append(beta)
    for value in values:
        artifact_fraction(value, b, "target")
        divisor = gcd(denominator, value.denominator, b)
        quotient, remainder = b.divmod(denominator, divisor)
        b.require(remainder == 0, "sparse_lcm_exact", "Qt", "integer quotient")
        denominator = artifact_integer(b.mul(quotient, value.denominator), b, "Qt", True)
    inactive = None
    if inactive_count:
        factor, remainder = b.divmod(denominator, beta.denominator)
        b.require(remainder == 0, "sparse_inactive_target_division", "Qt beta", "exact")
        inactive = artifact_integer(b.mul(beta.numerator, factor), b, "inactive Cq", True)
    numerators = []
    for row in target:
        converted = []
        for value in row:
            factor, remainder = b.divmod(denominator, value.denominator)
            b.require(remainder == 0, "sparse_target_division", "Cq", "canonical Qt")
            converted.append(artifact_integer(b.mul(value.numerator, factor), b, "Cq", True))
        extra = 0 if inactive is None else b.mul(inactive_count, inactive)
        b.require(b.add(b.total(converted), extra) == denominator,
                  "sparse_target_mass", "Cq", "full vocabulary mass")
        numerators.append(tuple(converted))
    return denominator, tuple(numerators), inactive


def sparse_largest_remainder(probabilities, denominator, active_mass, b):
    """LR on active columns; caller binds full-ID ascending column order."""
    b = require_budget(b)
    b.require(type(probabilities) is tuple and 1 <= len(probabilities) <= MAX_ACTIVE,
              "sparse_lr_shape", "row", "bounded active probability row")
    b.integer(denominator); b.integer(active_mass)
    b.require(0 < active_mass <= denominator, "sparse_lr_active_mass", "R0", "positive full-grid mass")
    floors, remainders = [], []
    for value in probabilities:
        checked_fraction(value, b, "sparse LR")
        b.require(0 <= value.numerator <= value.denominator,
                  "sparse_lr_probability", "row", "probability in [0,1]")
        floor, rem = b.divmod(b.mul(denominator, value.numerator), value.denominator)
        floors.append(floor); remainders.append(b.ratio(rem, value.denominator))
    b.require(qcmp(total(probabilities, b), b.ratio(active_mass, denominator), b) == 0,
              "sparse_lr_input_mass", "row", "exact active mass before rounding")
    missing = b.sub(active_mass, b.total(floors))
    b.require(0 <= missing < len(probabilities), "sparse_lr_missing", "row", "bounded LR allocation")
    order = rational_order(tuple(remainders), b, descending=True)
    saved = list(floors)
    for index in order[:missing]:
        saved[index] = b.add(saved[index], 1)
    b.require(b.total(saved) == active_mass, "sparse_lr_saved_mass", "row", "exact active mass")
    for value, numerator in zip(probabilities, saved):
        difference = absolute(b.sub(b.mul(numerator, value.denominator),
                                    b.mul(denominator, value.numerator)), b)
        b.require(b.compare(difference, value.denominator) <= 0,
                  "sparse_lr_error", "row", "coordinate error <= 1/QB")
    return tuple(saved), {"selected_indices": order[:missing], "active_mass_verified": True}
