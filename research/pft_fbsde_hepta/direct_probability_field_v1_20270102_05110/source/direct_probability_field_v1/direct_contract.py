"""Closed, bounded original-byte contract and canonical output serialization."""
import hashlib
import json
import re
from fractions import Fraction

from common_dyadic_heat_v1.heat_independent_budget import require_budget
from .direct_types import (
    DATA_SCHEMA, TASK_SCHEMA, FAMILY, PROFILE, MAX_RAW_ROWS, MAX_DIMENSION,
    MAX_VOCABULARY, MAX_INPUT_BITS, MAX_ARTIFACT_BITS, MAX_TASK_BYTES,
    MAX_DOCUMENT_BYTES, RawRow, Plan, Limits, ParsedInput,
)

_ID = re.compile(r"[A-Za-z0-9_.:-]{1,64}")
_SHA = re.compile(r"[0-9a-f]{64}")
TASK_KEYS = ("schema", "kind", "family", "numeric_profile", "operation_id",
             "dataset_sha256", "encoder_sha256", "state_dim", "vocabulary_size",
             "delta", "epsilon", "physics", "solver_plan", "limits")
PLAN_KEYS = ("tau", "t", "k", "exp_bits", "gate_bits", "readout_bits", "neumann_order")


def keys(value, expected, b, field):
    b.require(type(value) is dict and set(value) == set(expected),
              "producer_object_keys", field, "closed declared fields")
    return value


def small(value, low, high, b, field):
    b.require(type(value) is int and low <= value <= high,
              "producer_small_integer", field, "bounded JSON integer, not bool")
    return value


def decimal(value, bits, b, field, nonnegative=False):
    b.require(type(value) is str and 1 <= len(value) <= (bits + 2) // 3 + 2,
              "producer_decimal_length", field, "preallocation string cap")
    digits = value[1:] if value.startswith("-") else value
    b.require(bool(digits) and digits.isascii() and digits.isdigit() and
              (digits == "0" or not digits.startswith("0")) and value != "-0",
              "producer_decimal_canonical", field, "canonical exact integer")
    b.start("decimal_parse", 4 * len(digits) + 1)
    result = b.finish("decimal_parse", int(value))
    b.require(abs(result).bit_length() <= bits and (not nonnegative or result >= 0),
              "producer_decimal_bits", field, "input width/sign")
    return result


def rat(value, bits, b, field):
    keys(value, ("n", "d"), b, field)
    numerator = decimal(value["n"], bits, b, field + ".n")
    denominator = decimal(value["d"], bits, b, field + ".d", True)
    b.require(denominator > 0, "producer_fraction_denominator", field, "positive")
    result = b.ratio(numerator, denominator)
    b.require(result.numerator == numerator and result.denominator == denominator,
              "producer_fraction_canonical", field, "reduced; zero is 0/1")
    return result


def identifier(value, b, field, digest=False):
    pattern = _SHA if digest else _ID
    b.require(type(value) is str and pattern.fullmatch(value) is not None,
              "producer_identifier", field, "fixed canonical ASCII identity")
    return value


