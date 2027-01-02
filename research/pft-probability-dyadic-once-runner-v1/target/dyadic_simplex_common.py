"""Shared strict inputs, bounded Fraction arithmetic and exact z construction.

The writer and verifier intentionally share this module, Python Fraction and
public input identity. Allocation/ranking/gap and saved-value checks are separate.
No functions in this module run numerical work at import.
"""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import struct
import sys

PROFILE = "exact-rational-dyadic-simplex-v1"
RECORD_SCHEMA = "hepta.dyadic-simplex-allocation.v1"
MAX_DIMENSION = 32
MAX_BITS = 8192
MAX_TEMP_BITS = 16386
MAX_OPERATIONS = 100000
MAX_RECORD_BYTES = 1048576
MAX_RECORD_NODES = 4096
MAX_TOKEN_CHARS = 2500
F = Fraction


class DyadicError(ValueError):
    def __init__(self, code, detail, receipt, category="input_invalid"):
        super().__init__(code + ": " + detail)
        self.code, self.detail, self.category = code, detail, category
        self.status = "budget_exhausted" if category == "budget" else "refused"
        self.receipt = receipt

    def to_record(self):
        return {"status": self.status, "code": self.code, "detail": self.detail,
                "category": self.category, "receipt": self.receipt}


class BudgetError(DyadicError):
    def __init__(self, code, detail, receipt):
        super().__init__(code, detail, receipt, "budget")


class Budget:
    def __init__(self):
        self.operations = 0
        self.categories = {}

    def receipt(self):
        return {"schema": "hepta.dyadic-simplex-operation-categories.v1",
                "operations": self.operations, "categories": dict(self.categories),
                "limits": {"dimension": MAX_DIMENSION, "fraction_bits": MAX_BITS,
                           "temporary_bits": MAX_TEMP_BITS,
                           "operations": MAX_OPERATIONS,
                           "record_bytes": MAX_RECORD_BYTES},
                "cpu_units": False}

    def fail(self, code, detail, category="input_invalid"):
        if category == "budget":
            raise BudgetError(code, detail, self.receipt())
        raise DyadicError(code, detail, self.receipt(), category)

    def tick(self, category):
        self.operations += 1
        self.categories[category] = self.categories.get(category, 0) + 1
        if self.operations > MAX_OPERATIONS:
            self.fail("operation_budget", "bounded helper category limit", "budget")

    def check(self, x, kind="working"):
        self.tick("fraction_validation")
        if type(x) is not F:
            self.fail("fraction_required", kind + " values must be explicit Fraction")
        if max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > MAX_BITS:
            self.fail(kind + "_bits", kind + " normalized Fraction exceeds 8192 bits",
                      "budget")
        return x

    def temporary(self, x):
        if type(x) is not int or abs(x).bit_length() > MAX_TEMP_BITS:
            self.fail("temporary_bits", "temporary integer exceeds 16386 bits", "budget")
        return x

    def fraction(self, numerator, denominator=1):
        self.tick("fraction_normalization")
        self.temporary(numerator)
        self.temporary(denominator)
        if denominator <= 0:
            self.fail("internal_denominator", "nonpositive arithmetic denominator",
                      "arithmetic_invalid")
        return self.check(F(numerator, denominator))

    def add(self, x, y):
        self.tick("add")
        return self.fraction(self.temporary(x.numerator * y.denominator
                                           + y.numerator * x.denominator),
                             self.temporary(x.denominator * y.denominator))

    def sub(self, x, y):
        self.tick("subtract")
        return self.fraction(self.temporary(x.numerator * y.denominator
                                           - y.numerator * x.denominator),
                             self.temporary(x.denominator * y.denominator))

    def mul(self, x, y):
        self.tick("multiply")
        return self.fraction(self.temporary(x.numerator * y.numerator),
                             self.temporary(x.denominator * y.denominator))

    def div(self, x, y):
        self.tick("divide")
        if y == 0:
            self.fail("division_by_zero", "zero exact denominator", "arithmetic_invalid")
        n = self.temporary(x.numerator * y.denominator)
        d = self.temporary(x.denominator * y.numerator)
        if d < 0:
            n, d = -n, -d
        return self.fraction(n, d)

    def compare(self, x, y):
        self.tick("compare")
        left = self.temporary(x.numerator * y.denominator)
        right = self.temporary(y.numerator * x.denominator)
        return (left > right) - (left < right)

    def scaled_numerator(self, x, scale):
        self.tick("scaled_integer")
        return self.temporary(x.numerator * scale)

    def total(self, values):
        answer = F(0)
        for value in values:
            answer = self.add(answer, value)
        return answer


