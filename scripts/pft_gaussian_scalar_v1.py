"""Independent scalar Gaussian field and constrained-readout checks. No producer imports."""
import math

from pft_field_contract_v1 import (
    GAUSSIAN_ABSOLUTE_TOLERANCE, GAUSSIAN_RELATIVE_TOLERANCE,
    GAUSSIAN_PROTECTION_RANK_TOLERANCE, GAUSSIAN_STATIONARITY_ABSOLUTE_TOLERANCE,
    GAUSSIAN_STATIONARITY_RELATIVE_TOLERANCE, MAX_GAUSSIAN_ROWS, MAX_GAUSSIAN_BASIS,
    canonical, feedback_artifact, fields, gaussian_artifact, integer, matrix, paired_data, real, require,
)

def gaussian_scalar_state(field, t, rows):
    """Normalized heat features from scalar math, independent of the producer."""
    centers, masses, readout = gaussian_artifact(field)
    d, m, k = len(centers[0]), len(readout[0]), len(centers)
    rows = matrix(rows, columns=d, normal=False, max_rows=MAX_GAUSSIAN_ROWS)
    t = real(t, normal=False)
    require(0 <= t <= field["T"], "PFT_FIELD_QUERY_TIME")
    width = real(field["ell2"] + field["sigma"]**2 * (field["T"] - t), normal=False)
    twice_width = real(2 * width, normal=False)
    logs = [math.log(mass) if mass > 0 else -math.inf for mass in masses]
    maximum = max(logs)
    normalizer = maximum + math.log(math.fsum(math.exp(value - maximum) for value in logs))
    states = []
    for x in rows:
        logits = []
        for j in range(k):
            distance = real(math.fsum((x[i] - centers[j][i])**2 for i in range(d)), normal=False)
            logits.append(logs[j] - normalizer - distance / twice_width)
        require(all(math.isfinite(value) for value, mass in zip(logits, masses) if mass > 0),
                "PFT_FIELD_GAUSSIAN_RANGE")
        maximum = max(logits)
        log_partition = maximum + math.log(math.fsum(math.exp(value - maximum) for value in logits))
        probabilities = [math.exp(value - log_partition) for value in logits]
        require(abs(math.fsum(probabilities) - 1.0) <= GAUSSIAN_RELATIVE_TOLERANCE,
                "PFT_FIELD_GAUSSIAN_NORMALIZATION")
        states.append((x, probabilities, log_partition))
    return width, states

def gaussian_scalar_value(field, query, full):
    """Independent stdlib closed-form point reader; never imports the producer."""
    centers, masses, readout = gaussian_artifact(field)
    d, m, k = len(centers[0]), len(readout[0]), len(centers)
    ell2, sigma, nu = field["ell2"], field["sigma"], field["nu"]
    lam = sigma * sigma / nu
    width, states = gaussian_scalar_state(field, query["t"], query["x"])
    result = {"semantic_u": []}
    if full:
        result.update({key: [] for key in ("potential", "control_u", "drift", "control_z", "semantic_z")})
    for x, p, log_partition in states:
        mean_c = [math.fsum(p[j] * centers[j][i] for j in range(k)) for i in range(d)]
        mean_r = [math.fsum(p[j] * readout[j][o] for j in range(k)) for o in range(m)]
        result["semantic_u"].append(mean_r)
        if full:
            control = [lam / width * (x[i] - mean_c[i]) for i in range(d)]
            covariance = [[math.fsum(p[j] * (centers[j][i] - mean_c[i]) *
                                      (centers[j][h] - mean_c[h]) for j in range(k))
                           for h in range(d)] for i in range(d)]
            cross = [[math.fsum(p[j] * (readout[j][o] - mean_r[o]) *
                                (centers[j][i] - mean_c[i]) for j in range(k))
                      for i in range(d)] for o in range(m)]
            result["potential"].append(-lam * (d / 2 * (math.log(ell2) - math.log(width)) + log_partition))
            result["control_u"].append(control)
            result["drift"].append([-nu * value for value in control])
            result["control_z"].append([[sigma * lam * ((1.0 if i == h else 0.0) / width
                                         - covariance[i][h] / (width * width)) for h in range(d)] for i in range(d)])
            result["semantic_z"].append([[sigma / width * cross[o][i] for i in range(d)] for o in range(m)])
    return result

