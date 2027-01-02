"""Separate time query and kernel views; loaded v1 identity stays intact."""
from dataclasses import dataclass
from fractions import Fraction

QUERY_SCHEMA = "hepta.direct-probability-field.alltime-query.v1"
RESULT_SCHEMA = "hepta.direct-probability-field.alltime-query-result.v1"
PROFILE = "exact-rational-alltime-field-coupling-query-v1"


@dataclass(frozen=True, slots=True)
class AllTimeQuery:
    raw_bytes: bytes
    sha256: str
    query_id: str
    moment: Fraction
    inputs: tuple
    coupling: tuple
    exp_bits: int
    gate_bits: int
    input_bits: int
    temporary_bits: int
    work_units: int
    document_bytes: int


@dataclass(frozen=True, slots=True)
class KernelGeometry:
    """Derived kernel coordinates, not a PreparedField or source identity."""
    states: tuple
    scale: Fraction


@dataclass(frozen=True, slots=True)
class ShiftedQuery:
    inputs: tuple
    exp_bits: int
    gate_bits: int
