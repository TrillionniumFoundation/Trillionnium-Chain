"""Closed all-time rational query contract with query-bound coupling H."""
from fractions import Fraction
from direct_probability_reader_v1.reader_bytes import (
    decode_object, exact_keys, rational_value, rational_rows,
)
from direct_probability_inference_v1.inference_contract import _small, _identity
from direct_probability_inference_v1.inference_types import require_prepared, MAX_QUERY_BYTES
from heat_gate_origin_v1.origin_rational_exp import qcmp
from .alltime_types import QUERY_SCHEMA, PROFILE, AllTimeQuery

QUERY_KEYS = ("schema", "numeric_profile", "query_id", "task_sha256",
              "dataset_sha256", "candidate_sha256", "encoder_sha256",
              "t", "x", "coupling", "precision", "limits")


def decode_alltime_query(context, raw, budget):
    b = budget
    c = require_prepared(context, b)
    obj, digest = decode_object(raw, MAX_QUERY_BYTES, b, "alltime_query")
    exact_keys(obj, QUERY_KEYS, b, "alltime_query")
    b.require(obj["schema"] == QUERY_SCHEMA and obj["numeric_profile"] == PROFILE,
              "alltime_query_domain", "query", "closed all-time field profile")
    for name in ("task_sha256", "dataset_sha256", "candidate_sha256", "encoder_sha256"):
        value = _identity(obj[name], b, name, True)
        b.require(value == getattr(c, name), "alltime_query_binding", name,
                  "equals unchanged accepted source identity")
    query_id = _identity(obj["query_id"], b, "query_id")
    limits = obj["limits"]
    exact_keys(limits, ("input_bits", "temporary_bits", "work_units", "document_bytes"), b, "limits")
    ranges = {"input_bits": (8, 256), "temporary_bits": (512, 65536),
              "work_units": (1, 20000000), "document_bytes": (1024, 262144)}
    parsed = {name: _small(limits[name], low, high, b, "limits." + name)
              for name, (low, high) in ranges.items()}
    b.require(len(raw) <= parsed["document_bytes"], "alltime_query_bytes", "query", "actual request cap")
    moment = rational_value(obj["t"], parsed["input_bits"], b, "t")
    b.require(qcmp(moment, Fraction(0), b) >= 0 and qcmp(moment, c.physics[2], b) <= 0,
              "alltime_time_range", "t", "exact rational 0 <= t <= saved T")
    inputs = rational_rows([obj["x"]], 1, c.dimension, parsed["input_bits"], b, "x")[0]
    coupling = rational_rows(obj["coupling"], c.dimension, c.vocabulary,
                             parsed["input_bits"], b, "coupling")
    precision = obj["precision"]
    exact_keys(precision, ("exp_bits", "gate_bits"), b, "precision")
    exp_bits = _small(precision["exp_bits"], 1, 128, b, "exp_bits")
    gate_bits = _small(precision["gate_bits"], 1, 128, b, "gate_bits")
    return AllTimeQuery(raw, digest, query_id, moment, inputs, coupling, exp_bits, gate_bits,
                        parsed["input_bits"], parsed["temporary_bits"],
                        parsed["work_units"], parsed["document_bytes"])
