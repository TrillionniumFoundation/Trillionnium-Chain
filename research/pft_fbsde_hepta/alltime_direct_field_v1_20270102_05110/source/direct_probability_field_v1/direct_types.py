"""Fixed direct-probability contract types; no scientific work at import."""
from dataclasses import dataclass
from fractions import Fraction

DATA_SCHEMA = "hepta.direct-probability-field.dataset.v1"
TASK_SCHEMA = "hepta.direct-probability-field.solve-task.v1"
CANDIDATE_SCHEMA = "hepta.direct-probability-field.candidate.v1"
FAMILY = "fixed-encoder-rbf-probability-neumann-v1"
PROFILE = "exact-rational-neumann-dyadic-v1"
GROUP_ORDER = "first-positive-occurrence-exact-rational-v1"
REPRESENTATION = "canonical-derived-rational-log-mass-heat-t0-v1"
MAX_RAW_ROWS, MAX_STATES, MAX_DIMENSION, MAX_VOCABULARY = 128, 16, 8, 32
MAX_INPUT_BITS, MAX_ARTIFACT_BITS = 256, 8192
MAX_TASK_BYTES, MAX_DOCUMENT_BYTES = 65536, 262144
CODEC_BITS, CODEC_WORK = 65536, 2000000


@dataclass(frozen=True)
class RawRow:
    example_id: str
    inputs: tuple
    label: int
    weight: int


@dataclass(frozen=True)
class Plan:
    tau: Fraction
    tolerance: Fraction
    separation_k: int
    exp_bits: int
    gate_bits: int
    readout_bits: int
    neumann_order: int


@dataclass(frozen=True)
class Limits:
    input_bits: int
    temporary_bits: int
    work_units: int
    document_bytes: int


@dataclass(frozen=True)
class ParsedInput:
    task_bytes: bytes
    dataset_bytes: bytes
    task_sha256: str
    dataset_sha256: str
    task_wire: dict
    rows: tuple
    encoder_sha256: str
    state_dim: int
    vocabulary_size: int
    delta: Fraction
    epsilon: Fraction
    physics: tuple
    plan: Plan
    limits: Limits
