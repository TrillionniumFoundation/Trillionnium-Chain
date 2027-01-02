"""Sparse-vocabulary v2 wire types; import performs no scientific work."""
from dataclasses import dataclass
from fractions import Fraction

TASK_SCHEMA = "hepta.direct-probability-field.sparse-task.v2"
DATA_SCHEMA = "hepta.direct-probability-field.sparse-dataset.v2"
CANDIDATE_SCHEMA = "hepta.direct-probability-field.sparse-candidate.v2"
VOCAB_SCHEMA = "hepta.direct-probability-field.vocabulary.v2"
QUERY_SCHEMA = "hepta.direct-probability-field.sparse-query.v2"
FAMILY = "fixed-encoder-rbf-sparse-probability-neumann-v2"
PROFILE = "exact-rational-neumann-vocabulary-scaled-grid-v2"
QUERY_PROFILE = "exact-rational-shifted-exp-sparse-query-v2"
GROUP_ORDER = "first-positive-occurrence-exact-rational-v1"
REPRESENTATION = "canonical-derived-rational-log-mass-heat-t0-sparse-support-v2"
MAX_RAW_ROWS, MAX_STATES, MAX_DIMENSION = 128, 16, 8
MAX_VOCABULARY, MAX_ACTIVE = 50304, 32
MAX_INPUT_BITS, MAX_ARTIFACT_BITS = 256, 8192
MAX_TASK_BYTES, MAX_DOCUMENT_BYTES = 65536, 262144
MAX_VOCAB_BYTES = 4194304
CODEC_BITS, CODEC_WORK, VOCAB_CODEC_WORK = 65536, 2000000, 20000000
LOG_TERMS = 32
TASK_KEYS = ("schema", "kind", "family", "numeric_profile", "operation_id",
             "dataset_sha256", "encoder_sha256", "vocabulary_manifest_sha256",
             "state_dim", "vocabulary_size", "delta", "epsilon", "physics",
             "solver_plan", "limits")
PLAN_KEYS = ("tau", "t", "k", "exp_bits", "gate_bits", "readout_scale_bits",
             "neumann_order", "log_terms")
CANDIDATE_KEYS = ("schema", "family", "numeric_profile", "task_sha256",
                  "dataset_sha256", "encoder_sha256", "vocabulary_manifest_sha256",
                  "state_dim", "vocabulary_size", "delta", "epsilon", "physics",
                  "solver_plan", "group_order", "states", "group_weights",
                  "raw_to_group", "scale", "separation_squared", "active_label_ids",
                  "inactive_count", "target_denominator", "active_target_numerators",
                  "inactive_target_numerator", "gate_numerators",
                  "readout_denominator", "inactive_readout_numerator",
                  "active_readout_numerators", "representation")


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
    readout_scale_bits: int
    neumann_order: int
    log_terms: int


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
    vocabulary_bytes: bytes
    task_sha256: str
    dataset_sha256: str
    vocabulary_manifest_sha256: str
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
