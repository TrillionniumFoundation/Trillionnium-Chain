"""Bounded exact arithmetic for saved-count update checks and reference counts. No log gate."""
from fractions import Fraction
import math

from pft_probability_types_v1 import PROFILE, real, require, rational_record


class Arithmetic:
    def __init__(self, maximum):
        self.maximum = maximum
        self.operations = 0
        self.peak_bits = 0

    def check(self, *values):
        self.operations += 1
        require(self.operations <= self.maximum, "REFERENCE_CHECKPOINT_BUDGET", budget=True)
        for value in values:
            require(type(value) in (int, Fraction), "EXACT_ARITHMETIC_TYPE")
            bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
            self.peak_bits = max(self.peak_bits, bits)
            require(bits <= PROFILE["max_integer_bits"], "REFERENCE_INTEGER_BUDGET", budget=True)

    def f(self, value):
        answer = Fraction(real(value))
        self.check(answer)
        return answer

    def add(self, a, b):
        self.check(a, b)
        answer = a + b
        self.check(answer)
        return answer

    def sub(self, a, b):
        return self.add(a, -b)

    def mul(self, a, b):
        self.check(a, b)
        answer = a * b
        self.check(answer)
        return answer

    def div(self, a, b):
        self.check(a, b)
        require(b != 0, "EXACT_ZERO_DIVISOR")
        answer = Fraction(a) / Fraction(b)
        self.check(answer)
        return answer

    def total(self, values):
        answer = Fraction()
        for value in values:
            answer = self.add(answer, value)
        return answer

    def outward_unit(self, value):
        self.check(value)
        require(value >= 0, "NEGATIVE_REFERENCE_CONTRIBUTION")
        scale = 1 << PROFILE["reference_dyadic_bits"]
        numerator = value.numerator * scale
        self.check(numerator)
        lo, remainder = divmod(numerator, value.denominator)
        hi = lo + bool(remainder)
        self.check(lo, hi)
        return lo, hi

    def interval_add(self, a, b):
        answer = (a[0] + b[0], a[1] + b[1])
        self.check(*answer)
        return answer

    def interval_fractions(self, pair):
        scale = 1 << PROFILE["reference_dyadic_bits"]
        answer = Fraction(pair[0], scale), Fraction(pair[1], scale)
        self.check(*answer)
        return answer

    def rne(self, value):
        """Exact positive rational -> IEEE binary64 round-to-nearest/ties-even."""
        self.check(value)
        require(value >= 0, "RNE_NEGATIVE")
        if value == 0:
            return 0.0
        n, d = value.numerator, value.denominator
        e = n.bit_length() - d.bit_length()
        if e >= 0:
            if n < d << e:
                e -= 1
        elif n << (-e) < d:
            e -= 1
        scale = max(e - 52, -1074)
        nn, dd = (n, d << scale) if scale >= 0 else (n << -scale, d)
        self.check(nn, dd)
        quotient, remainder = divmod(nn, dd)
        if 2*remainder > dd or (2*remainder == dd and quotient % 2):
            quotient += 1
        rounded = (Fraction(quotient << scale) if scale >= 0
                   else Fraction(quotient, 1 << -scale))
        self.check(rounded)
        try:
            answer = float(rounded)
        except OverflowError as error:
            raise ValueError("RNE_OVERFLOW") from error
        require(math.isfinite(answer) and Fraction(answer) == rounded, "RNE_REPRESENTABILITY")
        return answer

    def float_enclosure(self, lo, hi):
        require(0 <= lo <= hi, "ROUNDING_INTERVAL_ORDER")
        lower, upper = self.rne(lo), self.rne(hi)
        if Fraction(lower) > lo:
            lower = math.nextafter(lower, -math.inf)
        if Fraction(upper) < hi:
            upper = math.nextafter(upper, math.inf)
        require(math.isfinite(lower) and math.isfinite(upper), "ROUNDING_INTERVAL_OVERFLOW")
        require(Fraction(lower) <= lo <= hi <= Fraction(upper), "ROUNDING_INTERVAL_FAILURE")
        return [lower.hex(), upper.hex()]

    def metadata(self):
        return {"arithmetic_budget_checkpoints": self.operations, "maximum_checkpoints": self.maximum,
                "unit": "bounded helper checkpoints; not all arithmetic operations or FLOPs",
                "peak_integer_bits": self.peak_bits, "maximum_integer_bits": PROFILE["max_integer_bits"],
                "temporary_pre_reduction_bits_bound": 2*PROFILE["max_integer_bits"] + 1075,
                "dyadic_bits": PROFILE["reference_dyadic_bits"]}


def reduction_envelope(values, arithmetic):
    exact = arithmetic.total(arithmetic.f(x) for x in values)
    additions = max(0, len(values) - 1)
    # Any binary64 nonnegative addition tree with V-1 additions; no NumPy tree identity claim.
    unit = Fraction(1, 1 << 53)
    eta = Fraction(1, 1 << 1074)
    relative = arithmetic.mul(Fraction(additions), unit)
    numerator = arithmetic.add(arithmetic.mul(relative, exact), arithmetic.mul(Fraction(additions), eta))
    error = arithmetic.div(numerator, 1-relative)
    return exact, max(Fraction(), arithmetic.sub(exact, error)), arithmetic.add(exact, error)


