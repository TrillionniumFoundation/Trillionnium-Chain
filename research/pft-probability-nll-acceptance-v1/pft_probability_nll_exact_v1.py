"""Exact post-readback count errors and outward log bounds; never imports a producer."""
from fractions import Fraction
import math
import re

from pft_probability_nll_runtime_v1 import PROFILE, require


class Exact:
    def __init__(self):
        self.checkpoints = 0
        self.peak_bits = 0
        self.peak_checked_temporary_bits = 0

    def check(self, *values):
        self.checkpoints += 1
        require(self.checkpoints <= PROFILE["max_outer_checkpoints"],
                "NLL_CHECKPOINT_BUDGET", budget=True)
        for value in values:
            require(type(value) in (int, Fraction), "NLL_EXACT_TYPE")
            bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
            self.peak_bits = max(self.peak_bits, bits)
            require(bits <= PROFILE["max_integer_bits"], "NLL_INTEGER_BUDGET", budget=True)
        return values[0] if len(values) == 1 else values

    def temporary(self, value):
        self.checkpoints += 1
        require(self.checkpoints <= PROFILE["max_outer_checkpoints"],
                "NLL_CHECKPOINT_BUDGET", budget=True)
        require(type(value) is int, "NLL_TEMPORARY_TYPE")
        bits = abs(value).bit_length()
        self.peak_checked_temporary_bits = max(self.peak_checked_temporary_bits, bits)
        require(bits <= 2*PROFILE["max_integer_bits"]+130,
                "NLL_TEMPORARY_INTEGER_BUDGET", budget=True)
        return value

    def f(self, value):
        require(type(value) in (int, float) and math.isfinite(value), "NLL_FINITE_VALUE")
        return self.check(Fraction(value))

    def add(self, a, b):
        self.check(a, b)
        return self.check(a+b)

    def sub(self, a, b):
        return self.add(a, -b)

    def mul(self, a, b):
        self.check(a, b)
        return self.check(a*b)

    def div(self, a, b):
        self.check(a, b)
        require(b != 0, "NLL_ZERO_DIVISOR")
        return self.check(Fraction(a)/Fraction(b))

    def total(self, values):
        result = Fraction()
        for value in values:
            result = self.add(result, value)
        return result

    def token(self, value):
        require(type(value) is str and len(value) <= 2500,
                "NLL_INTEGER_TOKEN_BUDGET", budget=True)
        require(re.fullmatch("0|-?[1-9][0-9]*", value) is not None, "NLL_INTEGER_TOKEN")
        return self.check(int(value))

    def record_value(self, record):
        require(type(record) is dict and set(record) == {"numerator", "denominator"}, "NLL_RATIONAL_FIELDS")
        n, d = self.token(record["numerator"]), self.token(record["denominator"])
        require(d > 0, "NLL_RATIONAL_DENOMINATOR")
        value = self.check(Fraction(n, d))
        require(str(value.numerator) == record["numerator"]
                and str(value.denominator) == record["denominator"], "NLL_RATIONAL_CANONICAL")
        return value

    def record(self, value):
        self.check(value)
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}

    def matrix(self, value, k, v, *, positive=False):
        require(type(value) is list and len(value) == k and k*v <= PROFILE["max_pairs"],
                "NLL_MATRIX_SHAPE")
        output = []
        for row in value:
            require(type(row) is list and len(row) == v, "NLL_MATRIX_SHAPE")
            values = [self.f(x) for x in row]
            require(all(x > 0 if positive else x >= 0 for x in values), "NLL_MATRIX_SIGN")
            output.append(values)
        return output

    def intervals(self, value, k, v):
        require(type(value) is list and len(value) == k, "NLL_INTERVAL_SHAPE")
        output = []
        scale = 1 << 128
        for row in value:
            require(type(row) is list and len(row) == v, "NLL_INTERVAL_SHAPE")
            parsed = []
            for pair in row:
                require(type(pair) is list and len(pair) == 2, "NLL_INTERVAL_PAIR")
                low, high = self.token(pair[0]), self.token(pair[1])
                require(0 <= low <= high, "NLL_INTERVAL_ORDER")
                parsed.append((self.check(Fraction(low, scale)), self.check(Fraction(high, scale))))
            output.append(parsed)
        return output

    def metadata(self):
        return {"checkpoints": self.checkpoints, "maximum_checkpoints": PROFILE["max_outer_checkpoints"],
            "peak_exact_integer_bits": self.peak_bits, "maximum_exact_integer_bits": PROFILE["max_integer_bits"],
            "peak_explicitly_checked_temporary_bits": self.peak_checked_temporary_bits,
            "arithmetic_temporary_derived_bits_bound": 2*PROFILE["max_integer_bits"]+130,
            "scope": "outer helper checkpoints, not all operations or billable work"}


