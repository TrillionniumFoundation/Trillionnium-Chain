"""Bounded independent bytes grammar. JSON calls are bounded units, not CPU counts."""
import base64
import binascii
import hashlib
import json
import re
from fractions import Fraction

from common_dyadic_heat_v1.heat_independent_budget import OracleRefusal

DECIMAL = re.compile(r"(?:0|-[1-9][0-9]*|[1-9][0-9]*)\Z")
IDENTIFIER = re.compile(r"[A-Za-z0-9_.:-]{1,64}\Z")
DIGEST = re.compile(r"[0-9a-f]{64}\Z")


def keys(value, names, b, field):
    b.require(type(value) is dict, "reader_object", field, "JSON object required")
    b.require(set(value) == set(names), "reader_keys", field, "closed exact keys")
    return value


def small(value, low, high, b, field):
    b.require(type(value) is int and low <= value <= high,
              "reader_small_integer", field, "bounded integer, not bool")
    return value


def text(value, pattern, b, field):
    b.require(type(value) is str and pattern.fullmatch(value) is not None,
              "reader_text", field, "canonical text required")
    return value


def integer(value, bits, b, field, nonnegative=False):
    limit = (bits * 30103) // 100000 + 2
    b.require(type(value) is str and len(value) <= limit + 1,
              "reader_integer_text", field, "bounded decimal string required")
    b.require(DECIMAL.fullmatch(value) is not None,
              "reader_integer_grammar", field, "canonical signed decimal")
    b.start("codec_decimal", bits)
    result = int(value)
    b.finish("codec_decimal", result)
    b.require(abs(result).bit_length() <= bits,
              "reader_integer_bits", field, "declared width")
    if nonnegative:
        b.require(result >= 0, "reader_negative_integer", field, "nonnegative")
    return result


def rational(value, bits, b, field):
    keys(value, ("n", "d"), b, field)
    n = integer(value["n"], bits, b, field + ".n")
    d = integer(value["d"], bits, b, field + ".d", True)
    b.require(d > 0, "reader_rational_denominator", field, "strictly positive")
    q = b.ratio(n, d)
    b.require((q.numerator, q.denominator) == (n, d),
              "reader_rational_reduction", field, "reduced, zero is 0/1")
    return q


def digest(raw, b, field):
    b.start("codec_sha256")
    result = hashlib.sha256(raw).hexdigest()
    b.finish("codec_sha256", len(raw))
    return result


def _depth(raw, b, field):
    b.start("codec_json_depth_scan")
    depth = 0
    quoted = escaped = False
    for value in raw:
        if quoted:
            if escaped:
                escaped = False
            elif value == 92:
                escaped = True
            elif value == 34:
                quoted = False
        elif value == 34:
            quoted = True
        elif value in (91, 123):
            depth += 1
            if depth > 24:
                b.finish("codec_json_depth_scan", len(raw))
                b.fail("reader_json_depth", field, "depth exceeds 24")
        elif value in (93, 125):
            depth -= 1
    b.finish("codec_json_depth_scan", len(raw))


def decode(raw, cap, b, field):
    b.require(type(raw) is bytes, "reader_bytes", field, "actual immutable bytes")
    b.require(len(raw) <= cap, "reader_document_bytes", field, "fixed byte cap")
    _depth(raw, b, field)

    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError("duplicate object key")
            out[key] = value
        return out

    def number(token):
        if len(token) > 16:
            raise ValueError("small JSON integer token exceeds 16 characters")
        return int(token)

    def forbidden(_):
        raise ValueError("floating or nonfinite JSON number")

    b.start("codec_json_decode")
    try:
        result = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                            parse_int=number, parse_float=forbidden,
                            parse_constant=forbidden)
    except (UnicodeError, ValueError, RecursionError) as exc:
        b.finish("codec_json_decode", len(raw))
        b.fail("reader_json", field, type(exc).__name__ + ": " + str(exc))
    b.finish("codec_json_decode", len(raw))
    return result


def vector(value, length, parser, b, field):
    b.require(type(value) is list and len(value) == length,
              "reader_vector", field, "exact list length")
    return tuple(parser(x, field + "[" + str(i) + "]") for i, x in enumerate(value))


def matrix(value, rows, columns, parser, b, field):
    return vector(value, rows,
                  lambda row, name: vector(row, columns, parser, b, name), b, field)


def base64_token(value, b, field):
    b.require(type(value) is str and len(value) <= 4096,
              "reader_token_base64", field, "bounded ASCII base64")
    b.start("codec_base64_decode")
    try:
        encoded = value.encode("ascii")
        decoded = base64.b64decode(encoded, validate=True)
        canonical = base64.b64encode(decoded)
    except (UnicodeError, ValueError, binascii.Error) as exc:
        b.finish("codec_base64_decode", len(value))
        b.fail("reader_token_base64", field, type(exc).__name__)
    b.finish("codec_base64_decode", len(decoded))
    b.require(canonical == encoded, "reader_token_base64", field,
              "canonical padded base64, including canonical empty bytes")
    return len(decoded)
