"""Bounded sparse-v2 byte grammar; separate manifest cap is explicit."""
import hashlib
import json
import re
from fractions import Fraction
from common_dyadic_heat_v1.heat_independent_budget import require_budget
from .sparse_types import MAX_ARTIFACT_BITS, MAX_DOCUMENT_BYTES, MAX_VOCAB_BYTES

_ID = re.compile(r"[A-Za-z0-9_.:-]{1,64}")
_SHA = re.compile(r"[0-9a-f]{64}")

def keys(value, expected, b, field):
    b.require(type(value) is dict and set(value) == set(expected),
              "sparse_object_keys", field, "closed declared fields")
    return value


def small(value, low, high, b, field):
    b.require(type(value) is int and low <= value <= high,
              "sparse_small_integer", field, "bounded JSON integer, not bool")
    return value


def decimal(value, bits, b, field, nonnegative=False):
    b.require(type(value) is str and 1 <= len(value) <= (bits + 2) // 3 + 2,
              "sparse_decimal_length", field, "preallocation string cap")
    digits = value[1:] if value.startswith("-") else value
    b.require(bool(digits) and digits.isascii() and digits.isdigit() and
              (digits == "0" or not digits.startswith("0")) and value != "-0",
              "sparse_decimal_canonical", field, "canonical exact integer")
    b.start("decimal_parse", 4 * len(digits) + 1)
    result = b.finish("decimal_parse", int(value))
    b.require(abs(result).bit_length() <= bits and (not nonnegative or result >= 0),
              "sparse_decimal_bits", field, "input width/sign")
    return result


def rat(value, bits, b, field):
    keys(value, ("n", "d"), b, field)
    numerator = decimal(value["n"], bits, b, field + ".n")
    denominator = decimal(value["d"], bits, b, field + ".d", True)
    b.require(denominator > 0, "sparse_fraction_denominator", field, "positive")
    result = b.ratio(numerator, denominator)
    b.require(result.numerator == numerator and result.denominator == denominator,
              "sparse_fraction_canonical", field, "reduced; zero is 0/1")
    return result


def identifier(value, b, field, digest=False):
    pattern = _SHA if digest else _ID
    b.require(type(value) is str and pattern.fullmatch(value) is not None,
              "sparse_identifier", field, "fixed canonical ASCII identity")
    return value


def load_object(raw, cap, b, field, *, maximum_bytes=MAX_DOCUMENT_BYTES):
    b = require_budget(b)
    b.require(type(cap) is int and maximum_bytes in (MAX_DOCUMENT_BYTES, MAX_VOCAB_BYTES) and
              type(raw) is bytes and 0 < len(raw) <= cap <= maximum_bytes,
              "sparse_document_bytes", field, "bounded immutable UTF-8 bytes")
    inside, escaped, depth = False, False, 0
    for byte in raw:
        b.start("json_byte_scan", 8)
        if inside:
            if escaped:
                escaped = False
            elif byte == 92:
                escaped = True
            elif byte == 34:
                inside = False
        elif byte == 34:
            inside = True
        elif byte in (91, 123):
            depth += 1
            b.require(depth <= 24, "sparse_json_depth", field, "bounded before JSON parse")
        elif byte in (93, 125):
            depth -= 1
            b.require(depth >= 0, "sparse_json_nesting", field, "nonnegative depth")
        b.finish("json_byte_scan", byte)
    b.require(depth == 0 and not inside, "sparse_json_closed", field, "closed structure")
    def pairs(items):
        output = {}
        for key, value in items:
            b.require(key not in output, "sparse_duplicate_key", field, key)
            output[key] = value
        return output
    def integer(text):
        b.require(len(text.lstrip("-")) <= 16,
                  "sparse_json_integer_size", field, "large values use decimal strings")
        b.start("json_small_integer", 4 * len(text) + 1)
        return b.finish("json_small_integer", int(text))
    def reject_number(unused):
        b.fail("sparse_json_float", field, "float and nonfinite values refused")
    b.start("utf8_decode", 8)
    try:
        text = b.finish("utf8_decode", raw.decode("utf-8", "strict"))
    except UnicodeDecodeError:
        b.fail("sparse_utf8", field, "invalid UTF-8")
    b.start("json_decode", 8)
    try:
        result = json.loads(text, object_pairs_hook=pairs, parse_int=integer,
                            parse_float=reject_number, parse_constant=reject_number)
    except json.JSONDecodeError:
        b.fail("sparse_json_syntax", field, "invalid JSON")
    b.finish("json_decode", None)
    b.require(type(result) is dict, "sparse_document_type", field, "top object")
    b.start("sha256_actual_bytes", 256)
    digest = b.finish("sha256_actual_bytes", hashlib.sha256(raw).hexdigest())
    b.reserve_evidence(len(raw))
    return result, digest


def integer_wire(value, b):
    b.integer(value)
    b.require(abs(value).bit_length() <= MAX_ARTIFACT_BITS,
              "sparse_output_integer_bits", "artifact", "bounded decimal conversion")
    b.start("decimal_output", abs(value).bit_length())
    return b.finish("decimal_output", str(value))


def rational_wire(value, b):
    b.require(type(value) is Fraction, "sparse_output_rational", "artifact", "exact Fraction")
    return {"n": integer_wire(value.numerator, b), "d": integer_wire(value.denominator, b)}


def encode_canonical(value, cap, budget):
    """Emit bounded ASCII JSON pieces; never allocate an unbounded whole document."""
    b = require_budget(budget)
    b.require(type(cap) is int and 1 <= cap <= MAX_DOCUMENT_BYTES,
              "sparse_output_cap", "artifact", "fixed output bytes")
    pieces, used = [], 0
    def emit(text):
        nonlocal used
        b.require(used + len(text) <= cap, "sparse_output_bytes", "artifact", "actual encoded cap")
        b.start("json_output_piece", 8)
        pieces.append(text)
        used += len(text)
        b.finish("json_output_piece", None)
    def walk(item, depth):
        b.require(depth <= 24, "sparse_output_depth", "artifact", "bounded JSON")
        if item is None or type(item) is bool:
            emit("null" if item is None else "true" if item else "false")
        elif type(item) is str:
            b.require(len(item) <= MAX_DOCUMENT_BYTES, "sparse_output_string", "artifact", "bounded")
            emit(json.dumps(item, ensure_ascii=True, separators=(",", ":")))
        elif type(item) is int:
            b.require(abs(item).bit_length() <= 53, "sparse_output_small_integer", "artifact", "small JSON")
            emit(str(item))
        elif type(item) in (tuple, list):
            emit("[")
            for index, child in enumerate(item):
                if index:
                    emit(",")
                walk(child, depth + 1)
            emit("]")
        elif type(item) is dict:
            b.require(all(type(key) is str for key in item),
                      "sparse_output_keys", "artifact", "string keys")
            emit("{")
            for index, key in enumerate(sorted(item)):
                if index:
                    emit(",")
                emit(json.dumps(key, ensure_ascii=True)); emit(":")
                walk(item[key], depth + 1)
            emit("}")
        else:
            b.fail("sparse_output_type", "artifact", "unsupported JSON value")
    walk(value, 0)
    b.start("json_output_join", 8)
    raw = b.finish("json_output_join", "".join(pieces).encode("ascii"))
    b.reserve_evidence(len(raw))
    return raw