class LogBounds:
    def __init__(self, engine, exact):
        self.engine, self.exact = engine, exact
        self.requests, self.invocations, self.returns, self.raises = 0, 0, 0, 0
        self.admission_refusals, self.budget_refusals, self.validation_refusals = 0, 0, 0
        self.log_two = None
        self.ratios = 0

    def _call(self, value):
        e = self.exact
        self.requests += 1
        try:
            e.check(value)
            require(max(value.numerator.bit_length(), value.denominator.bit_length()) <= 130,
                    "NLL_LOG_ENDPOINT_BITS", budget=True)
            if self.invocations >= PROFILE["max_log_calls"]:
                self.budget_refusals += 1
                require(False, "NLL_LOG_CALL_BUDGET", budget=True)
        except BaseException:
            self.admission_refusals += 1
            raise
        self.invocations += 1
        try:
            pair = self.engine.log_interval(value)
        except BaseException:
            self.raises += 1
            raise
        self.returns += 1
        try:
            require(type(pair) is tuple and len(pair) == 2
                    and all(type(x) is Fraction for x in pair), "NLL_LOG_ENGINE_RESULT")
            e.check(*pair)
            require(pair[0] <= pair[1], "NLL_LOG_INTERVAL_ORDER")
        except BaseException:
            self.validation_refusals += 1
            raise
        return pair

    def _two(self):
        if self.log_two is None:
            self.log_two = self._call(Fraction(2))
        return self.log_two

    def _endpoint(self, value):
        if value == 1:
            return Fraction(), Fraction()
        if value == 2:
            return self._two()
        return self._call(value)

    def enclose(self, value):
        e = self.exact
        e.check(value)
        require(value > 0, "NLL_LOG_DOMAIN")
        self.ratios += 1
        require(self.ratios <= PROFILE["max_pairs"]+1, "NLL_LOG_RATIO_BUDGET", budget=True)
        if value == 1:
            return Fraction(), Fraction()
        n, d = value.numerator, value.denominator
        exponent = n.bit_length()-d.bit_length()
        compare = n < e.temporary(d << exponent) if exponent >= 0 else e.temporary(n << -exponent) < d
        if compare:
            exponent -= 1
        factor = Fraction(1 << exponent) if exponent >= 0 else Fraction(1, 1 << -exponent)
        reduced = e.div(value, factor)
        require(1 <= reduced < 2, "NLL_EXACT_RANGE_REDUCTION")
        scaled = e.temporary(reduced.numerator << PROFILE["range_dyadic_bits"])
        low_units, remainder = divmod(scaled, reduced.denominator)
        high_units = low_units+bool(remainder)
        low = Fraction(low_units, 1 << PROFILE["range_dyadic_bits"])
        high = Fraction(high_units, 1 << PROFILE["range_dyadic_bits"])
        low_pair = self._endpoint(low)
        lo = low_pair[0]
        hi = self._endpoint(high)[1] if high != low else low_pair[1]
        if exponent:
            two_low, two_high = self._two()
            left, right = (two_low, two_high) if exponent > 0 else (two_high, two_low)
            lo, hi = e.add(lo, e.mul(Fraction(exponent), left)), e.add(hi, e.mul(Fraction(exponent), right))
        require(lo <= hi, "NLL_OUTWARD_LOG_ORDER")
        return lo, hi

    def metadata(self):
        return {"ratios_requested": self.ratios, "log_endpoint_requests": self.requests,
            "public_log_interval_invocations": self.invocations,
            "public_log_interval_returns": self.returns, "public_log_interval_raises": self.raises,
            "endpoint_admission_refusals_before_invocation": self.admission_refusals,
            "public_log_budget_refusals_before_invocation": self.budget_refusals,
            "post_engine_return_validation_refusals": self.validation_refusals,
            "maximum_public_log_calls": PROFILE["max_log_calls"],
            "frozen_log_module_import_initializes_log2_series": True,
            "source_declared_series_terms_per_completed_call": 32,
            "source_declared_import_series_terms": 32,
            "engine_temporary_derived_bits_bound": PROFILE["log_engine_derived_temporary_bits_bound"],
            "engine_internal_bigints_not_runtime_instrumented": True, "cross_request_cache": False}


