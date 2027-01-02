"""Independent bounded integer/Fraction reader accounting; no scientific import."""
from fractions import Fraction

MAX_BITS, MAX_WORK, MAX_EVIDENCE = 65536, 20000000, 4 * 1024 * 1024


class OracleRefusal(ValueError):
    def __init__(self, code, field, detail, budget=None):
        self.code, self.field, self.detail = code, field, detail
        self.accounting = None if budget is None else budget.record()
        super().__init__(code + ":" + field + ":" + detail)


class OracleBudget:
    def __init__(self, temporary_bits, work_limit, evidence_bytes=MAX_EVIDENCE):
        if (type(temporary_bits) is not int or not 2 <= temporary_bits <= MAX_BITS
                or type(work_limit) is not int or not 1 <= work_limit <= MAX_WORK
                or type(evidence_bytes) is not int or not 1 <= evidence_bytes <= MAX_EVIDENCE):
            raise OracleRefusal("oracle_profile", "budget", "fixed profile exceeded")
        self.temporary_bits, self.work_limit = temporary_bits, work_limit
        self.evidence_limit = evidence_bytes
        self.attempted = self.admitted = self.computed = self.returned = self.refused = 0
        self.peak_input_bits = self.peak_predicted_bits = self.peak_result_bits = 0
        self.evidence_reserved, self.categories = 0, {}

    def record(self):
        names = ("temporary_bits", "work_limit", "attempted", "admitted", "computed",
                 "returned", "refused", "peak_input_bits", "peak_predicted_bits",
                 "peak_result_bits", "evidence_reserved", "evidence_limit")
        return dict({k: getattr(self, k) for k in names},
                    categories={k: dict(v) for k, v in self.categories.items()},
                    native_execution=False, primitive_instruction_count=False,
                    evidence_reservation_is_complete_encoded_byte_bound=False)

    def fail(self, code, field, detail):
        self.refused += 1
        raise OracleRefusal(code, field, detail, self)

    def start(self, name, predicted=0):
        self.attempted += 1
        row = self.categories.setdefault(name, dict(attempted=0, admitted=0, computed=0, returned=0))
        row["attempted"] += 1
        if self.admitted >= self.work_limit:
            self.fail("oracle_work_limit", name, "operation not performed")
        if predicted > self.temporary_bits:
            self.fail("oracle_temporary_bits", name, "preoperation bound")
        self.peak_predicted_bits = max(self.peak_predicted_bits, predicted)
        self.admitted += 1
        row["admitted"] += 1

    def finish(self, name, value):
        self.computed += 1
        self.categories[name]["computed"] += 1
        items = value if type(value) is tuple else (value,)
        for item in items:
            if type(item) is int:
                size = abs(item).bit_length()
                self.peak_result_bits = max(self.peak_result_bits, size)
                if size > self.temporary_bits:
                    self.fail("oracle_result_bits", name, "computed result")
        self.returned += 1
        self.categories[name]["returned"] += 1
        return value

    def require(self, condition, code, field, detail):
        self.start("check")
        self.computed += 1
        self.categories["check"]["computed"] += 1
        if condition is not True:
            self.fail(code, field, detail)
        self.returned += 1
        self.categories["check"]["returned"] += 1

    def integer(self, value, field="integer"):
        self.start("integer_input")
        self.computed += 1
        self.categories["integer_input"]["computed"] += 1
        if type(value) is not int:
            self.fail("oracle_integer_type", field, "bool/float refused")
        size = abs(value).bit_length()
        self.peak_input_bits = max(self.peak_input_bits, size)
        if size > self.temporary_bits:
            self.fail("oracle_input_bits", field, "reader width exceeded")
        self.returned += 1
        self.categories["integer_input"]["returned"] += 1
        return value

    def add(self, a, b):
        self.integer(a); self.integer(b)
        self.start("add", max(abs(a).bit_length(), abs(b).bit_length()) + 1)
        return self.finish("add", a + b)

    def sub(self, a, b):
        self.integer(a); self.integer(b)
        self.start("subtract", max(abs(a).bit_length(), abs(b).bit_length()) + 1)
        return self.finish("subtract", a - b)

    def mul(self, a, b):
        self.integer(a); self.integer(b)
        self.start("multiply", abs(a).bit_length() + abs(b).bit_length())
        return self.finish("multiply", a * b)

    def divmod(self, a, b):
        self.integer(a); self.integer(b)
        self.require(b > 0, "oracle_denominator", "division", "positive denominator")
        self.start("divmod", max(abs(a).bit_length(), b.bit_length()))
        return self.finish("divmod", divmod(a, b))

    def compare(self, a, b):
        self.integer(a); self.integer(b)
        self.start("compare", max(abs(a).bit_length(), abs(b).bit_length()))
        return self.finish("compare", (a > b) - (a < b))

    def power_two(self, exponent):
        self.require(type(exponent) is int and 0 <= exponent < self.temporary_bits,
                     "oracle_shift_range", "exponent", "bounded nonnegative shift")
        self.start("power_two", exponent + 1)
        return self.finish("power_two", 1 << exponent)

    def total(self, values):
        result = 0
        for value in values:
            result = self.add(result, value)
        return result

    def ratio(self, a, b):
        self.integer(a); self.integer(b)
        self.require(b > 0, "oracle_denominator", "fraction", "positive denominator")
        self.start("fraction_normalize", max(abs(a).bit_length(), b.bit_length()))
        value = Fraction(a, b)
        self.finish("fraction_normalize", (value.numerator, value.denominator))
        return value

    def reserve_evidence(self, size):
        self.require(type(size) is int and size >= 0, "oracle_evidence", "size", "integer required")
        self.require(self.evidence_reserved + size <= self.evidence_limit,
                     "oracle_evidence_limit", "report", "complete evidence exceeds budget")
        self.evidence_reserved += size


def budget_for_task(task):
    return OracleBudget(task.limits.gate_temporary_bits, task.limits.gate_work_units)


def require_budget(budget):
    if type(budget) is not OracleBudget:
        raise OracleRefusal("oracle_budget_type", "budget", "OracleBudget required")
    return budget
