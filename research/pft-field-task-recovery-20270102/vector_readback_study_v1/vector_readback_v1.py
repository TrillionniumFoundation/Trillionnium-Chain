"""Research-only NumPy readback; no producer or scalar-numerics imports.

The frozen scalar contract remains authoritative. SVD row-rank admission is a
separate research profile, not an assertion of scalar MGS acceptance equivalence.
"""

import numpy as np

from pft_field_contract_v1 import (
    FEEDBACK_FAMILY, GAUSSIAN_FAMILY, GAUSSIAN_ABSOLUTE_TOLERANCE,
    GAUSSIAN_RELATIVE_TOLERANCE, GAUSSIAN_PROTECTION_RANK_TOLERANCE,
    GAUSSIAN_STATIONARITY_ABSOLUTE_TOLERANCE,
    GAUSSIAN_STATIONARITY_RELATIVE_TOLERANCE, MAX_GAUSSIAN_BASIS,
    MAX_GAUSSIAN_ROWS, PROTOCOL_SHA256, RESULT_SCHEMA, canonical, decode,
    feedback_artifact, fields, gaussian_artifact, integer, matrix, paired_data,
    real, require, sha, unpack,
)

RESEARCH_SCHEMA = "trnm.pft.research-numpy-readback.v1"
RESEARCH_PROFILE = "trnm.pft.research.numpy-reference-center-readback.v1"
RANK_PROFILE = "numpy-svd-absolute-1e-12-with-factor-ten-ambiguity-refusal-v1"


def _finite(value):
    require(bool(np.all(np.isfinite(value))), "PFT_VECTOR_NUMERIC_RANGE")
    return value


def _base_normalized(field):
    centers, masses, readout = gaussian_artifact(field)
    normalized = dict(field, centers=centers, masses=masses, readout=readout)
    for key in ("ell2", "sigma", "nu", "T"):
        normalized[key] = real(field[key], normal=False)
    return normalized


def _normalized(field, feedback):
    if not feedback:
        return _base_normalized(field)
    base, feedback_matrix = feedback_artifact(field)
    return dict(field, base_field=_base_normalized(base), feedback_matrix=feedback_matrix)


def _state(field, t, rows, accounting, purpose):
    """Reference-center logits; no direct squared x-to-every-center distances."""
    centers, masses, readout = gaussian_artifact(field)
    x = np.asarray(matrix(rows, columns=len(centers[0]), normal=False,
                          max_rows=MAX_GAUSSIAN_ROWS), dtype=np.float64)
    c = np.asarray(centers, dtype=np.float64)
    b = np.asarray(readout, dtype=np.float64)
    mass = np.asarray(masses, dtype=np.float64)
    time = real(t, normal=False)
    require(0 <= time <= field["T"], "PFT_FIELD_QUERY_TIME")
    width = real(field["ell2"] + field["sigma"]**2 * (field["T"] - time), normal=False)
    require(width > 0, "PFT_VECTOR_NUMERIC_RANGE")
    active = mass > 0
    log_mass = np.full(mass.shape, -np.inf, dtype=np.float64)
    log_mass[active] = np.log(mass[active])
    mass_max = np.max(log_mass)
    log_mass -= mass_max + np.log(np.sum(np.exp(log_mass - mass_max)))
    reference = c[int(np.argmax(mass))]
    displacement = _finite(c - reference)
    query_offset = _finite(x - reference)
    relative = _finite((query_offset @ displacement.T -
                        0.5 * np.sum(displacement * displacement, axis=1)) / width)
    logits = relative + log_mass
    _finite(logits[:, active])
    maximum = np.max(logits, axis=1, keepdims=True)
    exponential = np.exp(logits - maximum)
    total = _finite(np.sum(exponential, axis=1, keepdims=True))
    require(bool(np.all(total > 0)), "PFT_VECTOR_NUMERIC_RANGE")
    posterior = _finite(exponential / total)
    require(bool(np.all(np.abs(np.sum(posterior, axis=1) - 1.0) <=
                        GAUSSIAN_RELATIVE_TOLERANCE)), "PFT_FIELD_GAUSSIAN_NORMALIZATION")
    log_partition = _finite(maximum[:, 0] + np.log(total[:, 0]) -
                            0.5 * np.sum(query_offset * query_offset, axis=1) / width)
    accounting["posterior_evaluations"].append(dict(purpose=purpose, rows=len(x),
        basis_count=len(c), state_dimension=c.shape[1], output_dimension=b.shape[1]))
    return width, x, c, b, posterior, log_partition