def reference_count_error(result, ctx, count_report, exact):
    """Re-derive each trusted error from fresh pinned Stage1 intervals and saved Ctilde."""
    e, k, v = exact, ctx["k"], ctx["v"]
    require(count_report["status"] == "recomputed-from-all-bound-rows"
            and count_report["reference_gate_scope"] ==
            "actual independent math.exp binary64 gates; exact interpretation thereafter"
            and count_report["normalized_interval_denominator"] == str(1 << 128)
            and count_report["complete_partition_coverage"] is True
            and count_report["same_parent_for_all_shards"] is True, "NLL_REFERENCE_SCOPE")
    weight = e.total(e.f(row["weight"]) for row in ctx["rows"])
    require(weight > 0 and weight == e.record_value(count_report["exact_global_raw_weight"]),
            "NLL_REFERENCE_GLOBAL_WEIGHT")
    shards = count_report["shards"]
    packets = result["per_shard_counts"]
    require(len(shards) == len(packets) == len(ctx["shards"]), "NLL_REFERENCE_SHARD_COVERAGE")
    values = e.matrix(result["global_counts"]["values"], k, v)
    all_values = [e.matrix(packet["values"], k, v) for packet in packets]
    all_intervals = []
    for declared, shard in zip(ctx["shards"], shards):
        require(shard["shard_id"] == declared["shard_id"], "NLL_REFERENCE_SHARD_ORDER")
        all_intervals.append(e.intervals(shard["normalized_count_intervals"], k, v))
    intervals = e.intervals(count_report["global_normalized_count_intervals"], k, v)
    normalized, errors, aggregation_total = [], [], Fraction()
    for j in range(k):
        normalized_row, error_row = [], []
        for o in range(v):
            saved = e.div(values[j][o], weight)
            shard_errors, raw_sum, interval_low, interval_high = [], Fraction(), Fraction(), Fraction()
            for matrix, boxes in zip(all_values, all_intervals):
                shard_saved = e.div(matrix[j][o], weight)
                low, high = boxes[j][o]
                shard_errors.append(max(abs(e.sub(shard_saved, low)), abs(e.sub(shard_saved, high))))
                raw_sum = e.add(raw_sum, matrix[j][o])
                interval_low, interval_high = e.add(interval_low, low), e.add(interval_high, high)
            require((interval_low, interval_high) == intervals[j][o], "NLL_REFERENCE_INTERVAL_PROPAGATION")
            aggregation = e.div(abs(e.sub(values[j][o], raw_sum)), weight)
            propagated = e.add(e.total(shard_errors), aggregation)
            direct = max(abs(e.sub(saved, interval_low)), abs(e.sub(saved, interval_high)))
            normalized_row.append(saved)
            error_row.append(max(propagated, direct))
            aggregation_total = e.add(aggregation_total, aggregation)
        normalized.append(normalized_row)
        errors.append(error_row)
    l1, maximum = e.total(x for row in errors for x in row), max(x for row in errors for x in row)
    require(l1 == e.record_value(count_report["global_l1_error_bound"])
            and maximum == e.record_value(count_report["maximum_item_error_bound"])
            and aggregation_total == e.record_value(count_report["aggregation_l1_error"]),
            "NLL_REFERENCE_ERROR_REDERIVATION")
    total = e.total(x for row in normalized for x in row)
    require(abs(e.sub(total, Fraction(1))) <= l1, "NLL_REFERENCE_COUNT_MASS")
    low_mass = e.total(pair[0] for row in intervals for pair in row)
    high_mass = e.total(pair[1] for row in intervals for pair in row)
    require(low_mass <= 1 <= high_mass, "NLL_REFERENCE_INTERVAL_MASS")
    return normalized, errors, {"exact_global_weight": e.record(weight),
        "saved_normalized_count_mass": e.record(total), "trusted_count_l1_error": e.record(l1),
        "trusted_count_max_item_error": e.record(maximum), "aggregation_l1_error": e.record(aggregation_total),
        "per_item_errors_rederived": k*v, "complete_source_rows": len(ctx["rows"]),
        "reference_gates_sha256": count_report["reference_gates_sha256"],
        "external_error_parameter_accepted": False, "producer_operation_order_checked_by_frozen_stage1": True}


