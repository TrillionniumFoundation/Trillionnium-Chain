"""Independent Stage-1 probability work types; no producer or numerical fit imports."""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import re

PROFILE = json.loads(r'''{
  "schema": "trnm.pft.probability-field-task-profile.stage1.v1",
  "manifest_schema": "trnm.pft.probability-field-task-manifest.v1",
  "result_schema": "trnm.pft.probability-field-task-result.v1",
  "readback_schema": "trnm.pft.probability-field-task-readback.v1",
  "family": "gaussian-positive-probability-fixed-basis-v1",
  "artifact_schema": "trnm.pft.gaussian-probability-field.v1",
  "producer_profile": "numpy-binary64-fixed-parent-probability-update-v1",
  "reader_profile": "trnm.pft.scalar-probability-counts-readback.stage1.v1",
  "acceptance_policy": "source-counts-rne-update-query-retention-no-nll-stage1-v1",
  "base_code_sha256": "a05882d54866e318cada0afe3ab0c662af36a8d5eb4707c8f672093ce89d78ad",
  "probability_code_sha256": "b5ca7e5c9374ca30d13074b6492c43d1a3fa5a6354455e2c303e71614daeaa67",
  "producer_blob": "a1b24c83ca29bf317094c6b7c6e59a453e822a13",
  "input_semantics": "identity-euclidean-state-v1",
  "terminal_semantics": "registered-gaussian-heat-quotient-class-readout-at-T-v1",
  "update_objective": "raw-weight-fixed-parent-responsibility-ce-kl-retention-v1",
  "evaluate_objective": "evaluate-immutable-probability-field-v1",
  "max_payload_bytes": 2097152,
  "max_total_payload_bytes": 8388608,
  "max_result_bytes": 2097152,
  "max_manifest_bytes": 65536,
  "max_json_depth": 24,
  "max_json_nodes": 131072,
  "max_training_rows": 256,
  "max_basis_count": 64,
  "max_state_dimension": 32,
  "max_classes": 32,
  "max_shards": 16,
  "max_query_rows": 32,
  "max_parameters": 8192,
  "max_array_elements": 4194304,
  "max_work_terms": 16777216,
  "max_integer_bits": 8192,
  "reference_dyadic_bits": 128,
  "max_required_floor_bits": 256,
  "count_normalized_absolute_tolerance": 1e-12,
  "count_normalized_relative_tolerance": 1e-10,
  "count_normalized_l1_tolerance": 1e-08,
  "coefficient_envelope_max_width": 1e-08,
  "simplex_absolute_tolerance": 1e-12,
  "point_absolute_tolerance": 1e-11,
  "point_relative_tolerance": 1e-10,
  "source_count_scope": "exact-given-scalar-binary64-gates-outward-normalized-counts",
  "update_rounding_scope": "saved-producer-counts-and-validated-row-total-reduction-envelope",
  "strict_log_nll_gate_implemented": false,
  "ideal_gaussian_exp_interval_proof": false,
  "additional_consensus_credit": 0,
  "production_activation": false,
  "native_loader_wire_compatible": false,
  "authorizes_native_payment": false,
  "authorizes_native_adoption": false,
  "authorizes_consensus_weight": false,
  "max_reference_checkpoints": 2000000,
  "reference_budget_unit": "bounded arithmetic checkpoints; not FLOPs or billable work"
}''')
PROFILE_SHA256 = "cf0db65a20ffa463004467eeb05cb6df665b51471e6de48e276f53e806647d1c"
BASE_SCHEMA = "hepta.gaussian-decoupling-field.v1"
BASE_FAMILY = "gaussian-mixture-analytic-fbsde-v1"
BASE_PROFILE = "numpy-binary64-logsumexp-v1"
PRODUCER_SCHEMA = "hepta.gaussian-probability-field-update.v1"
DATA_SCHEMA = "trnm.pft.probability-rows.v1"
PARTITION_SCHEMA = "trnm.pft.probability-partition.v1"
QUERY_SCHEMA = "trnm.pft.probability-query.v1"
OUTPUTS = {"raw_probability_u_at_t_x", "raw_probability_u_and_z_at_t_x"}


class ContractError(ValueError):
    def __init__(self, code, details=None):
        super().__init__(code)
        self.code, self.details = code, details or {}


class BudgetError(ContractError):
    pass


def require(ok, code, details=None, budget=False):
    if not ok:
        raise (BudgetError if budget else ContractError)(code, details)


def fields(value, names, code="FIELDS"):
    require(type(value) is dict and set(value) == set(names), code)


def sha(raw):
    require(type(raw) is bytes, "BYTES_REQUIRED")
    return hashlib.sha256(raw).hexdigest()


def digest(value):
    require(type(value) is str and re.fullmatch("[0-9a-f]{64}", value), "DIGEST")
    return value


def canonical(value):
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    except (TypeError, ValueError, OverflowError, RecursionError) as error:
        raise ContractError("JSON_SERIALIZE", {"exception_type": type(error).__name__}) from error


