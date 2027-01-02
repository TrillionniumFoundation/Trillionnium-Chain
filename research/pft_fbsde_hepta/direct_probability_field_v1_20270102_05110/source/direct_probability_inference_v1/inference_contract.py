"""Closed query wire and actual-byte binding; no caller acceptance claims."""
from direct_probability_reader_v1.reader_bytes import (
    decode_object, exact_keys, rational_value, rational_rows,
)
from .inference_types import (
    QUERY_SCHEMA, PROFILE, MAX_QUERY_BYTES, Query, require_prepared,
)

QUERY_KEYS = ("schema", "numeric_profile", "query_id", "task_sha256",
              "dataset_sha256", "candidate_sha256", "encoder_sha256",
              "t", "x", "precision", "limits")


def _small(value, low, high, b, field):
    b.require(type(value) is int and low <= value <= high,
              "inference_integer_range", field, "closed range, bool refused")
    return value


def _identity(value, b, field, digest=False):
    allowed = "0123456789abcdef" if digest else (
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_.:-")
    low, high = (64, 64) if digest else (1, 64)
    b.require(type(value) is str and low <= len(value) <= high and
              all(ch in allowed for ch in value),
              "inference_identity", field, "canonical bounded ASCII identity")
    return value


def decode_query_bytes(context, raw, budget):
    b = budget
    c = require_prepared(context, b)
    obj, digest = decode_object(raw, MAX_QUERY_BYTES, b, "query")
    exact_keys(obj, QUERY_KEYS, b, "query")
    b.require(obj["schema"] == QUERY_SCHEMA and obj["numeric_profile"] == PROFILE,
              "inference_query_domain", "query", "strict t=0 query profile")
    for name in ("task_sha256", "dataset_sha256", "candidate_sha256", "encoder_sha256"):
        value = _identity(obj[name], b, name, True)
        b.require(value == getattr(c, name), "inference_query_binding", name,
                  "equals immutable accepted source identity")
    query_id = _identity(obj["query_id"], b, "query_id")
    limits = obj["limits"]
    exact_keys(limits, ("input_bits", "temporary_bits", "work_units", "document_bytes"),
               b, "limits")
    ranges = {"input_bits": (8, 256), "temporary_bits": (512, 65536),
              "work_units": (1, 20000000), "document_bytes": (1024, 262144)}
    parsed = {name: _small(limits[name], low, high, b, "limits." + name)
              for name, (low, high) in ranges.items()}
    b.require(len(raw) <= parsed["document_bytes"], "inference_query_bytes",
              "query", "actual request also respects declared cap")
    moment = rational_value(obj["t"], parsed["input_bits"], b, "t")
    b.require(moment.numerator == 0, "inference_time_zero", "t", "exact time zero only")
    inputs = rational_rows([obj["x"]], 1, c.dimension, parsed["input_bits"], b, "x")[0]
    precision = obj["precision"]
    exact_keys(precision, ("exp_bits", "gate_bits"), b, "precision")
    exp_bits = _small(precision["exp_bits"], 1, 128, b, "exp_bits")
    gate_bits = _small(precision["gate_bits"], 1, 128, b, "gate_bits")
    return Query(raw, digest, query_id, inputs, exp_bits, gate_bits,
                 parsed["input_bits"], parsed["temporary_bits"],
                 parsed["work_units"], parsed["document_bytes"])