def _point_values(field, query, full, feedback, accounting):
    base, h = feedback_artifact(field) if feedback else (field, None)
    width, x, c, b, p, log_partition = _state(base, query["t"], query["x"], accounting, "query")
    semantic = _finite(p @ b)
    values = {"semantic_u": semantic}
    if not full:
        return values
    sigma, nu = base["sigma"], base["nu"]
    lam = sigma * sigma / nu
    mean_c = _finite(p @ c)
    centered_c = _finite(c[None, :, :] - mean_c[:, None, :])
    centered_b = _finite(b[None, :, :] - semantic[:, None, :])
    covariance = _finite(np.matmul((p[:, :, None] * centered_c).transpose(0, 2, 1), centered_c))
    cross = _finite(np.matmul((p[:, :, None] * centered_b).transpose(0, 2, 1), centered_c))
    potential = _finite(-lam * (c.shape[1] / 2 *
        (np.log(base["ell2"]) - np.log(width)) + log_partition))
    control = _finite((lam / width) * (x - mean_c))
    control_z = _finite((sigma * lam / width) *
        (np.eye(c.shape[1])[None, :, :] - covariance / width))
    semantic_z = _finite((sigma / width) * cross)
    drift = _finite(-nu * control)
    values.update(potential=potential, control_u=control, drift=drift,
                  control_z=control_z, semantic_z=semantic_z)
    if feedback:
        force = _finite(semantic @ np.asarray(h, dtype=np.float64).T)
        z = np.concatenate((control_z, semantic_z), axis=1)
        values["drift"] = _finite(drift + force)
        values["driver"] = _finite(-np.matmul(z, force[:, :, None])[:, :, 0] / sigma)
        values["base_potential"] = values.pop("potential")
    return values


def _observed_numbers(value, shape):
    if not shape:
        return real(value, normal=False)
    require(type(value) is list and len(value) == shape[0], "PFT_FIELD_RESULT_VALUE_SHAPE")
    return [_observed_numbers(item, shape[1:]) for item in value]


def _compare_points(observed, expected, accounting):
    fields(observed, set(expected), "PFT_FIELD_RESULT_VALUE_FIELDS")
    maximum = 0.0
    for key, reference in expected.items():
        actual = np.asarray(_observed_numbers(observed[key], reference.shape), dtype=np.float64)
        difference = _finite(np.abs(actual - reference))
        bound = GAUSSIAN_ABSOLUTE_TOLERANCE + GAUSSIAN_RELATIVE_TOLERANCE * np.maximum(
            np.abs(actual), np.abs(reference))
        require(bool(np.all(difference <= bound)), "PFT_FIELD_GAUSSIAN_POINT_MISMATCH")
        maximum = max(maximum, float(np.max(difference)))
        accounting["point_scalar_values_compared"] += int(reference.size)
    return maximum


def _update_report(report, rows, basis_count, outputs, ridge, rank):
    names = {"solver", "training_rows", "basis_count", "outputs", "ridge", "protected_rank",
             "protection_rank_tolerance", "free_basis_dimension", "reduced_stationarity_l2",
             "protected_semantic_max_abs_change", "weighted_data_half_mse", "readout_change_l2",
             "regularized_objective", "neural_backward_calls", "gradient_optimizer_steps", "model_quality_evaluated"}
    fields(report, names, "PFT_FIELD_GAUSSIAN_SOLVER_REPORT")
    require(report["solver"] == "weighted-ridge-svd-in-protection-nullspace-v1"
        and integer(report["training_rows"], 1, MAX_GAUSSIAN_ROWS) == rows
        and integer(report["basis_count"], 1, MAX_GAUSSIAN_BASIS) == basis_count
        and integer(report["outputs"], 1, 32) == outputs
        and real(report["ridge"], normal=False) == ridge
        and integer(report["protected_rank"], 0, basis_count) == rank
        and integer(report["free_basis_dimension"], 0, basis_count) == basis_count - rank,
        "PFT_FIELD_GAUSSIAN_SOLVER_BINDING")
    for key in ("protection_rank_tolerance", "reduced_stationarity_l2", "protected_semantic_max_abs_change",
                "weighted_data_half_mse", "readout_change_l2", "regularized_objective"):
        require(real(report[key], normal=False) >= 0, "PFT_FIELD_GAUSSIAN_SOLVER_REPORT")
    require(integer(report["neural_backward_calls"], 0, 0) == 0
        and integer(report["gradient_optimizer_steps"], 0, 0) == 0
        and report["model_quality_evaluated"] is False, "PFT_FIELD_GAUSSIAN_SOLVER_CLAIM")