def load_object(raw, cap, b, field):
    b = require_budget(b)
    b.require(type(raw) is bytes and 0 < len(raw) <= cap <= MAX_DOCUMENT_BYTES,
              "producer_document_bytes", field, "bounded immutable UTF-8 bytes")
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
            b.require(depth <= 24, "producer_json_depth", field, "bounded before JSON parse")
        elif byte in (93, 125):
            depth -= 1
            b.require(depth >= 0, "producer_json_nesting", field, "nonnegative depth")
        b.finish("json_byte_scan", byte)
    b.require(depth == 0 and not inside, "producer_json_closed", field, "closed structure")
    def pairs(items):
        output = {}
        for key, value in items:
            b.require(key not in output, "producer_duplicate_key", field, key)
            output[key] = value
        return output
    def integer(text):
        b.require(len(text.lstrip("-")) <= 16,
                  "producer_json_integer_size", field, "large values use decimal strings")
        b.start("json_small_integer", 4 * len(text) + 1)
        return b.finish("json_small_integer", int(text))
    def reject_number(unused):
        b.fail("producer_json_float", field, "float and nonfinite values refused")
    b.start("utf8_decode", 8)
    text = b.finish("utf8_decode", raw.decode("utf-8", "strict"))
    b.start("json_decode", 8)
    result = json.loads(text, object_pairs_hook=pairs, parse_int=integer,
                        parse_float=reject_number, parse_constant=reject_number)
    b.finish("json_decode", None)
    b.require(type(result) is dict, "producer_document_type", field, "top object")
    b.start("sha256_actual_bytes", 256)
    digest = b.finish("sha256_actual_bytes", hashlib.sha256(raw).hexdigest())
    b.reserve_evidence(len(raw))
    return result, digest


def decode_inputs(task_bytes, dataset_bytes, budget):
    b = require_budget(budget)
    obj, task_sha = load_object(task_bytes, MAX_TASK_BYTES, b, "task")
    keys(obj, TASK_KEYS, b, "task")
    b.require(obj["schema"] == TASK_SCHEMA and obj["kind"] == "FieldSolve" and
              obj["family"] == FAMILY and obj["numeric_profile"] == PROFILE,
              "producer_task_family", "task", "registered direct field solve")
    identifier(obj["operation_id"], b, "operation_id")
    encoder = identifier(obj["encoder_sha256"], b, "encoder_sha256", True)
    data_binding = identifier(obj["dataset_sha256"], b, "dataset_sha256", True)
    dim = small(obj["state_dim"], 1, MAX_DIMENSION, b, "state_dim")
    vocabulary = small(obj["vocabulary_size"], 2, MAX_VOCABULARY, b, "vocabulary_size")
    lim = keys(obj["limits"], ("input_bits", "temporary_bits", "work_units", "document_bytes"), b, "limits")
    limits = Limits(small(lim["input_bits"], 8, MAX_INPUT_BITS, b, "input_bits"),
                    small(lim["temporary_bits"], 512, 65536, b, "temporary_bits"),
                    small(lim["work_units"], 1, 20000000, b, "work_units"),
                    small(lim["document_bytes"], 1024, MAX_DOCUMENT_BYTES, b, "document_bytes"))
    bits = limits.input_bits
    delta, epsilon = rat(obj["delta"], bits, b, "delta"), rat(obj["epsilon"], bits, b, "epsilon")
    b.require(delta.numerator > 0 and epsilon.numerator > 0,
              "producer_positive_contract", "delta/epsilon", "strictly positive")
    physics = keys(obj["physics"], ("ell", "sigma", "T", "nu"), b, "physics")
    physical = tuple(rat(physics[name], bits, b, name) for name in ("ell", "sigma", "T", "nu"))
    b.require(all(value.numerator > 0 for value in physical),
              "producer_physical_positive", "physics", "ell,sigma,T,nu>0")
    p = keys(obj["solver_plan"], PLAN_KEYS, b, "solver_plan")
    plan = Plan(rat(p["tau"], bits, b, "tau"), rat(p["t"], bits, b, "t"),
                small(p["k"], 0, 256, b, "k"), small(p["exp_bits"], 1, 128, b, "exp_bits"),
                small(p["gate_bits"], 1, 128, b, "gate_bits"),
                small(p["readout_bits"], 1, 53, b, "readout_bits"),
                small(p["neumann_order"], 0, 128, b, "neumann_order"))
    data, data_sha = load_object(dataset_bytes, limits.document_bytes, b, "dataset")
    keys(data, ("schema", "encoder_sha256", "state_dim", "vocabulary_size", "examples"), b, "dataset")
    b.require(data_sha == data_binding and data["schema"] == DATA_SCHEMA and
              data["encoder_sha256"] == encoder and type(data["state_dim"]) is int and
              data["state_dim"] == dim and type(data["vocabulary_size"]) is int and
              data["vocabulary_size"] == vocabulary,
              "producer_dataset_binding", "dataset", "actual bytes and fixed encoder/d/V")
    examples = data["examples"]
    b.require(type(examples) is list and 1 <= len(examples) <= MAX_RAW_ROWS,
              "producer_dataset_rows", "examples", "fixed raw row cap")
    rows, seen, total_weight = [], set(), 0
    for i, item in enumerate(examples):
        keys(item, ("id", "x", "label", "weight"), b, "example." + str(i))
        name = identifier(item["id"], b, "example.id")
        b.require(name not in seen, "producer_duplicate_id", "example.id", "unique raw row ID")
        seen.add(name)
        b.require(type(item["x"]) is list and len(item["x"]) == dim,
                  "producer_state_shape", "x", "complete rational vector")
        state = tuple(rat(value, bits, b, "x." + str(i)) for value in item["x"])
        label = small(item["label"], 0, vocabulary - 1, b, "label")
        weight = decimal(item["weight"], bits, b, "weight", True)
        total_weight = b.add(total_weight, weight)
        rows.append(RawRow(name, state, label, weight))
    b.require(total_weight > 0, "producer_zero_total_weight", "dataset", "mean objective undefined")
    return ParsedInput(task_bytes, dataset_bytes, task_sha, data_sha, obj, tuple(rows), encoder,
                       dim, vocabulary, delta, epsilon, physical, plan, limits)


