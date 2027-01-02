"""Execute or independently read bounded FieldTasks, without native effect authority.

Contract helpers are re-exported here for existing Python callers. The numerical
reader does not import NumPy/SciPy or call the explicit Gaussian producer adapter.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import struct

from pft_field_contract_v1 import (
    MANIFEST_SCHEMA,
    RESULT_SCHEMA,
    REPORT_SCHEMA,
    FIXED_FAMILY,
    FIXED_SCHEMA,
    FIXED_SOLVER_PROFILE,
    FIXED_EVAL_PROFILE,
    FIXED_INPUT,
    GAUSSIAN_FAMILY,
    GAUSSIAN_SCHEMA,
    GAUSSIAN_PROFILE,
    GAUSSIAN_INPUT,
    GAUSSIAN_READER_PROFILE,
    FEEDBACK_SCHEMA,
    FEEDBACK_FAMILY,
    FEEDBACK_PROFILE,
    FEEDBACK_READER_PROFILE,
    MAX_BYTES,
    MAX_ROWS,
    MAX_PARAMETERS,
    MAX_WORK_TERMS,
    MAX_GAUSSIAN_ROWS,
    MAX_GAUSSIAN_PARAMETERS,
    MAX_GAUSSIAN_WORK_TERMS,
    MAX_GAUSSIAN_BASIS,
    BACKWARD_ERROR_LIMIT,
    GAUSSIAN_ABSOLUTE_TOLERANCE,
    GAUSSIAN_RELATIVE_TOLERANCE,
    GAUSSIAN_STATIONARITY_ABSOLUTE_TOLERANCE,
    GAUSSIAN_STATIONARITY_RELATIVE_TOLERANCE,
    GAUSSIAN_PROTECTION_RANK_TOLERANCE,
    PROTOCOL,
    PROTOCOL_SHA256,
    CONTRACTS,
    require,
    fields,
    sha,
    digest,
    canonical,
    decode,
    integer,
    real,
    matrix,
    fixed_artifact,
    gaussian_artifact,
    feedback_artifact,
    paired_data,
    fixed_problem,
    ValidatedTask,
    validate_task,
    unpack,
    read_bounded,
)
from pft_fixed_numeric_v1 import (
    dot, cholesky, solve_spd, update_equations, field_value, residual_errors,
)
from pft_gaussian_adapter_v1 import load_gaussian_executor, execute_gaussian
from pft_gaussian_scalar_v1 import (
    gaussian_scalar_value, normalized_gaussian, verify_gaussian_update,
    feedback_scalar_value, normalized_feedback, verify_feedback_update,
)

def execute_task(task, parameter_field_module=None, feedback_field_module=None):
    manifest, payloads = unpack(task)
    kind = manifest["task_kind"]
    if manifest["family"] in (GAUSSIAN_FAMILY, FEEDBACK_FAMILY):
        value = execute_gaussian(manifest, payloads, parameter_field_module, feedback_field_module)
    elif kind == "FieldSolve":
        require(parameter_field_module is None and feedback_field_module is None, "PFT_FIELD_UNEXPECTED_PRODUCER_MODULE")
        a, b = fixed_problem(payloads["problem"])
        value = dict(schema=FIXED_SCHEMA, family=FIXED_FAMILY, numeric_profile=FIXED_EVAL_PROFILE,
                     weight=solve_spd(a, b))
    elif kind == "FieldUpdate":
        require(parameter_field_module is None and feedback_field_module is None, "PFT_FIELD_UNEXPECTED_PRODUCER_MODULE")
        parent = fixed_artifact(payloads["parent"])
        a, b = update_equations(parent, payloads["pairs"])
        value = dict(schema=FIXED_SCHEMA, family=FIXED_FAMILY, numeric_profile=FIXED_EVAL_PROFILE,
                     weight=solve_spd(a, b))
    else:
        require(parameter_field_module is None and feedback_field_module is None, "PFT_FIELD_UNEXPECTED_PRODUCER_MODULE")
        weight = fixed_artifact(payloads["field"])
        value = {"readout": field_value(weight, matrix(payloads["query"]["x"], columns=len(weight)))}
    return canonical(dict(schema=RESULT_SCHEMA, manifest_sha256=task.expected_manifest_sha256,
                          task_kind=kind, family=manifest["family"], value=value))

def compare_values(observed, expected, *, gaussian):
    if type(expected) is dict:
        fields(observed, set(expected), "PFT_FIELD_RESULT_VALUE_FIELDS")
        return max((compare_values(observed[key], expected[key], gaussian=gaussian) for key in expected), default=0.0)
    if type(expected) is list:
        require(type(observed) is list and len(observed) == len(expected), "PFT_FIELD_RESULT_VALUE_SHAPE")
        return max((compare_values(a, b, gaussian=gaussian) for a, b in zip(observed, expected)), default=0.0)
    left, right = real(observed, normal=not gaussian), real(expected, normal=not gaussian)
    if not gaussian:
        require(struct.pack("<d", left) == struct.pack("<d", right), "PFT_FIELD_RESULT_VALUE_BITS")
        return 0.0
    difference = abs(left - right)
    require(difference <= GAUSSIAN_ABSOLUTE_TOLERANCE + GAUSSIAN_RELATIVE_TOLERANCE * max(abs(left), abs(right)),
            "PFT_FIELD_GAUSSIAN_POINT_MISMATCH")
    return difference

def verify_result(task, result_raw):
    manifest, payloads = unpack(task)
    result = decode(result_raw)
    fields(result, {"schema", "manifest_sha256", "task_kind", "family", "value"})
    require(result["schema"] == RESULT_SCHEMA and result["manifest_sha256"] == task.expected_manifest_sha256
            and result["task_kind"] == manifest["task_kind"] and result["family"] == manifest["family"],
            "PFT_FIELD_RESULT_BINDING")
    kind, family = manifest["task_kind"], manifest["family"]
    metrics = {}
    if family == FIXED_FAMILY:
        if kind == "FieldEvaluate":
            weight = fixed_artifact(payloads["field"])
            rows = matrix(payloads["query"]["x"], columns=len(weight))
            compare_values(result["value"], {"readout": field_value(weight, rows)}, gaussian=False)
            scope, verifier = "exact-profile-readout-of-supplied-expanded-features", FIXED_EVAL_PROFILE
        else:
            a, b = (fixed_problem(payloads["problem"]) if kind == "FieldSolve" else
                    update_equations(fixed_artifact(payloads["parent"]), payloads["pairs"]))
            cholesky(a)
            weight = fixed_artifact(result["value"])
            require(len(weight) == len(a) and len(weight[0]) == len(b[0]), "PFT_FIELD_RESULT_FIELD_SHAPE")
            metrics["per_output_scaled_backward_error"] = residual_errors(a, b, weight)
            metrics["backward_error_limit"] = float(BACKWARD_ERROR_LIMIT)
            metrics["positive_definiteness_check"] = "finite-binary64-cholesky-positive-pivots"
            scope, verifier = "numerical-cholesky-and-bounded-normal-equation-consistency", FIXED_SOLVER_PROFILE
    else:
        feedback = family == FEEDBACK_FAMILY
        normalize = normalized_feedback if feedback else normalized_gaussian
        if kind == "FieldEvaluate":
            candidate, observed = payloads["field"], result["value"]
            scope = "closed-form-consistency-at-supplied-points-only"
        else:
            fields(result["value"], {"field", "solver_report", "point_values"}, "PFT_FIELD_GAUSSIAN_RESULT_FIELDS")
            candidate, observed = result["value"]["field"], result["value"]["point_values"]
            report = result["value"]["solver_report"]
            if kind == "FieldSolve":
                require(canonical(normalize(candidate)) == canonical(normalize(payloads["problem"])),
                        "PFT_FIELD_GAUSSIAN_SOLVE_PARAMETERS")
                fields(report, {"solver", "neural_backward_calls", "gradient_optimizer_steps", "model_quality_evaluated"},
                       "PFT_FIELD_GAUSSIAN_SOLVER_REPORT")
                solver_name = "registered-analytic-feedback-field-constructor-v1" if feedback else "registered-analytic-field-constructor-v1"
                require(report["solver"] == solver_name and
                        integer(report["neural_backward_calls"], 0, 0) == 0 and
                        integer(report["gradient_optimizer_steps"], 0, 0) == 0 and
                        report["model_quality_evaluated"] is False, "PFT_FIELD_GAUSSIAN_SOLVER_CLAIM")
                scope = "registered-analytic-field-parameters-and-declared-point-consistency"
            else:
                update_reader = verify_feedback_update if feedback else verify_gaussian_update
                metrics.update(update_reader(payloads["parent"], candidate, payloads["pairs"], report))
                scope = "fixed-basis-ridge-projected-stationarity-protection-and-declared-point-consistency"
            metrics["candidate_artifact_sha256"] = sha(canonical(candidate))
            metrics["producer_solver_report_sha256"] = sha(canonical(report))
        scalar_reader = feedback_scalar_value if feedback else gaussian_scalar_value
        expected = scalar_reader(candidate, payloads["query"],
                                         manifest["output_semantics"] == "full_u_at_t_x")
        metrics["max_absolute_point_difference"] = compare_values(observed, expected, gaussian=True)
        metrics["absolute_tolerance"] = GAUSSIAN_ABSOLUTE_TOLERANCE
        metrics["relative_tolerance"] = GAUSSIAN_RELATIVE_TOLERANCE
        metrics["declared_producer_code_sha256"] = manifest["producer_code_sha256"]
        if feedback:
            metrics["declared_feedback_code_sha256"] = manifest["feedback_code_sha256"]
            scope += "-with-declared-compensated-semantic-feedback"
        verifier = FEEDBACK_READER_PROFILE if feedback else GAUSSIAN_READER_PROFILE
    return dict(schema=REPORT_SCHEMA, protocol_sha256=PROTOCOL_SHA256,
        task_id=manifest["task_id"], task_kind=kind, family=family,
        manifest_sha256=task.expected_manifest_sha256, result_sha256=sha(result_raw),
        scientific_result=dict(status="verified-within-declared-scope", scope=scope,
                               verifier_profile=verifier, metrics=metrics),
        model_improvement=dict(status="not-evaluated"),
        actual_consumer_use=dict(status="not-observed-by-this-verifier"),
        native_payment=dict(status="not-observed-by-this-verifier"),
        reference_service_settlement=dict(status="not-run"),
        additional_consensus_credit=0,
        source_provenance_authenticated=False, producer_execution_authenticated=False,
        native_loader_wire_compatible=False, current_native_adoption_verified=False,
        authorizes_native_adoption=False, authorizes_native_payment=False,
        authorizes_consensus_weight=False, production_activation=False)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("execute", "verify"))
    parser.add_argument("manifest")
    parser.add_argument("expected_manifest_sha256")
    parser.add_argument("--payload", action="append", default=[], metavar="NAME=PATH")
    parser.add_argument("--result", required=True)
    parser.add_argument("--receipt", required=True)
    parser.add_argument("--parameter-field-module", help="explicit pinned Gaussian producer .py; requires NumPy and SciPy")
    parser.add_argument("--feedback-field-module", help="explicit pinned compensated-feedback wrapper .py")
    args = parser.parse_args()
    # Preserve original observations. No receipt or result is overwritten.
    with Path(args.receipt).open("xb") as destination:
        try:
            payloads = {}
            for binding in args.payload:
                name, separator, path = binding.partition("=")
                require(separator and name not in payloads, "PFT_FIELD_CLI_PAYLOAD")
                payloads[name] = read_bounded(path)
            task = validate_task(read_bounded(args.manifest), args.expected_manifest_sha256, payloads)
            if args.mode == "execute":
                result = execute_task(task, args.parameter_field_module, args.feedback_field_module)
                report = verify_result(task, result)
                with Path(args.result).open("xb") as output:
                    output.write(result)
            else:
                require(args.parameter_field_module is None and args.feedback_field_module is None,
                        "PFT_FIELD_VERIFY_HAS_NO_PRODUCER")
                report = verify_result(task, read_bounded(args.result))
            code = 0
        except (ValueError, OSError, OverflowError, ZeroDivisionError) as error:
            message = str(error)
            report = dict(schema=REPORT_SCHEMA, protocol_sha256=PROTOCOL_SHA256, status="refused",
                          error_code=message if re.fullmatch("PFT_FIELD_[A-Z0-9_]+", message) else
                          "PFT_FIELD_INPUT_OR_NUMERIC_EXCEPTION", error_type=type(error).__name__,
                          additional_consensus_credit=0, authorizes_native_adoption=False,
                          authorizes_native_payment=False, authorizes_consensus_weight=False)
            code = 2
        destination.write(canonical(report) + b"\n")
    print(canonical(report).decode())
    return code


if __name__ == "__main__":
    raise SystemExit(main())