def _update(parent, candidate, pairs, report, feedback, accounting):
    before, after = _normalized(parent, feedback), _normalized(candidate, feedback)
    if feedback:
        require(canonical(before["feedback_matrix"]) == canonical(after["feedback_matrix"]),
                "PFT_FIELD_FEEDBACK_MATRIX_CHANGED")
        before, after = before["base_field"], after["base_field"]
    old = np.asarray(before.pop("readout"), dtype=np.float64)
    new = np.asarray(after.pop("readout"), dtype=np.float64)
    require(canonical(before) == canonical(after), "PFT_FIELD_GAUSSIAN_FIXED_BASIS_CHANGED")
    require(old.shape == new.shape, "PFT_FIELD_GAUSSIAN_READOUT_SHAPE")
    k, m = old.shape
    base = parent["base_field"] if feedback else parent
    x, y, ridge = paired_data(pairs, len(base["centers"][0]), m, gaussian=True)
    phi = _state(base, 0.0, x, accounting, "training")[4]
    weights = np.ones(len(x)) if pairs["sample_weights"] is None else np.asarray(pairs["sample_weights"], dtype=np.float64)
    alpha = _finite(weights / np.sum(weights))
    delta = _finite(new - old)
    residual = _finite(phi @ new - np.asarray(y, dtype=np.float64))
    gradient = _finite(phi.T @ (alpha[:, None] * residual) + ridge * delta)
    data_scale = float(np.max(_finite(phi.T @ (alpha[:, None] * np.abs(residual)))))
    stationarity_scale = real(data_scale + ridge * float(np.max(np.abs(delta))), normal=False)
    rank, protected_error, protected_scale = 0, 0.0, 0.0
    projected = gradient
    singular_values = []
    if pairs["protected_x"] is not None:
        anchors = _state(base, 0.0, pairs["protected_x"], accounting, "protection")[4]
        protected_error = float(np.max(np.abs(_finite(anchors @ delta))))
        protected_scale = max(float(np.max(np.abs(_finite(anchors @ old)))),
                              float(np.max(np.abs(_finite(anchors @ new)))))
        accounting["svd_calls"] += 1
        _left, singular, right = np.linalg.svd(anchors, full_matrices=False)
        _finite(singular)
        _finite(right)
        threshold = GAUSSIAN_PROTECTION_RANK_TOLERANCE
        require(not bool(np.any((singular >= threshold / 10) & (singular <= threshold * 10))),
                "PFT_VECTOR_SVD_PROTECTION_RANK_AMBIGUOUS")
        rank = int(np.sum(singular > threshold))
        row_space = right[:rank]
        projected = _finite(gradient - row_space.T @ (row_space @ gradient))
        singular_values = singular.tolist()
    require(protected_error <= GAUSSIAN_ABSOLUTE_TOLERANCE +
        GAUSSIAN_RELATIVE_TOLERANCE * protected_scale, "PFT_FIELD_GAUSSIAN_PROTECTION_FAILED")
    projected_error = float(np.max(np.abs(projected)))
    require(projected_error <= GAUSSIAN_STATIONARITY_ABSOLUTE_TOLERANCE +
        GAUSSIAN_STATIONARITY_RELATIVE_TOLERANCE * stationarity_scale,
        "PFT_FIELD_GAUSSIAN_STATIONARITY_FAILED")
    _update_report(report, len(x), k, m, ridge, rank)
    accounting["projected_stationarity_evaluations"] += 1
    metrics = dict(independent_projected_stationarity_max_abs=projected_error,
        stationarity_scale=stationarity_scale,
        stationarity_absolute_tolerance=GAUSSIAN_STATIONARITY_ABSOLUTE_TOLERANCE,
        stationarity_relative_tolerance=GAUSSIAN_STATIONARITY_RELATIVE_TOLERANCE,
        independent_protected_semantic_max_abs_change=protected_error,
        independent_protection_rank=rank, independent_rank_tolerance=GAUSSIAN_PROTECTION_RANK_TOLERANCE,
        protection_singular_values=singular_values, rank_admission_profile=RANK_PROFILE,
        rank_admission_equivalent_to_scalar_mgs=False)
    if feedback:
        metrics["feedback_matrix_unchanged"] = True
    return metrics