def decode(raw, cap=None):
    cap = PROFILE["max_payload_bytes"] if cap is None else cap
    require(type(raw) is bytes and 0 < len(raw) <= cap, "BYTE_BUDGET", budget=True)

    def unique(pairs):
        result = {}
        for key, item in pairs:
            require(key not in result, "DUPLICATE_JSON_KEY")
            result[key] = item
        return result

    def no_constant(_token):
        raise ContractError("NONFINITE_JSON")

    def number(token):
        value = float(token)
        require(math.isfinite(value), "NONFINITE_JSON")
        mantissa = token.lower().split("e")[0]
        require(value != 0 or not any(ch in mantissa for ch in "123456789"), "JSON_LITERAL_UNDERFLOW")
        return value

    def small_int(token):
        require(len(token) <= 20, "INTEGER_TOKEN_BUDGET", budget=True)
        return int(token)

    try:
        value = json.loads(raw, object_pairs_hook=unique, parse_constant=no_constant,
                           parse_float=number, parse_int=small_int)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as error:
        raise ContractError("INVALID_JSON") from error
    stack, nodes = [(value, 0)], 0
    while stack:
        item, depth = stack.pop()
        nodes += 1
        require(nodes <= PROFILE["max_json_nodes"] and depth <= PROFILE["max_json_depth"],
                "JSON_STRUCTURE_BUDGET", budget=True)
        if type(item) in (list, dict):
            children = item.values() if type(item) is dict else item
            stack.extend((child, depth + 1) for child in children)
    return value


def integer(value, low, high, code="INTEGER_RANGE"):
    require(type(value) is int and low <= value <= high, code)
    return value


def real(value):
    require(type(value) in (int, float), "REAL_TYPE")
    require(type(value) is not int or abs(value) <= 2**53, "INTEGER_PRECISION")
    result = float(value)
    require(math.isfinite(result), "FINITE")
    return result


def identifier(value, maximum=128):
    require(type(value) is str and 1 <= len(value) <= maximum
            and re.fullmatch("[A-Za-z0-9][A-Za-z0-9_.:-]*", value), "IDENTIFIER")
    return value


def vector(value, length, *, nonnegative=False, positive=False):
    require(type(value) is list and len(value) == length, "VECTOR_SHAPE")
    result = [real(x) for x in value]
    require(not nonnegative or all(x >= 0 for x in result), "NONNEGATIVE_VECTOR")
    require(not positive or all(x > 0 for x in result), "POSITIVE_VECTOR")
    return result


def matrix(value, rows=None, columns=None, max_rows=256, max_columns=64):
    require(type(value) is list and 1 <= len(value) <= max_rows, "MATRIX_ROWS")
    require(rows is None or len(value) == rows, "MATRIX_ROWS")
    require(type(value[0]) is list and 1 <= len(value[0]) <= max_columns, "MATRIX_COLUMNS")
    width = len(value[0]) if columns is None else columns
    require(1 <= width <= max_columns, "MATRIX_COLUMNS")
    return [vector(row, width) for row in value]


def rational(value):
    fields(value, {"numerator", "denominator"}, "RATIONAL_FIELDS")
    n, d = value["numerator"], value["denominator"]
    require(type(n) is str and type(d) is str and len(n) <= 79 and len(d) <= 78,
            "RATIONAL_STRING_BUDGET", budget=True)
    require(re.fullmatch("0|-?[1-9][0-9]*", n) and re.fullmatch("[1-9][0-9]*", d), "RATIONAL_FORMAT")
    ni, di = int(n), int(d)
    require(max(abs(ni).bit_length(), di.bit_length()) <= PROFILE["max_required_floor_bits"],
            "RATIONAL_BIT_BUDGET", budget=True)
    answer = Fraction(ni, di)
    require(str(answer.numerator) == n and str(answer.denominator) == d, "RATIONAL_NOT_REDUCED")
    return answer


def rational_record(value):
    require(type(value) is Fraction and max(abs(value.numerator).bit_length(),
            value.denominator.bit_length()) <= PROFILE["max_integer_bits"], "RATIONAL_OUTPUT_BUDGET", budget=True)
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def read_bounded(path, cap=None):
    cap = PROFILE["max_payload_bytes"] if cap is None else cap
    with Path(path).open("rb") as stream:
        raw = stream.read(cap + 1)
    require(0 < len(raw) <= cap, "FILE_BYTE_BUDGET", budget=True)
    return raw


def bounded_output(value):
    raw = canonical(value)
    require(len(raw) <= PROFILE["max_result_bytes"], "RESULT_BYTE_BUDGET", budget=True)
    return raw


@dataclass(frozen=True)
class ValidatedProbabilityTask:
    manifest_raw: bytes
    expected_manifest_sha256: str
    payloads: tuple


def effects():
    return {"model_improvement": "not-evaluated",
            "actual_consumer_use": "not-observed-by-this-verifier",
            "native_payment": "not-observed-by-this-verifier",
            "reference_service_settlement": "not-run",
            "source_provenance_authenticated": False, "producer_execution_authenticated": False,
            "additional_consensus_credit": 0, "native_loader_wire_compatible": False,
            "current_native_adoption_verified": False, "authorizes_native_adoption": False,
            "authorizes_native_payment": False, "authorizes_consensus_weight": False,
            "production_activation": False}