def evaluate_bound(before, after, counts, errors, logs, exact):
    """A mathematical bound only; caller must establish all count origins and task bindings."""
    e = exact
    k, v = len(before), len(before[0])
    old, new = e.matrix(before, k, v, positive=True), e.matrix(after, k, v, positive=True)
    require(len(counts) == len(errors) == k and all(len(row) == v for row in counts+errors),
            "NLL_BOUND_COUNT_SHAPE")
    for row in counts+errors:
        for value in row:
            e.check(value)
            require(value >= 0, "NLL_BOUND_COUNT_SIGN")
    sums0, sums1 = [e.total(row) for row in old], [e.total(row) for row in new]
    minimum, maximum = min(sums0), max(sums1)
    ratio = e.div(minimum, maximum)
    if old == new:
        return {"method": "exact-coefficient-identity", "lower": Fraction(), "upper": Fraction(),
            "strict_reference_improvement": False, "sufficient_bound_functional_enclosed": False,
            "parent_minimum_row_mass": e.record(minimum), "candidate_maximum_row_mass": e.record(maximum),
            "coefficient_identity": True, "per_item": []}
    gain_low, gain_high, error_charge, items = Fraction(), Fraction(), Fraction(), []
    for j in range(k):
        row = []
        for o in range(v):
            count, error = counts[j][o], errors[j][o]
            e.check(count, error)
            require(count >= 0 and error >= 0, "NLL_BOUND_COUNT_SIGN")
            low, high = logs.enclose(e.div(new[j][o], old[j][o]))
            charge = e.mul(error, max(abs(low), abs(high)))
            gain_low, gain_high = e.add(gain_low, e.mul(count, low)), e.add(gain_high, e.mul(count, high))
            error_charge = e.add(error_charge, charge)
            row.append({"saved_normalized_count": e.record(count), "trusted_count_error": e.record(error),
                "log_ratio": [e.record(low), e.record(high)], "error_charge_upper": e.record(charge)})
        items.append(row)
    correction_low, correction_high = logs.enclose(ratio)
    lower = e.add(e.sub(gain_low, error_charge), correction_low)
    upper = e.add(e.add(gain_high, error_charge), correction_high)
    return {"method": "count-error-plus-exact-row-mass-correction", "lower": lower, "upper": upper,
        "strict_reference_improvement": lower > 0, "sufficient_bound_functional_enclosed": True,
        "surrogate_gain_interval": [e.record(gain_low), e.record(gain_high)],
        "count_error_charge_upper": e.record(error_charge),
        "row_mass_log_correction": [e.record(correction_low), e.record(correction_high)],
        "parent_minimum_row_mass": e.record(minimum), "candidate_maximum_row_mass": e.record(maximum),
        "coefficient_identity": False, "per_item": items}