def _verify(task, result_raw):
    manifest, payloads = unpack(task)
    require(manifest["family"] in (GAUSSIAN_FAMILY, FEEDBACK_FAMILY), "PFT_VECTOR_FAMILY")
    result = decode(result_raw)
    fields(result, {"schema", "manifest_sha256", "task_kind", "family", "value"})
    require(result["schema"] == RESULT_SCHEMA and result["manifest_sha256"] == task.expected_manifest_sha256
        and result["task_kind"] == manifest["task_kind"] and result["family"] == manifest["family"],
        "PFT_FIELD_RESULT_BINDING")
    kind, family = manifest["task_kind"], manifest["family"]
    feedback = family == FEEDBACK_FAMILY
    accounting = dict(numeric_verification_passes=1, posterior_evaluations=[], svd_calls=0,
        point_scalar_values_compared=0, projected_stationarity_evaluations=0,
        task_bytes_revalidated=True, result_json_decoded=True, receipt_json_serialized=False,
        file_io_included=False, module_import_included=False)
    metrics = {}
    if kind == "FieldEvaluate":
        candidate, observed = payloads["field"], result["value"]
        scope = "closed-form-consistency-at-supplied-points-only"
    else:
        fields(result["value"], {"field", "solver_report", "point_values"}, "PFT_FIELD_GAUSSIAN_RESULT_FIELDS")
        candidate, observed = result["value"]["field"], result["value"]["point_values"]
        report = result["value"]["solver_report"]
        if kind == "FieldSolve":
            require(canonical(_normalized(candidate, feedback)) == canonical(_normalized(payloads["problem"], feedback)),
                    "PFT_FIELD_GAUSSIAN_SOLVE_PARAMETERS")
            fields(report, {"solver", "neural_backward_calls", "gradient_optimizer_steps", "model_quality_evaluated"},
                   "PFT_FIELD_GAUSSIAN_SOLVER_REPORT")
            solver = "registered-analytic-feedback-field-constructor-v1" if feedback else "registered-analytic-field-constructor-v1"
            require(report["solver"] == solver and integer(report["neural_backward_calls"], 0, 0) == 0
                and integer(report["gradient_optimizer_steps"], 0, 0) == 0 and report["model_quality_evaluated"] is False,
                "PFT_FIELD_GAUSSIAN_SOLVER_CLAIM")
            scope = "registered-analytic-field-parameters-and-declared-point-consistency"
        else:
            metrics.update(_update(payloads["parent"], candidate, payloads["pairs"], report, feedback, accounting))
            scope = "fixed-basis-ridge-projected-stationarity-protection-and-declared-point-consistency"
        metrics.update(candidate_artifact_sha256=sha(canonical(candidate)),
                       producer_solver_report_sha256=sha(canonical(report)))
    expected = _point_values(candidate, payloads["query"], manifest["output_semantics"] == "full_u_at_t_x",
                             feedback, accounting)
    metrics.update(max_absolute_point_difference=_compare_points(observed, expected, accounting),
        absolute_tolerance=GAUSSIAN_ABSOLUTE_TOLERANCE, relative_tolerance=GAUSSIAN_RELATIVE_TOLERANCE,
        declared_producer_code_sha256=manifest["producer_code_sha256"])
    if feedback:
        metrics["declared_feedback_code_sha256"] = manifest["feedback_code_sha256"]
        scope += "-with-declared-compensated-semantic-feedback"
    return dict(schema=RESEARCH_SCHEMA, research_only=True, protocol_sha256=PROTOCOL_SHA256,
        task_id=manifest["task_id"], task_kind=kind, family=family,
        manifest_sha256=task.expected_manifest_sha256, result_sha256=sha(result_raw),
        scientific_result=dict(status="verified-within-research-scope", scope=scope,
                               verifier_profile=RESEARCH_PROFILE, metrics=metrics),
        execution_accounting=accounting,
        independence=dict(producer_numerics_imported=False, scalar_numerics_imported=False,
            shared_numerical_backend="numpy-and-linked-numerical-libraries", infrastructure_independent=False),
        model_improvement=dict(status="not-evaluated"),
        actual_consumer_use=dict(status="not-observed-by-this-verifier"),
        native_payment=dict(status="not-observed-by-this-verifier"),
        reference_service_settlement=dict(status="not-run"), additional_consensus_credit=0,
        source_provenance_authenticated=False, producer_execution_authenticated=False,
        native_loader_wire_compatible=False, current_native_adoption_verified=False,
        authorizes_native_adoption=False, authorizes_native_payment=False,
        authorizes_consensus_weight=False, authorizes_hia=False, production_activation=False,
        frozen_scalar_profile_replaced=False)


def verify_result_vector(task, result_raw):
    """Validate bound bytes and independently check Gaussian science, once.

    Result decoding, task revalidation, and numerical checks are inside this
    boundary. Disk reads, module import, and receipt serialization are outside.
    Numerical exceptions are refusals, not alternate successful fallbacks.
    """
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            return _verify(task, result_raw)
    except (FloatingPointError, np.linalg.LinAlgError) as error:
        raise ValueError("PFT_VECTOR_NUMERIC_EXCEPTION") from error
