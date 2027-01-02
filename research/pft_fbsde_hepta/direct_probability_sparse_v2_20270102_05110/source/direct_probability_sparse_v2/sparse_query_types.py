"""Deep immutable sparse t=0 context; no scientific work at import."""
from dataclasses import dataclass, field
from fractions import Fraction
from .sparse_types import CODEC_BITS, CODEC_WORK
_CONTEXT_SEAL = object()
RESULT_SCHEMA = "hepta.direct-probability-field.sparse-query-result.v2"


@dataclass(frozen=True, slots=True)
class PreparedSparseField:
    task_bytes: bytes
    dataset_bytes: bytes
    candidate_bytes: bytes
    task_sha256: str
    dataset_sha256: str
    candidate_sha256: str
    encoder_sha256: str
    vocabulary_manifest_sha256: str
    vocabulary_bytes_length: int
    dimension: int
    vocabulary: int
    delta: Fraction
    beta: Fraction
    active_label_ids: tuple
    inactive_count: int
    states: tuple
    scale: Fraction
    readout_numerators: tuple
    readout_denominator: int
    inactive_readout_numerator: int
    physics: tuple
    _seal: object = field(repr=False, compare=False)


@dataclass(frozen=True, slots=True)
class SparseQuery:
    raw_bytes: bytes
    sha256: str
    query_id: str
    inputs: tuple
    request_kind: str
    token_id: object
    exp_bits: int
    gate_bits: int
    input_bits: int
    temporary_bits: int
    work_units: int
    document_bytes: int


def require_prepared(value, budget):
    budget.require(type(value) is PreparedSparseField and value._seal is _CONTEXT_SEAL,
                   "sparse_query_unprepared", "context",
                   "prepare accepted actual bytes in this trusted process")
    return value
