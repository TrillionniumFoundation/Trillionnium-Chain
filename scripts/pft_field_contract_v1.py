"""Strict byte-bound FieldTask discriminants, profiles and bounded payload types."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import re
import sys

MANIFEST_SCHEMA = "trnm.pft.field-task-manifest.v1"

RESULT_SCHEMA = "trnm.pft.field-task-result.v1"

REPORT_SCHEMA = "trnm.pft.field-task-readback.v1"

FIXED_FAMILY = "fixed-head-quadratic-v1"

FIXED_SCHEMA = "trnm.pft.fixed-head-field.v1"

FIXED_SOLVER_PROFILE = "trnm.pft.binary64-cholesky-exact-residual.v1"

FIXED_EVAL_PROFILE = "trnm.pft.binary64-rounded-products-exact-sum-rne.v1"

FIXED_INPUT = "supplied-expanded-features-including-bias-v1"

GAUSSIAN_FAMILY = "gaussian-mixture-analytic-fbsde-v1"

GAUSSIAN_SCHEMA = "hepta.gaussian-decoupling-field.v1"

GAUSSIAN_PROFILE = "numpy-binary64-logsumexp-v1"

GAUSSIAN_INPUT = "identity-euclidean-state-v1"

GAUSSIAN_READER_PROFILE = "trnm.pft.scalar-gaussian-point-readback.v1"
FEEDBACK_FAMILY = "gaussian-analytic-semantic-feedback-fbsde-v1"
FEEDBACK_SCHEMA = "hepta.gaussian-feedback-fbsde.v1"
FEEDBACK_PROFILE = "numpy-binary64-compensated-feedback-v1"
FEEDBACK_READER_PROFILE = "trnm.pft.scalar-gaussian-feedback-point-readback.v1"

MAX_BYTES = 2 * 1024 * 1024

MAX_ROWS = 256

MAX_PARAMETERS = 4096

MAX_WORK_TERMS = 2_000_000

MAX_GAUSSIAN_ROWS = 1024

MAX_GAUSSIAN_PARAMETERS = 32768

MAX_GAUSSIAN_WORK_TERMS = 64_000_000

MAX_GAUSSIAN_BASIS = 256

BACKWARD_ERROR_LIMIT = Fraction(1, 10**10)

GAUSSIAN_ABSOLUTE_TOLERANCE = 1e-11

GAUSSIAN_RELATIVE_TOLERANCE = 1e-10

GAUSSIAN_STATIONARITY_ABSOLUTE_TOLERANCE = 1e-10

GAUSSIAN_STATIONARITY_RELATIVE_TOLERANCE = 1e-9

GAUSSIAN_PROTECTION_RANK_TOLERANCE = 1e-12

PROTOCOL = {
    "schema": "trnm.pft.field-task-profile.v1",
    "manifest_schema": MANIFEST_SCHEMA,
    "result_schema": RESULT_SCHEMA,
    "report_schema": REPORT_SCHEMA,
    "fixed_family": FIXED_FAMILY,
    "fixed_solver_profile": FIXED_SOLVER_PROFILE,
    "fixed_evaluate_profile": FIXED_EVAL_PROFILE,
    "fixed_positive_definiteness_check": "finite-binary64-cholesky-positive-pivots",
    "fixed_residual_limit": float(BACKWARD_ERROR_LIMIT),
    "gaussian_family": GAUSSIAN_FAMILY,
    "gaussian_artifact_schema": GAUSSIAN_SCHEMA,
    "gaussian_producer_profile": GAUSSIAN_PROFILE,
    "gaussian_reader_profile": GAUSSIAN_READER_PROFILE,
    "feedback_family": FEEDBACK_FAMILY,
    "feedback_artifact_schema": FEEDBACK_SCHEMA,
    "feedback_producer_profile": FEEDBACK_PROFILE,
    "feedback_reader_profile": FEEDBACK_READER_PROFILE,
    "feedback_driver": "minus-Z-times-H-times-semantic-u-divided-by-sigma",
    "gaussian_point_absolute_tolerance": GAUSSIAN_ABSOLUTE_TOLERANCE,
    "gaussian_point_relative_tolerance": GAUSSIAN_RELATIVE_TOLERANCE,
    "gaussian_stationarity_absolute_tolerance": GAUSSIAN_STATIONARITY_ABSOLUTE_TOLERANCE,
    "gaussian_stationarity_relative_tolerance": GAUSSIAN_STATIONARITY_RELATIVE_TOLERANCE,
    "gaussian_protection_rank_tolerance": GAUSSIAN_PROTECTION_RANK_TOLERANCE,
    "gaussian_protection_rank_ambiguity_factor": 10,
    "max_payload_bytes": MAX_BYTES,
    "max_result_bytes": MAX_BYTES,
    "result_json_bytes_per_number_bound": 32,
    "result_json_fixed_allowance": 8192,
    "max_rows": MAX_ROWS,
    "max_parameters": MAX_PARAMETERS,
    "max_work_terms": MAX_WORK_TERMS,
    "fixed_max_dimension": 64,
    "gaussian_max_basis_count": MAX_GAUSSIAN_BASIS,
    "gaussian_max_rows": MAX_GAUSSIAN_ROWS,
    "gaussian_max_parameters": MAX_GAUSSIAN_PARAMETERS,
    "gaussian_max_work_terms": MAX_GAUSSIAN_WORK_TERMS,
    "gaussian_max_state_dimension": 32,
    "max_output_dimension": 32,
    "additional_consensus_credit": 0,
    "scope": "application-numerics-no-native-effect-authority",
}

PROTOCOL_SHA256 = "d7c243e310c784dac0a06bc613490580db8e18af41ecc015e6a26a0ab8db81b9"

CONTRACTS = {
    (FIXED_FAMILY, "FieldSolve"): (FIXED_SOLVER_PROFILE, FIXED_INPUT,
        {"linear_readout_at_x"}, {"problem"}, "spd-half-quadratic-v1"),
    (FIXED_FAMILY, "FieldEvaluate"): (FIXED_EVAL_PROFILE, FIXED_INPUT,
        {"linear_readout_at_x"}, {"field", "query"}, "evaluate-immutable-field-v1"),
    (FIXED_FAMILY, "FieldUpdate"): (FIXED_SOLVER_PROFILE, FIXED_INPUT,
        {"linear_readout_at_x"}, {"parent", "pairs"}, "sum-half-squared-ridge-to-parent-v1"),
    (GAUSSIAN_FAMILY, "FieldSolve"): (GAUSSIAN_PROFILE, GAUSSIAN_INPUT,
        {"semantic_u_at_t_x", "full_u_at_t_x"}, {"problem", "query"}, "construct-registered-analytic-field-v1"),
    (GAUSSIAN_FAMILY, "FieldEvaluate"): (GAUSSIAN_PROFILE, GAUSSIAN_INPUT,
        {"semantic_u_at_t_x", "full_u_at_t_x"}, {"field", "query"}, "evaluate-immutable-field-v1"),
    (GAUSSIAN_FAMILY, "FieldUpdate"): (GAUSSIAN_PROFILE, GAUSSIAN_INPUT,
        {"semantic_u_at_t_x", "full_u_at_t_x"}, {"parent", "pairs", "query"},
        "mean-half-squared-ridge-to-parent-readout-v1"),
    (FEEDBACK_FAMILY, "FieldSolve"): (FEEDBACK_PROFILE, GAUSSIAN_INPUT,
        {"semantic_u_at_t_x", "full_u_at_t_x"}, {"problem", "query"}, "construct-registered-feedback-field-v1"),
    (FEEDBACK_FAMILY, "FieldEvaluate"): (FEEDBACK_PROFILE, GAUSSIAN_INPUT,
        {"semantic_u_at_t_x", "full_u_at_t_x"}, {"field", "query"}, "evaluate-immutable-field-v1"),
    (FEEDBACK_FAMILY, "FieldUpdate"): (FEEDBACK_PROFILE, GAUSSIAN_INPUT,
        {"semantic_u_at_t_x", "full_u_at_t_x"}, {"parent", "pairs", "query"},
        "mean-half-squared-ridge-to-parent-readout-with-fixed-feedback-v1"),
}

def require(condition, code):
    if not condition:
        raise ValueError(code)

def fields(value, names, code="PFT_FIELD_FIELDS"):
    require(type(value) is dict and set(value) == set(names), code)

def sha(raw):
    require(type(raw) is bytes, "PFT_FIELD_BYTES")
    return hashlib.sha256(raw).hexdigest()

def digest(value):
    require(type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None,
            "PFT_FIELD_DIGEST")
    return value

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def decode(raw):
    require(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES, "PFT_FIELD_BYTE_BUDGET")

    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "PFT_FIELD_DUPLICATE_JSON_KEY")
            result[key] = value
        return result

    def no_constant(_value):
        raise ValueError("PFT_FIELD_NONFINITE_JSON")

    def finite_float(token):
        value = float(token)
        require(math.isfinite(value), "PFT_FIELD_NONFINITE_JSON")
        mantissa = token.lower().split("e", 1)[0]
        require(value != 0 or not any(digit in mantissa for digit in "123456789"),
                "PFT_FIELD_LITERAL_UNDERFLOW")
        return value

    try:
        return json.loads(raw, object_pairs_hook=unique, parse_constant=no_constant, parse_float=finite_float)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as error:
        raise ValueError("PFT_FIELD_JSON") from error

def integer(value, low, high):
    require(type(value) is int and low <= value <= high, "PFT_FIELD_INTEGER_RANGE")
    return value

def real(value, *, normal=True):
    require(type(value) in (int, float), "PFT_FIELD_REAL_TYPE")
    require(type(value) is not int or abs(value) <= 2**53, "PFT_FIELD_INTEGER_PRECISION")
    result = float(value)
    require(math.isfinite(result), "PFT_FIELD_FINITE")
    require(not normal or result == 0 or abs(result) >= sys.float_info.min,
            "PFT_FIELD_SUBNORMAL")
    return result

def matrix(value, rows=None, columns=None, *, normal=True, max_rows=MAX_ROWS):
    require(type(value) is list and 1 <= len(value) <= max_rows, "PFT_FIELD_MATRIX_ROWS")
    require(rows is None or len(value) == rows, "PFT_FIELD_MATRIX_ROWS")
    require(type(value[0]) is list and value[0], "PFT_FIELD_MATRIX_COLUMNS")
    width = len(value[0]) if columns is None else columns
    require(1 <= width <= 64, "PFT_FIELD_MATRIX_COLUMNS")
    result = []
    for row in value:
        require(type(row) is list and len(row) == width, "PFT_FIELD_MATRIX_COLUMNS")
        result.append([real(x, normal=normal) for x in row])
    return result

def fixed_artifact(value):
    fields(value, {"schema", "family", "numeric_profile", "weight"})
    require((value["schema"], value["family"], value["numeric_profile"]) ==
            (FIXED_SCHEMA, FIXED_FAMILY, FIXED_EVAL_PROFILE), "PFT_FIELD_FIXED_IDENTITY")
    weight = matrix(value["weight"])
    require(len(weight) <= 64 and len(weight[0]) <= 32, "PFT_FIELD_FIXED_DIMENSION")
    return weight

def gaussian_artifact(value):
    fields(value, {"schema", "family", "numeric_profile", "centers", "masses", "readout",
                   "ell2", "sigma", "nu", "T"})
    require((value["schema"], value["family"], value["numeric_profile"]) ==
            (GAUSSIAN_SCHEMA, GAUSSIAN_FAMILY, GAUSSIAN_PROFILE), "PFT_FIELD_GAUSSIAN_IDENTITY")
    centers = matrix(value["centers"], normal=False)
    k, d = len(centers), len(centers[0])
    readout = matrix(value["readout"], k, normal=False)
    require(k <= MAX_GAUSSIAN_BASIS and d <= 32 and len(readout[0]) <= 32, "PFT_FIELD_GAUSSIAN_DIMENSION")
    masses = value["masses"]
    require(type(masses) is list and len(masses) == k, "PFT_FIELD_MASS_SHAPE")
    masses = [real(x, normal=False) for x in masses]
    require(all(x >= 0 for x in masses) and any(x > 0 for x in masses), "PFT_FIELD_MASS_RANGE")
    ell2, sigma, nu, horizon = [real(value[key], normal=False) for key in ("ell2", "sigma", "nu", "T")]
    require(min(ell2, sigma, nu, horizon) > 0, "PFT_FIELD_GAUSSIAN_PARAMETER")
    sigma2 = real(sigma * sigma, normal=False)
    require(sigma2 > 0, "PFT_FIELD_GAUSSIAN_PARAMETER")
    require(real(sigma2 / nu, normal=False) > 0, "PFT_FIELD_GAUSSIAN_PARAMETER")
    real(ell2 + sigma2 * horizon, normal=False)
    return centers, masses, readout


def feedback_artifact(value):
    fields(value, {"schema", "family", "numeric_profile", "base_field", "feedback_matrix"})
    require((value["schema"], value["family"], value["numeric_profile"]) ==
            (FEEDBACK_SCHEMA, FEEDBACK_FAMILY, FEEDBACK_PROFILE), "PFT_FIELD_FEEDBACK_IDENTITY")
    centers, _masses, readout = gaussian_artifact(value["base_field"])
    feedback = matrix(value["feedback_matrix"], len(centers[0]), len(readout[0]), normal=False)
    return value["base_field"], feedback

def paired_data(value, d, m, *, gaussian=False):
    names = {"schema", "source_sha256", "sample_ids", "x", "y", "ridge"}
    if gaussian:
        names |= {"fit_time", "fit_policy", "sample_weights", "protected_x"}
    fields(value, names)
    require(value["schema"] == "trnm.pft.paired-readout-data.v1", "PFT_FIELD_PAIRS_SCHEMA")
    digest(value["source_sha256"])
    row_limit = MAX_GAUSSIAN_ROWS if gaussian else MAX_ROWS
    x = matrix(value["x"], columns=d, normal=not gaussian, max_rows=row_limit)
    y = matrix(value["y"], len(x), m, normal=not gaussian, max_rows=row_limit)
    ids = value["sample_ids"]
    require(type(ids) is list and len(ids) == len(x), "PFT_FIELD_SAMPLE_IDS")
    for sample in ids:
        digest(sample)
    require(len(set(ids)) == len(ids), "PFT_FIELD_DUPLICATE_SAMPLE")
    ridge = real(value["ridge"], normal=not gaussian)
    require(ridge > 0, "PFT_FIELD_RIDGE")
    if gaussian:
        require(real(value["fit_time"], normal=False) == 0
                and value["fit_policy"] == "weighted-ridge-fixed-basis-with-declared-protection-v1",
                "PFT_FIELD_GAUSSIAN_FIT_POLICY")
        weights = value["sample_weights"]
        if weights is not None:
            require(type(weights) is list and len(weights) == len(x), "PFT_FIELD_SAMPLE_WEIGHTS")
            weights = [real(w, normal=False) for w in weights]
            require(all(w >= 0 for w in weights) and any(w > 0 for w in weights), "PFT_FIELD_SAMPLE_WEIGHTS")
            real(math.fsum(weights), normal=False)
        if value["protected_x"] is not None:
            matrix(value["protected_x"], columns=d, normal=False, max_rows=MAX_GAUSSIAN_ROWS)
    return x, y, ridge

def fixed_problem(value):
    fields(value, {"schema", "a", "b"})
    require(value["schema"] == "trnm.pft.spd-quadratic.v1", "PFT_FIELD_PROBLEM_SCHEMA")
    a = matrix(value["a"])
    d = len(a)
    require(d <= 64 and all(len(row) == d for row in a), "PFT_FIELD_QUADRATIC_SHAPE")
    b = matrix(value["b"], d)
    require(len(b[0]) <= 32, "PFT_FIELD_FIXED_DIMENSION")
    return a, b

@dataclass(frozen=True)
class ValidatedTask:
    manifest_raw: bytes
    expected_manifest_sha256: str
    payloads: tuple[tuple[str, bytes], ...]

def validate_task(manifest_raw, expected_manifest_sha256, payloads):
    require(type(manifest_raw) is bytes and 0 < len(manifest_raw) <= MAX_BYTES, "PFT_FIELD_BYTE_BUDGET")
    require(sha(manifest_raw) == digest(expected_manifest_sha256), "PFT_FIELD_MANIFEST_PIN")
    manifest = decode(manifest_raw)
    require(type(manifest) is dict, "PFT_FIELD_FIELDS")
    names = {"schema", "protocol_sha256", "task_id", "task_kind", "family", "numeric_profile", "domain",
             "input_semantics", "output_semantics", "objective", "bindings", "budget"}
    if manifest.get("family") in (GAUSSIAN_FAMILY, FEEDBACK_FAMILY):
        names.add("producer_code_sha256")
    if manifest.get("family") == FEEDBACK_FAMILY:
        names.add("feedback_code_sha256")
    fields(manifest, names)
    require(manifest["schema"] == MANIFEST_SCHEMA, "PFT_FIELD_MANIFEST_SCHEMA")
    require(manifest["protocol_sha256"] == PROTOCOL_SHA256 and sha(canonical(PROTOCOL)) == PROTOCOL_SHA256,
            "PFT_FIELD_FROZEN_PROFILE")
    digest(manifest["task_id"])
    family, kind = manifest["family"], manifest["task_kind"]
    require(type(family) is str and type(kind) is str and (family, kind) in CONTRACTS,
            "PFT_FIELD_TASK_FAMILY")
    profile, input_semantics, outputs, required_payloads, objective = CONTRACTS[family, kind]
    require(manifest["numeric_profile"] == profile and manifest["input_semantics"] == input_semantics
            and type(manifest["output_semantics"]) is str and manifest["output_semantics"] in outputs
            and manifest["objective"] == objective, "PFT_FIELD_CONTRACT_DISCRIMINANT")
    fields(manifest["bindings"], required_payloads)
    fields(payloads, required_payloads)
    parsed = {}
    for key in sorted(required_payloads):
        require(type(payloads[key]) is bytes and 0 < len(payloads[key]) <= MAX_BYTES, "PFT_FIELD_BYTE_BUDGET")
        require(sha(payloads[key]) == digest(manifest["bindings"][key]), "PFT_FIELD_PAYLOAD_PIN")
        parsed[key] = decode(payloads[key])
    budget = manifest["budget"]
    fields(budget, {"max_rows", "max_parameters", "max_work_terms"})
    caps = ((MAX_GAUSSIAN_ROWS, MAX_GAUSSIAN_PARAMETERS, MAX_GAUSSIAN_WORK_TERMS)
            if family in (GAUSSIAN_FAMILY, FEEDBACK_FAMILY) else (MAX_ROWS, MAX_PARAMETERS, MAX_WORK_TERMS))
    limits = tuple(integer(budget[key], 1, cap) for key, cap in
                   zip(("max_rows", "max_parameters", "max_work_terms"), caps))
    if family == FIXED_FAMILY:
        if kind == "FieldSolve":
            a, b = fixed_problem(parsed["problem"])
            d, m, n = len(a), len(b[0]), len(a)
            work = d**3 + 3 * d * d * m
        else:
            weight = fixed_artifact(parsed["field" if kind == "FieldEvaluate" else "parent"])
            d, m = len(weight), len(weight[0])
            if kind == "FieldEvaluate":
                fields(parsed["query"], {"schema", "x"})
                require(parsed["query"]["schema"] == "trnm.pft.fixed-head-query.v1", "PFT_FIELD_QUERY_SCHEMA")
                n = len(matrix(parsed["query"]["x"], columns=d))
                work = n * d * m
            else:
                x, _y, _ridge = paired_data(parsed["pairs"], d, m)
                n = len(x)
                work = n * d * (d + m) + d**3 + 3 * d * d * m
        fields(manifest["domain"], {"state_dimension", "output_dimension"})
        parameters = d * m
        result_numbers = n*m if kind == "FieldEvaluate" else parameters
    else:
        digest(manifest["producer_code_sha256"])
        field = parsed[{"FieldSolve": "problem", "FieldEvaluate": "field", "FieldUpdate": "parent"}[kind]]
        feedback_parameters = 0
        if family == FEEDBACK_FAMILY:
            digest(manifest["feedback_code_sha256"])
            field, feedback = feedback_artifact(field)
            feedback_parameters = len(feedback) * len(feedback[0])
        centers, _masses, readout = gaussian_artifact(field)
        k, d, m = len(centers), len(centers[0]), len(readout[0])
        fields(parsed["query"], {"schema", "t", "x"})
        require(parsed["query"]["schema"] == "trnm.pft.gaussian-query.v1", "PFT_FIELD_QUERY_SCHEMA")
        t = real(parsed["query"]["t"], normal=False)
        require(0 <= t <= field["T"], "PFT_FIELD_QUERY_TIME")
        queries = len(matrix(parsed["query"]["x"], columns=d, normal=False, max_rows=MAX_GAUSSIAN_ROWS))
        n = queries
        query_terms = (d*d + m*d + 4*d + m if manifest["output_semantics"] == "full_u_at_t_x" else 4*d + 2*m)
        work = queries * k * query_terms
        if family == FEEDBACK_FAMILY:
            work += queries * (d*m + (d+m)*d)
        if kind == "FieldUpdate":
            x, _y, _ridge = paired_data(parsed["pairs"], d, m, gaussian=True)
            anchors = parsed["pairs"]["protected_x"]
            anchor_count = len(anchors) if anchors is not None else 0
            n = max(queries, len(x), anchor_count)
            work += len(x) * k * (2*d + k + m) + k**3 + 3*k*k*m
            work += 2*anchor_count*k*d + 4*anchor_count*k*min(anchor_count, k)
        elif kind == "FieldSolve":
            work += k * (d + m + 1)
        fields(manifest["domain"], {"state_dimension", "output_dimension", "time_interval"})
        interval = manifest["domain"]["time_interval"]
        require(type(interval) is list and len(interval) == 2 and
                real(interval[0], normal=False) == 0 and
                real(interval[1], normal=False) == field["T"], "PFT_FIELD_DOMAIN_TIME")
        parameters = k * (d + m + 1) + feedback_parameters
        output_numbers = (1 + 2*d + m + d*d + m*d if manifest["output_semantics"] == "full_u_at_t_x" else m)
        if family == FEEDBACK_FAMILY and manifest["output_semantics"] == "full_u_at_t_x":
            output_numbers += d + m
        result_numbers = queries * output_numbers + (parameters + 32 if kind != "FieldEvaluate" else 0)
    require(integer(manifest["domain"]["state_dimension"], 1, 64) == d and
            integer(manifest["domain"]["output_dimension"], 1, 32) == m, "PFT_FIELD_DOMAIN_SHAPE")
    require(n <= limits[0] and parameters <= limits[1] and work <= limits[2], "PFT_FIELD_WORK_BUDGET")
    require(result_numbers * 32 + 8192 <= MAX_BYTES, "PFT_FIELD_RESULT_BYTE_BUDGET")
    return ValidatedTask(manifest_raw, expected_manifest_sha256,
                         tuple((key, payloads[key]) for key in sorted(payloads)))

def unpack(task):
    require(type(task) is ValidatedTask, "PFT_FIELD_VALIDATED_TASK")
    # Recheck even a hand-constructed dataclass; immutable bytes prevent mutation
    # of a nested caller dictionary after a successful check.
    validate_task(task.manifest_raw, task.expected_manifest_sha256, dict(task.payloads))
    return decode(task.manifest_raw), {name: decode(raw) for name, raw in task.payloads}

def read_bounded(path):
    with Path(path).open("rb") as source:
        raw = source.read(MAX_BYTES + 1)
    require(len(raw) <= MAX_BYTES, "PFT_FIELD_BYTE_BUDGET")
    return raw