@dataclass(frozen=True)
class Prepared:
    anchor: tuple
    candidate: tuple
    lower: tuple
    coefficients: object
    delta: object
    retention: object
    p: int
    denominator: int
    lower_units: tuple
    rounded_lower: tuple
    e: Fraction
    slack: Fraction
    rounded_slack: Fraction
    z: tuple
    case: str
    request_sha256: str


def rational_record(value):
    return {"n": str(value.numerator), "d": str(value.denominator)}


def rational_from_record(value, budget):
    if type(value) is not dict or set(value) != {"n", "d"}:
        budget.fail("rational_record", "expected canonical n/d object", "output_invalid")
    integers = []
    for key in ("n", "d"):
        token = value[key]
        if type(token) is not str or not token or len(token) > MAX_TOKEN_CHARS:
            budget.fail("rational_token_budget", "invalid or oversized decimal token",
                        "budget" if type(token) is str and len(token) > MAX_TOKEN_CHARS
                        else "output_invalid")
        digits = token[1:] if token.startswith("-") else token
        if not digits or any(ch < "0" or ch > "9" for ch in digits):
            budget.fail("rational_token", "decimal integer syntax", "output_invalid")
        integer = int(token)
        if str(integer) != token:
            budget.fail("rational_canonical", "noncanonical decimal token",
                        "output_invalid")
        integers.append(integer)
    n, d = integers
    if d <= 0:
        budget.fail("rational_denominator", "denominator must be positive", "output_invalid")
    if max(abs(n).bit_length(), d.bit_length()) > MAX_BITS:
        budget.fail("record_fraction_bits", "record Fraction exceeds 8192 bits", "budget")
    result = budget.fraction(n, d)
    if (result.numerator, result.denominator) != (n, d):
        budget.fail("rational_canonical", "record must be reduced", "output_invalid")
    return result


def bounded_json(value, budget):
    nodes, encoded_size = [0], [0]

    def add_size(count):
        encoded_size[0] += count
        if encoded_size[0] > MAX_RECORD_BYTES:
            budget.fail("record_byte_budget", "encoded record exceeds 1 MiB", "budget")

    def string_size(token):
        budget.tick("json_string_size")
        return len(json.dumps(token, ensure_ascii=True).encode("ascii"))

    def visit(item, depth):
        nodes[0] += 1
        if nodes[0] > MAX_RECORD_NODES or depth > 12:
            budget.fail("record_structure_budget", "record nodes/depth exceeded", "budget")
        if type(item) is dict:
            if len(item) > MAX_RECORD_NODES:
                budget.fail("record_structure_budget", "too many object keys", "budget")
            add_size(2 + max(0, len(item) - 1))
            for key, val in item.items():
                if type(key) is not str or len(key) > 128:
                    budget.fail("record_key", "invalid record key", "output_invalid")
                add_size(string_size(key) + 1)
                visit(val, depth + 1)
        elif type(item) in (list, tuple):
            if len(item) > MAX_RECORD_NODES:
                budget.fail("record_structure_budget", "too many sequence entries", "budget")
            add_size(2 + max(0, len(item) - 1))
            for val in item:
                visit(val, depth + 1)
        elif type(item) is str:
            if len(item) > MAX_TOKEN_CHARS:
                budget.fail("record_string_budget", "record string too long", "budget")
            add_size(string_size(item))
        elif type(item) is int:
            if abs(item).bit_length() > MAX_BITS:
                budget.fail("record_integer_budget", "record integer too wide", "budget")
            add_size(len(str(item)))
        elif item is None:
            add_size(4)
        elif type(item) is bool:
            add_size(4 if item else 5)
        else:
            budget.fail("record_type", "only JSON scalar/container values", "output_invalid")

    visit(value, 0)
    budget.tick("json_encoding")
    raw = json.dumps(value, ensure_ascii=True, allow_nan=False,
                     sort_keys=True, separators=(",", ":")).encode("utf-8")
    if len(raw) != encoded_size[0]:
        budget.fail("record_size_identity", "JSON size preflight differs",
                    "arithmetic_invalid")
    return raw


def _vector(value, name, dimension, budget):
    if type(value) not in (list, tuple):
        budget.fail("vector_required", name + " must be list or tuple")
    if len(value) > MAX_DIMENSION:
        budget.fail("dimension_budget", name + " has more than 32 entries", "budget")
    if len(value) != dimension:
        budget.fail("dimension", name + " length mismatch")
    return tuple(budget.check(item, "input") for item in value)