def normalized_gaussian(field):
    centers, masses, readout = gaussian_artifact(field)
    result = dict(field, centers=centers, masses=masses, readout=readout)
    for key in ("ell2", "sigma", "nu", "T"):
        result[key] = real(result[key], normal=False)
    return result


def normalized_feedback(field):
    base, feedback = feedback_artifact(field)
    return dict(field, base_field=normalized_gaussian(base), feedback_matrix=feedback)


def feedback_scalar_value(field, query, full):
    base, feedback = feedback_artifact(field)
    values = gaussian_scalar_value(base, query, full)
    if not full:
        return values
    values["base_potential"] = values.pop("potential")
    d, m = len(feedback), len(feedback[0])
    drivers = []
    for row in range(len(values["semantic_u"])):
        semantic = values["semantic_u"][row]
        force = [real(math.fsum(feedback[i][o] * semantic[o] for o in range(m)), normal=False) for i in range(d)]
        values["drift"][row] = [real(values["drift"][row][i] + force[i], normal=False) for i in range(d)]
        z = values["control_z"][row] + values["semantic_z"][row]
        drivers.append([real(-math.fsum(z[q][i] * force[i] for i in range(d)) / base["sigma"], normal=False)
                        for q in range(d + m)])
    values["driver"] = drivers
    return values


def verify_feedback_update(parent, candidate, pairs, solver_report):
    before, after = normalized_feedback(parent), normalized_feedback(candidate)
    require(canonical(before["feedback_matrix"]) == canonical(after["feedback_matrix"]),
            "PFT_FIELD_FEEDBACK_MATRIX_CHANGED")
    metrics = verify_gaussian_update(before["base_field"], after["base_field"], pairs, solver_report)
    metrics["feedback_matrix_unchanged"] = True
    return metrics

def orthogonal_anchor_rows(rows, columns):
    """Twice-reorthogonalized scalar row basis, with explicit rank ambiguity refusal."""
    basis = []
    threshold = GAUSSIAN_PROTECTION_RANK_TOLERANCE
    for row in rows:
        remainder = list(row)
        for _pass in range(2):
            for vector in basis:
                coefficient = math.fsum(a * b for a, b in zip(remainder, vector))
                remainder = [a - coefficient * b for a, b in zip(remainder, vector)]
        norm = math.sqrt(math.fsum(x * x for x in remainder))
        require(not threshold / 10 <= norm <= threshold * 10,
                "PFT_FIELD_GAUSSIAN_PROTECTION_RANK_AMBIGUOUS")
        if norm > threshold:
            basis.append([x / norm for x in remainder])
    require(len(basis) <= columns, "PFT_FIELD_GAUSSIAN_PROTECTION_RANK")
    return basis

