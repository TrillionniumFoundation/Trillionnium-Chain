"""Immutable loaded field and fixed query types; no scientific work at import."""
from dataclasses import dataclass, field
from fractions import Fraction

QUERY_SCHEMA = "hepta.direct-probability-field.query.v1"
RESULT_SCHEMA = "hepta.direct-probability-field.query-result.v1"
PROFILE = "exact-rational-shifted-exp-lr-query-v1"
MAX_QUERY_BYTES, MAX_RESULT_BYTES, RESULT_BITS = 65536, 262144, 8192
CODEC_BITS, CODEC_WORK = 65536, 20000000
_CONTEXT_SEAL = object()


@dataclass(frozen=True, slots=True)
class PreparedField:
    task_bytes: bytes
    dataset_bytes: bytes
    candidate_bytes: bytes
    task_sha256: str
    dataset_sha256: str
    candidate_sha256: str
    encoder_sha256: str
    dimension: int
    vocabulary: int
    delta: Fraction
    states: tuple
    scale: Fraction
    readout_numerators: tuple
    readout_bits: int
    physics: tuple
    _seal: object = field(repr=False, compare=False)


@dataclass(frozen=True, slots=True)
class Query:
    raw_bytes: bytes
    sha256: str
    query_id: str
    inputs: tuple
    exp_bits: int
    gate_bits: int
    input_bits: int
    temporary_bits: int
    work_units: int
    document_bytes: int


def require_prepared(value, budget):
    budget.require(type(value) is PreparedField and value._seal is _CONTEXT_SEAL,
                   "inference_unprepared_context", "context",
                   "prepare accepted original bytes in this trusted Python process")
    return value