def require_binary64(budget):
    info = sys.float_info
    if (info.radix, info.mant_dig, info.max_exp, info.min_exp, struct.calcsize("d")) != (
            2, 53, 1024, -1021, 8):
        budget.fail("binary64_host", "requires radix-2 IEEE binary64 host",
                    "profile_unsupported")


def prepare(anchor, candidate, lower, p, budget, *, coefficients=None,
            delta=None, retention=None):
    if type(p) is not int or not 1 <= p <= 53:
        budget.fail("precision", "p must be an exact int in 1..53")
    if type(anchor) not in (list, tuple) or not anchor:
        budget.fail("anchor_vector", "nonempty explicit Fraction anchor required")
    dimension = len(anchor)
    if dimension > MAX_DIMENSION:
        budget.fail("dimension_budget", "V exceeds 32", "budget")
    b = _vector(anchor, "anchor", dimension, budget)
    q = _vector(candidate, "candidate", dimension, budget)
    ell = _vector(lower, "lower", dimension, budget)
    a = None if coefficients is None else _vector(
        coefficients, "coefficients", dimension, budget)
    zero, one = F(0), F(1)
    if any(budget.compare(x, zero) < 0 for x in b + q + ell):
        budget.fail("negative_probability", "anchor/candidate/lower must be nonnegative")
    if budget.total(b) != one or budget.total(q) != one:
        budget.fail("simplex", "anchor and candidate must each sum exactly to one")
    if any(budget.compare(l, x) > 0 for l, x in zip(ell, b)):
        budget.fail("anchor_lower", "lower exceeds anchor")
    if any(budget.compare(l, x) > 0 for l, x in zip(ell, q)):
        budget.fail("candidate_lower", "lower exceeds candidate")
    if a is not None and any(budget.compare(x, zero) < 0 for x in a):
        budget.fail("negative_coefficient", "coefficients must be nonnegative")
    D = 1 << p
    if any(budget.scaled_numerator(x, D) % x.denominator for x in b):
        budget.fail("anchor_grid", "anchor must itself lie on the requested dyadic grid")
    if (delta is None) != (retention is None):
        budget.fail("probability_contract", "delta and retention must be supplied together")
    if delta is not None:
        delta = budget.check(delta, "input")
        retention = budget.check(retention, "input")
        if not (budget.compare(delta, zero) > 0 and
                budget.compare(delta, F(1, dimension)) < 0 and
                budget.compare(retention, zero) > 0 and
                budget.compare(retention, one) < 0):
            budget.fail("probability_contract", "requires 0<delta<1/V and 0<c<1")
        for x, l in zip(b, ell):
            if budget.compare(x, delta) < 0:
                budget.fail("anchor_floor", "anchor violates delta floor")
            cx = budget.mul(retention, x)
            wanted = delta if budget.compare(delta, cx) >= 0 else cx
            if l != wanted:
                budget.fail("lower_contract", "lower must equal max(delta,c*anchor)")
    L = tuple(-((-budget.scaled_numerator(l, D)) // l.denominator) for l in ell)
    if sum(L) > D:
        budget.fail("grid_capacity", "rounded lower exceeds grid capacity",
                    "arithmetic_invalid")
    rounded = tuple(budget.fraction(k, D) for k in L)
    slack = budget.sub(one, budget.total(ell))
    rounded_slack = budget.sub(one, budget.total(rounded))
    e = budget.total(tuple(budget.sub(x, l) for x, l in zip(rounded, ell)))
    if slack == zero:
        if q != ell or b != ell or e != zero:
            budget.fail("zero_slack_identity", "inconsistent zero-slack inputs",
                        "arithmetic_invalid")
        z, case = b, "zero_original_slack"
    else:
        ratio = budget.div(rounded_slack, slack)
        z = tuple(budget.add(l, budget.mul(ratio, budget.sub(x, old)))
                  for l, x, old in zip(rounded, q, ell))
        case = "zero_rounded_slack" if rounded_slack == zero else "positive_slack"
    require_binary64(budget)
    request = {"profile": PROFILE, "p": p,
               "anchor": [rational_record(x) for x in b],
               "candidate": [rational_record(x) for x in q],
               "lower": [rational_record(x) for x in ell],
               "coefficients": None if a is None else [rational_record(x) for x in a],
               "delta": None if delta is None else rational_record(delta),
               "retention": None if retention is None else rational_record(retention)}
    identity = hashlib.sha256(bounded_json(request, budget)).hexdigest()
    return Prepared(b, q, ell, a, delta, retention, p, D, L, rounded,
                    e, slack, rounded_slack, z, case, identity)