def check_saved_count_update(b0, b1, counts, retention, row_totals, arithmetic):
    """Ctilde drives actual operations. Reference-count intervals are not used here."""
    require(len(row_totals) == len(b0), "ROW_TOTAL_SHAPE")
    c = arithmetic.f(retention)
    complement = arithmetic.f(arithmetic.rne(1-c))
    maximum_width = Fraction()
    envelopes, zero_rows, checked = [], 0, 0
    for old, new, values, declared_total in zip(b0, b1, counts, row_totals):
        exact, lo, hi = reduction_envelope(values, arithmetic)
        n = arithmetic.f(declared_total)
        require(lo <= n <= hi, "ROW_TOTAL_REDUCTION_ENVELOPE")
        if exact == 0:
            require(n == 0 and old == new, "ZERO_COUNT_ROW_NOT_PRESERVED")
            envelopes.append(["0x0.0p+0", "0x0.0p+0"])
            zero_rows += 1
            checked += len(old)
            continue
        require(n > 0 and lo > 0, "POSITIVE_ROW_REDUCTION_UNCERTAIN")
        envelopes.append(arithmetic.float_enclosure(lo, hi))
        for parent, saved, count in zip(old, new, values):
            a, observed = arithmetic.f(parent), arithmetic.f(saved)
            raw = arithmetic.f(count)
            retained = arithmetic.f(arithmetic.rne(arithmetic.mul(c, a)))
            require(retained > 0, "RETAINED_PRODUCT_UNDERFLOW")
            empirical = arithmetic.f(arithmetic.rne(arithmetic.div(raw, n)))
            increment = arithmetic.f(arithmetic.rne(arithmetic.mul(complement, empirical)))
            require(raw == 0 or (empirical > 0 and increment > 0), "POSITIVE_UPDATE_UNDERFLOW")
            expected = arithmetic.f(arithmetic.rne(arithmetic.add(retained, increment)))
            require(observed == expected, "SAVED_COUNT_UPDATE_OPERATION_ORDER")
            bounds = []
            for denominator in (hi, lo):
                ratio = arithmetic.f(arithmetic.rne(arithmetic.div(raw, denominator)))
                term = arithmetic.f(arithmetic.rne(arithmetic.mul(complement, ratio)))
                bounds.append(arithmetic.f(arithmetic.rne(arithmetic.add(retained, term))))
            require(bounds[0] <= observed <= bounds[1], "COEFFICIENT_ROUNDING_ENVELOPE")
            width = arithmetic.sub(bounds[1], bounds[0])
            maximum_width = max(maximum_width, width)
            checked += 1
    require(maximum_width <= Fraction(str(PROFILE["coefficient_envelope_max_width"])),
            "COEFFICIENT_ENVELOPE_TOO_WIDE")
    return {"status": "verified", "counts_object": "saved-producer-global-Ctilde",
            "row_total_rule": "nonnegative-binary64-addition-envelope-V-minus-one-additions",
            "operation_order": ["RN(c*B0)", "RN(1-c)", "RN(Ctilde/declared_row_total)",
                                "RN(complement*empirical)", "RN(retained+increment)"],
            "coefficients_checked": checked, "globally_zero_count_rows": zero_rows,
            "row_total_outward_binary64_intervals": envelopes,
            "maximum_coefficient_interval_width": rational_record(maximum_width),
            "physical_reduction_execution_authenticated": False}


def coefficient_retention(b0, b1, arithmetic):
    ratios, sums0, sums1 = [], [], []
    for row0, row1 in zip(b0, b1):
        old, new = [arithmetic.f(x) for x in row0], [arithmetic.f(x) for x in row1]
        ratios.extend(arithmetic.div(b, a) for a, b in zip(old, new))
        sums0.append(arithmetic.total(old))
        sums1.append(arithmetic.total(new))
    rho, minimum, maximum = min(ratios), min(sums0), max(sums1)
    gamma = min(Fraction(1), arithmetic.div(arithmetic.mul(rho, minimum), maximum))
    require(gamma > 0, "RETENTION_FLOOR_NOT_POSITIVE")
    return gamma, {"minimum_raw_coefficient_ratio": rational_record(rho),
        "minimum_parent_exact_row_sum": rational_record(minimum),
        "maximum_candidate_exact_row_sum": rational_record(maximum),
        "normalized_readout_floor": rational_record(gamma),
        "rational_nll_degradation_upper_bound": rational_record(arithmetic.div(1-gamma, gamma)),
        "scope": "common nonnegative gates, positive denominators, normalized diagnostic readout",
        "same_bsde_after_normalization_claim": False, "deployed_all_input_libm_certificate": False}
