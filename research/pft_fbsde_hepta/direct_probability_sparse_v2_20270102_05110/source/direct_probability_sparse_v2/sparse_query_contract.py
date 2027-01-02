"""Strict sparse query identity, request and fixed t=0 precision."""
from .sparse_codec import keys, small, identifier, rat, load_object
from .sparse_types import QUERY_SCHEMA, QUERY_PROFILE, MAX_TASK_BYTES
from .sparse_query_types import SparseQuery, require_prepared

QUERY_KEYS = ("schema", "numeric_profile", "query_id", "task_sha256", "dataset_sha256",
              "candidate_sha256", "encoder_sha256", "vocabulary_manifest_sha256",
              "t", "x", "request", "precision", "limits")


def decode_query_bytes(context, raw, budget):
    b = budget
    c = require_prepared(context, b)
    obj, digest = load_object(raw, MAX_TASK_BYTES, b, "query")
    keys(obj, QUERY_KEYS, b, "query")
    b.require(obj["schema"] == QUERY_SCHEMA and obj["numeric_profile"] == QUERY_PROFILE,
              "sparse_query_domain", "query", "registered strict t=0 profile")
    for name in ("task_sha256", "dataset_sha256", "candidate_sha256", "encoder_sha256",
                 "vocabulary_manifest_sha256"):
        value = identifier(obj[name], b, name, True)
        b.require(value == getattr(c, name), "sparse_query_binding", name, "prepared original identity")
    query_id = identifier(obj["query_id"], b, "query_id")
    lim = keys(obj["limits"], ("input_bits", "temporary_bits", "work_units", "document_bytes"), b, "limits")
    ranges = {"input_bits": (8, 256), "temporary_bits": (512, 65536),
              "work_units": (1, 20000000), "document_bytes": (1024, 262144)}
    parsed = {name: small(lim[name], low, high, b, name) for name, (low, high) in ranges.items()}
    b.require(len(raw) <= parsed["document_bytes"], "sparse_query_bytes", "query", "declared request cap")
    moment = rat(obj["t"], parsed["input_bits"], b, "t")
    b.require(moment.numerator == 0, "sparse_query_time", "t", "time zero only")
    b.require(type(obj["x"]) is list and len(obj["x"]) == c.dimension,
              "sparse_query_state", "x", "complete rational vector")
    inputs = tuple(rat(value, parsed["input_bits"], b, "x") for value in obj["x"])
    request = keys(obj["request"], ("kind", "token_id"), b, "request")
    kind = request["kind"]
    b.require(kind in ("token_probability", "active_probabilities", "argmax"),
              "sparse_query_kind", "request", "registered compact request")
    token = request["token_id"]
    if kind == "token_probability":
        small(token, 0, c.vocabulary - 1, b, "token_id")
    else:
        b.require(token is None, "sparse_query_token", "token_id", "null for non-token request")
    precision = keys(obj["precision"], ("exp_bits", "gate_bits"), b, "precision")
    exp_bits = small(precision["exp_bits"], 1, 128, b, "exp_bits")
    gate_bits = small(precision["gate_bits"], 1, 128, b, "gate_bits")
    return SparseQuery(raw, digest, query_id, inputs, kind, token, exp_bits, gate_bits,
                       parsed["input_bits"], parsed["temporary_bits"],
                       parsed["work_units"], parsed["document_bytes"])