def verify_gaussian_update(parent, candidate, pairs, solver_report):
    before, after = normalized_gaussian(parent), normalized_gaussian(candidate)
    old_readout, new_readout = before.pop("readout"), after.pop("readout")
    require(canonical(before) == canonical(after), "PFT_FIELD_GAUSSIAN_FIXED_BASIS_CHANGED")
    k, m = len(old_readout), len(old_readout[0])
    require(len(new_readout) == k and len(new_readout[0]) == m, "PFT_FIELD_GAUSSIAN_READOUT_SHAPE")
    x, y, ridge = paired_data(pairs, len(parent["centers"][0]), m, gaussian=True)
    _width, states = gaussian_scalar_state(parent, 0.0, x)
    phi = [p for _x, p, _partition in states]
    weights = [1.0] * len(x) if pairs["sample_weights"] is None else pairs["sample_weights"]
    total = math.fsum(weights)
    alpha = [weight / total for weight in weights]
    delta = [[new_readout[j][o] - old_readout[j][o] for o in range(m)] for j in range(k)]
    residual = [[math.fsum(phi[i][j] * new_readout[j][o] for j in range(k)) - y[i][o]
                 for o in range(m)] for i in range(len(x))]
    gradient = [[math.fsum(alpha[i] * phi[i][j] * residual[i][o] for i in range(len(x)))
                 + ridge * delta[j][o] for o in range(m)] for j in range(k)]
    for values in (delta, residual, gradient):
        for row in values:
            for value in row:
                real(value, normal=False)
    data_scale = max(math.fsum(abs(alpha[i] * phi[i][j] * residual[i][o]) for i in range(len(x)))
                     for j in range(k) for o in range(m))
    ridge_scale = ridge * max(abs(value) for row in delta for value in row)
    anchor_rows = []
    if pairs["protected_x"] is not None:
        _width, protected = gaussian_scalar_state(parent, 0.0, pairs["protected_x"])
        anchor_rows = [p for _x, p, _partition in protected]
    basis = orthogonal_anchor_rows(anchor_rows, k)
    protected_error, protected_scale = 0.0, 0.0
    for row in anchor_rows:
        for o in range(m):
            change = abs(math.fsum(row[j] * delta[j][o] for j in range(k)))
            previous = abs(math.fsum(row[j] * old_readout[j][o] for j in range(k)))
            current = abs(math.fsum(row[j] * new_readout[j][o] for j in range(k)))
            protected_error = max(protected_error, change)
            protected_scale = max(protected_scale, previous, current)
    require(protected_error <= GAUSSIAN_ABSOLUTE_TOLERANCE +
            GAUSSIAN_RELATIVE_TOLERANCE * protected_scale, "PFT_FIELD_GAUSSIAN_PROTECTION_FAILED")
    projected_error = 0.0
    for o in range(m):
        vector = [gradient[j][o] for j in range(k)]
        for direction in basis:
            coefficient = math.fsum(a * b for a, b in zip(vector, direction))
            vector = [a - coefficient * b for a, b in zip(vector, direction)]
        projected_error = max(projected_error, max(map(abs, vector)))
    stationarity_scale = real(data_scale + ridge_scale, normal=False)
    require(projected_error <= GAUSSIAN_STATIONARITY_ABSOLUTE_TOLERANCE +
            GAUSSIAN_STATIONARITY_RELATIVE_TOLERANCE * stationarity_scale,
            "PFT_FIELD_GAUSSIAN_STATIONARITY_FAILED")
    names = {"solver", "training_rows", "basis_count", "outputs", "ridge", "protected_rank",
             "protection_rank_tolerance", "free_basis_dimension", "reduced_stationarity_l2",
             "protected_semantic_max_abs_change", "weighted_data_half_mse", "readout_change_l2",
             "regularized_objective", "neural_backward_calls", "gradient_optimizer_steps", "model_quality_evaluated"}
    fields(solver_report, names, "PFT_FIELD_GAUSSIAN_SOLVER_REPORT")
    require(solver_report["solver"] == "weighted-ridge-svd-in-protection-nullspace-v1"
            and integer(solver_report["training_rows"], 1, MAX_GAUSSIAN_ROWS) == len(x)
            and integer(solver_report["basis_count"], 1, MAX_GAUSSIAN_BASIS) == k
            and integer(solver_report["outputs"], 1, 32) == m
            and real(solver_report["ridge"], normal=False) == ridge
            and integer(solver_report["protected_rank"], 0, k) == len(basis)
            and integer(solver_report["free_basis_dimension"], 0, k) == k - len(basis),
            "PFT_FIELD_GAUSSIAN_SOLVER_BINDING")
    for key in ("protection_rank_tolerance", "reduced_stationarity_l2", "protected_semantic_max_abs_change",
                "weighted_data_half_mse", "readout_change_l2", "regularized_objective"):
        require(real(solver_report[key], normal=False) >= 0, "PFT_FIELD_GAUSSIAN_SOLVER_REPORT")
    require(integer(solver_report["neural_backward_calls"], 0, 0) == 0 and
            integer(solver_report["gradient_optimizer_steps"], 0, 0) == 0 and
            solver_report["model_quality_evaluated"] is False, "PFT_FIELD_GAUSSIAN_SOLVER_CLAIM")
    return dict(independent_projected_stationarity_max_abs=projected_error,
                stationarity_scale=stationarity_scale,
                stationarity_absolute_tolerance=GAUSSIAN_STATIONARITY_ABSOLUTE_TOLERANCE,
                stationarity_relative_tolerance=GAUSSIAN_STATIONARITY_RELATIVE_TOLERANCE,
                independent_protected_semantic_max_abs_change=protected_error,
                independent_protection_rank=len(basis),
                independent_rank_tolerance=GAUSSIAN_PROTECTION_RANK_TOLERANCE)
