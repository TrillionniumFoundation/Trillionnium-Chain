"""Strict bounded bytes primitives; no producer parser or mathematical implementation."""
import hashlib
import json
from fractions import Fraction

from common_dyadic_heat_v1.heat_independent_budget import require_budget

MAX_REQUEST_BYTES = 65536
MAX_CANDIDATE_BYTES = 262144
MAX_JSON_DEPTH = 24
MAX_DECIMAL_BITS = 8192


def exact_keys(obj, keys, budget, field):
    budget.require(type(obj) is dict and set(obj) == set(keys),
                   "reader_object_fields", field, "exact declared object keys")
    return obj


def _small_json_integer(text, budget):
    digits = text[1:] if text.startswith("-") else text
    budget.require(len(digits) <= 16, "reader_json_integer_size", "JSON",
                   "large exact integers must use bounded decimal strings")
    budget.start("json_integer_parse", 4 * len(digits) + 1)
    return budget.finish("json_integer_parse", int(text))


def decode_object(raw, max_bytes, budget, field):
    """Bind the original bytes; never assume re-encoding equals the supplied object."""
    b = require_budget(budget)
    b.require(type(raw) is bytes and type(max_bytes) is int and
              1 <= max_bytes <= MAX_CANDIDATE_BYTES,
              "reader_bytes_type", field, "immutable bytes and fixed cap")
    b.require(0 < len(raw) <= max_bytes, "reader_bytes_limit", field, "bounded actual bytes")
    b.reserve_evidence(len(raw))
    in_string, escaped, depth = False, False, 0
    for byte in raw:
        b.start("json_byte_scan", 8)
        if in_string:
            if escaped:
                escaped = False
            elif byte == 92:
                escaped = True
            elif byte == 34:
                in_string = False
        elif byte == 34:
            in_string = True
        elif byte in (91, 123):
            depth += 1
            b.require(depth <= MAX_JSON_DEPTH, "reader_json_depth", field,
                      "parse refused before recursive decoding")
        elif byte in (93, 125):
            depth -= 1
            b.require(depth >= 0, "reader_json_structure", field, "negative nesting")
        b.finish("json_byte_scan", byte)
    b.require(not in_string and depth == 0, "reader_json_structure", field,
              "closed bounded structure")
    def pairs(items):
        result = {}
        for key, value in items:
            b.require(key not in result, "reader_json_duplicate_key", field, key)
            result[key] = value
        return result
    def reject_float(_):
        b.fail("reader_json_float", field, "floating JSON numbers are not accepted")
    def reject_constant(_):
        b.fail("reader_json_nonfinite", field, "nonfinite JSON constants are not accepted")
    b.start("utf8_decode", 8)
    text = b.finish("utf8_decode", raw.decode("utf-8", "strict"))
    b.start("json_decode", 8)
    obj = json.loads(text, object_pairs_hook=pairs,
                     parse_int=lambda value: _small_json_integer(value, b),
                     parse_float=reject_float, parse_constant=reject_constant)
    b.finish("json_decode", None)
    b.require(type(obj) is dict, "reader_json_top_level", field, "object required")
    b.start("sha256_actual_bytes", 256)
    digest = b.finish("sha256_actual_bytes", hashlib.sha256(raw).hexdigest())
    return obj, digest


def decimal_integer(value, bits, budget, field, nonnegative=False):
    b = budget
    b.require(type(bits) is int and 1 <= bits <= MAX_DECIMAL_BITS,
              "reader_decimal_profile", field, "fixed bounded bit cap")
    b.require(type(value) is str and 1 <= len(value) <= (bits + 2) // 3 + 2,
              "reader_decimal_length", field, "bounded decimal string before int allocation")
    digits = value[1:] if value.startswith("-") else value
    b.require(bool(digits) and digits.isascii() and digits.isdigit() and
              (digits == "0" or not digits.startswith("0")) and value != "-0",
              "reader_decimal_canonical", field, "canonical signed decimal")
    b.start("decimal_parse", 4 * len(digits) + 1)
    result = b.finish("decimal_parse", int(value))
    b.require(result.bit_length() <= bits and (not nonnegative or result >= 0),
              "reader_decimal_range", field, "declared bit and sign range")
    return result


def rational_value(obj, bits, budget, field):
    exact_keys(obj, ("n", "d"), budget, field)
    numerator = decimal_integer(obj["n"], bits, budget, field + ".n")
    denominator = decimal_integer(obj["d"], bits, budget, field + ".d", True)
    budget.require(denominator > 0, "reader_fraction_denominator", field, "positive")
    result = budget.ratio(numerator, denominator)
    budget.require(result.numerator == numerator and result.denominator == denominator,
                   "reader_fraction_canonical", field, "reduced Fraction, zero is 0/1")
    return result


def rational_rows(value, rows, columns, bits, budget, field):
    budget.require(type(value) is list and len(value) == rows,
                   "reader_array_shape", field, "complete declared rows")
    output = []
    for i, row in enumerate(value):
        budget.require(type(row) is list and len(row) == columns,
                       "reader_array_shape", field, "complete declared columns")
        output.append(tuple(rational_value(v, bits, budget,
                                           field + "." + str(i) + "." + str(j))
                            for j, v in enumerate(row)))
    return tuple(output)


def integer_rows(value, rows, columns, bits, budget, field):
    budget.require(type(value) is list and len(value) == rows,
                   "reader_array_shape", field, "complete declared rows")
    output = []
    for i, row in enumerate(value):
        budget.require(type(row) is list and len(row) == columns,
                       "reader_array_shape", field, "complete declared columns")
        output.append(tuple(decimal_integer(v, bits, budget,
                                            field + "." + str(i) + "." + str(j), True)
                            for j, v in enumerate(row)))
    return tuple(output)