def integer_wire(value, b):
    b.integer(value)
    b.require(abs(value).bit_length() <= MAX_ARTIFACT_BITS,
              "producer_output_integer_bits", "artifact", "bounded decimal conversion")
    b.start("decimal_output", abs(value).bit_length())
    return b.finish("decimal_output", str(value))


def rational_wire(value, b):
    b.require(type(value) is Fraction, "producer_output_rational", "artifact", "exact Fraction")
    return {"n": integer_wire(value.numerator, b), "d": integer_wire(value.denominator, b)}


def encode_canonical(value, cap, budget):
    """Emit bounded ASCII JSON pieces; never allocate an unbounded whole document."""
    b = require_budget(budget)
    b.require(type(cap) is int and 1 <= cap <= MAX_DOCUMENT_BYTES,
              "producer_output_cap", "artifact", "fixed output bytes")
    pieces, used = [], 0
    def emit(text):
        nonlocal used
        b.require(used + len(text) <= cap, "producer_output_bytes", "artifact", "actual encoded cap")
        b.start("json_output_piece", 8)
        pieces.append(text)
        used += len(text)
        b.finish("json_output_piece", None)
    def walk(item, depth):
        b.require(depth <= 24, "producer_output_depth", "artifact", "bounded JSON")
        if item is None or type(item) is bool:
            emit("null" if item is None else "true" if item else "false")
        elif type(item) is str:
            b.require(len(item) <= MAX_DOCUMENT_BYTES, "producer_output_string", "artifact", "bounded")
            emit(json.dumps(item, ensure_ascii=True, separators=(",", ":")))
        elif type(item) is int:
            b.require(abs(item).bit_length() <= 53, "producer_output_small_integer", "artifact", "small JSON")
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
                      "producer_output_keys", "artifact", "string keys")
            emit("{")
            for index, key in enumerate(sorted(item)):
                if index:
                    emit(",")
                emit(json.dumps(key, ensure_ascii=True)); emit(":")
                walk(item[key], depth + 1)
            emit("}")
        else:
            b.fail("producer_output_type", "artifact", "unsupported JSON value")
    walk(value, 0)
    b.start("json_output_join", 8)
    raw = b.finish("json_output_join", "".join(pieces).encode("ascii"))
    b.reserve_evidence(len(raw))
    return raw
