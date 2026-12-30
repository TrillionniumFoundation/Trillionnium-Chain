"""DAVIS-only conservative calibration; seal six policies before new pixels."""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import resource
import time

import numpy as np
import torch

from input_io import R1_RESULT_SHA256, R1_SEAL_SHA256, check_inputs, load_models, sha, write_json
from patch_models import control_prediction
from video_metrics import parameters_digest, windows


QUANTILES = (0.0, 0.1, 0.25, 0.5, 0.75, 0.9)
GUARD_TOLERANCE = 1e-12
PREDICTION_TOLERANCE = 2e-6
BATCH = 8


def motion_statistic(context):
    past = context.double()
    return (past[:, 1:] - past[:, :-1]).square().mean((1, 2, 3, 4))


def metrics(predicted, target, names):
    if predicted.shape != target.shape or not bool(torch.isfinite(predicted).all()):
        raise ValueError("prediction shape or finite-output failure")
    errors = (predicted.double() - target.double()).square().mean((2, 3, 4))
    matrix = errors.numpy().reshape(len(names), 17, 4)
    summary = {"mse": float(matrix.mean()), "per_horizon_mse": matrix.mean((0, 1)).tolist(),
        "capture_mse": {name: float(matrix[i].mean()) for i, name in enumerate(names)},
        "per_capture_horizon_mse": {name: matrix[i].mean(0).tolist() for i, name in enumerate(names)},
        "captures": len(names), "windows": len(predicted)}
    return summary, errors.tolist()


@torch.no_grad()
def full_forecast(model, context):
    began = time.perf_counter()
    rows = [model(context[start:start + BATCH]) for start in range(0, len(context), BATCH)]
    result = torch.cat(rows)
    return result, {"seconds": time.perf_counter() - began, "neural_windows": len(context),
                    "neural_batches": len(rows)}


def condition_mask(motion, threshold):
    return torch.ones(len(motion), dtype=torch.bool) if threshold is None else motion > threshold


def mix_cached(forecast, copy, motion, policy):
    alpha = policy["alpha_float32"]
    if alpha == 0:
        return copy.clone()
    active = condition_mask(motion, policy["threshold"])
    result = copy.clone()
    if alpha == 1:
        result[active] = forecast[active]
    else:
        result[active] = (copy[active] + alpha * (forecast[active] - copy[active])).clamp(0, 1)
    return result


def fit_policy(forecast, copy, target, motion, *, index, kind, threshold, quantile=None, fixed_alpha=None):
    began = time.perf_counter()
    active = condition_mask(motion, threshold)
    residual = (forecast[active].double() - copy[active].double())
    error = (target[active].double() - copy[active].double())
    a = float(residual.square().sum())
    b = float((residual * error).sum())
    optimum = float(np.clip(b / a, 0.0, 1.0)) if a > 0 else 0.0
    alpha = optimum if fixed_alpha is None else float(fixed_alpha)
    applied = float(np.float32(alpha))
    copy_loss = float((copy.double() - target.double()).square().mean())
    return {"candidate_index": index, "kind": kind, "threshold": threshold,
        "training_motion_quantile": quantile, "alpha_float64": alpha, "alpha_float32": applied,
        "training_optimum_for_active_set_float64": optimum,
        "training_fit_active_windows": int(active.sum()),
        "training_neural_active_windows": int(active.sum()) if applied > 0 else 0,
        "training_A_sum_squared_correction": a, "training_B_sum_correction_target": b,
        "real_arithmetic_training_mse_at_alpha64": copy_loss + (alpha * alpha * a - 2 * alpha * b) / target.numel(),
        "fit_seconds": time.perf_counter() - began,
        "model_weights_changed": False}


@torch.no_grad()
def gated_forecast(model, context, policy):
    began = time.perf_counter()
    result = control_prediction("copy_last", context)
    alpha = policy["alpha_float32"]
    gate_began = time.perf_counter()
    if alpha == 0:
        active = torch.zeros(len(context), dtype=torch.bool)
    elif policy["threshold"] is None:
        active = torch.ones(len(context), dtype=torch.bool)
    else:
        active = motion_statistic(context) > policy["threshold"]
    gate_seconds = time.perf_counter() - gate_began
    indices = torch.nonzero(active, as_tuple=False).flatten()
    batches = 0
    neural_seconds = 0.0
    for start in range(0, len(indices), BATCH):
        selected = indices[start:start + BATCH]
        before = time.perf_counter()
        forecast = model(context[selected])
        neural_seconds += time.perf_counter() - before
        if alpha == 1:
            result[selected] = forecast
        else:
            result[selected] = (result[selected] + alpha * (forecast - result[selected])).clamp(0, 1)
        batches += 1
    return result, {"seconds": time.perf_counter() - began, "gate_seconds": gate_seconds,
        "neural_seconds": neural_seconds, "neural_windows": len(indices), "neural_batches": batches,
        "returned_windows": len(context), "active_window_fraction": len(indices) / len(context),
        "weights_already_resident": True, "weight_loading_savings_claimed": False}


def capture_guard(measured, copy):
    differences = {name: measured["capture_mse"][name] - copy["capture_mse"][name]
                   for name in copy["capture_mse"]}
    failed = [name for name, delta in differences.items() if delta > GUARD_TOLERANCE]
    return {"passed": not failed, "maximum_excess_mse": max(differences.values()),
            "failed_captures": failed, "tolerance": GUARD_TOLERANCE}


@torch.no_grad()
def main():
    began = time.perf_counter()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    root = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
    output = Path("artifacts")
    output.mkdir(mode=0o700, exist_ok=True)
    identities = check_inputs(root)
    if any(name.startswith("kth_") or "EXTERNAL" in name for name in identities):
        raise ValueError("new or revealed external pixels are forbidden in calibration inputs")
    declaration = json.loads((root / "DATA_MANIFEST.json").read_bytes())
    tx, ty, train_names = windows(root, "train", declaration)
    vx, vy, validation_names = windows(root, "validation", declaration)
    models, model_identities = load_models(root)
    motion_began = time.perf_counter()
    tq, vq = motion_statistic(tx), motion_statistic(vx)
    thresholds = np.quantile(tq.numpy(), QUANTILES, method="linear").tolist()
    motion_threshold_seconds = time.perf_counter() - motion_began
    copy_began = time.perf_counter()
    train_copy = control_prediction("copy_last", tx)
    copy_train_seconds = time.perf_counter() - copy_began
    copy_began = time.perf_counter()
    validation_copy = control_prediction("copy_last", vx)
    copy_validation_seconds = time.perf_counter() - copy_began
    copy_train_metrics, copy_train_windows = metrics(train_copy, ty, train_names)
    copy_validation_metrics, copy_validation_windows = metrics(validation_copy, vy, validation_names)
    control_rows = {"copy_last": {"train": copy_train_metrics, "validation": copy_validation_metrics}}
    control_windows = {"copy_last": {"train": copy_train_windows, "validation": copy_validation_windows}}
    control_costs = {}
    for split, x, y, names in (("train", tx, ty, train_names), ("validation", vx, vy, validation_names)):
        start = time.perf_counter()
        predicted = control_prediction("clipped_constant_velocity", x)
        control_costs[split] = time.perf_counter() - start
        aggregate, raw = metrics(predicted, y, names)
        control_rows.setdefault("clipped_constant_velocity", {})[split] = aggregate
        control_windows.setdefault("clipped_constant_velocity", {})[split] = raw
    controls_identity = write_json(output / "CONTROL_WINDOWS.json", {
        "schema": "hepta.conservative-controls.v2", "train_capture_order": train_names,
        "validation_capture_order": validation_names, "window_starts": list(range(17)),
        "horizons": [1, 2, 3, 4], "scores": control_windows})
    results, selections = {}, {}
    actual_neural = {"training_raw": 0, "validation_raw": 0, "validation_gated_verification": 0}
    candidate_count = 0
    for name, model in models.items():
        before_digest = parameters_digest(model)
        train_prediction, train_cost = full_forecast(model, tx)
        validation_prediction, validation_cost = full_forecast(model, vx)
        actual_neural["training_raw"] += train_cost["neural_windows"]
        actual_neural["validation_raw"] += validation_cost["neural_windows"]
        specs = [("copy", None, None, 0.0), ("raw", None, None, 1.0), ("global_fit", None, None, None)]
        specs += [("motion_gated_fit", threshold, quantile, None)
                  for threshold, quantile in zip(thresholds, QUANTILES)]
        candidates, window_rows = [], []
        for index, (kind, threshold, quantile, fixed) in enumerate(specs):
            policy = fit_policy(train_prediction, train_copy, ty, tq, index=index, kind=kind,
                                threshold=threshold, quantile=quantile, fixed_alpha=fixed)
            train_mixed = mix_cached(train_prediction, train_copy, tq, policy)
            validation_mixed = mix_cached(validation_prediction, validation_copy, vq, policy)
            train_score, train_raw = metrics(train_mixed, ty, train_names)
            validation_score, validation_raw = metrics(validation_mixed, vy, validation_names)
            active = int(condition_mask(vq, threshold).sum()) if policy["alpha_float32"] > 0 else 0
            row = {"policy": policy, "train": train_score, "validation": validation_score,
                   "validation_neural_active_windows": active,
                   "validation_active_fraction": active / len(vx),
                   "validation_guard": capture_guard(validation_score, copy_validation_metrics)}
            candidates.append(row)
            window_rows.append({"candidate_index": index, "train": train_raw, "validation": validation_raw})
        candidate_count += len(candidates)
        eligible = [row for row in candidates if row["validation_guard"]["passed"]]
        eligible.sort(key=lambda row: (row["validation"]["mse"], row["validation_active_fraction"],
                                       row["policy"]["candidate_index"]))
        verifications, verified_windows = [], []
        selected = None
        for row in eligible:
            prediction, cost = gated_forecast(model, vx, row["policy"])
            actual_neural["validation_gated_verification"] += cost["neural_windows"]
            actual_score, actual_windows = metrics(prediction, vy, validation_names)
            expected = mix_cached(validation_prediction, validation_copy, vq, row["policy"])
            difference = float((prediction - expected).abs().max())
            guard = capture_guard(actual_score, copy_validation_metrics)
            record = {"candidate_index": row["policy"]["candidate_index"], "prediction_max_abs_delta": difference,
                "prediction_tolerance": PREDICTION_TOLERANCE, "guard": guard, "cost": cost, "validation": actual_score,
                "passed": difference <= PREDICTION_TOLERANCE and guard["passed"]}
            verifications.append(record)
            verified_windows.append({"candidate_index": row["policy"]["candidate_index"], "validation": actual_windows})
            if record["passed"]:
                selected = {"policy": row["policy"], "actual_validation": actual_score, "verification": record}
                break
        if selected is None or parameters_digest(model) != before_digest:
            raise ValueError("no verified fallback or base model mutated")
        window_file = "CANDIDATE_WINDOWS_" + name + ".json"
        window_identity = write_json(output / window_file, {"schema": "hepta.conservative-candidate-errors.v2",
            "model": name, "train_capture_order": train_names, "validation_capture_order": validation_names,
            "window_starts": list(range(17)), "horizons": [1, 2, 3, 4],
            "cached_policy_candidates": window_rows, "actual_gated_verifications": verified_windows,
            "overlapping_windows_independent": False})
        results[name] = {"base_model": model_identities[name], "candidates": candidates,
            "verification_attempts": verifications, "selected": selected,
            "raw_forward_cost": {"train": train_cost, "validation": validation_cost},
            "window_scores_file": {"name": window_file, **window_identity}, "base_model_unchanged": True}
        selections[name] = {"base_model": model_identities[name], "policy": selected["policy"],
                            "validation_guard_passed": True, "actual_gated_implementation_verified": True}
        print(json.dumps({"model": name, "candidate": selected["policy"]["candidate_index"],
            "alpha": selected["policy"]["alpha_float32"], "threshold": selected["policy"]["threshold"],
            "validation_mse": selected["actual_validation"]["mse"],
            "active_fraction": selected["verification"]["cost"]["active_window_fraction"]}), flush=True)
    source_root = Path(__file__).resolve().parent
    source_names = ["calibrate_output_v2.py", "input_io.py", "patch_models.py", "video_metrics.py",
                    "pinned_upstream/model.py", "pinned_upstream/config.py", "PROTOCOL_ROUND2.md",
                    "MATHEMATICAL_SCOPE_ROUND2.md", "HOLDOUT_ROSTER_ROUND2.json"]
    source_hashes = {name: sha((source_root / name).read_bytes()) for name in source_names}
    seal_value = {"schema": "hepta.conservative-six-policy-seal.v2", "scientific_round": 2,
        "created_at": datetime.now(timezone.utc).isoformat(), "policies": selections,
        "inputs": identities, "source_hashes": source_hashes, "training_quantiles": list(QUANTILES),
        "training_motion_thresholds": thresholds, "all_six_policy_selections_complete": True,
        "new_external_payload_acquired": False, "new_external_pixels_decoded": False,
        "new_external_model_forwards": 0, "round1_selection_result_sha256": R1_RESULT_SHA256,
        "round1_selection_seal_sha256": R1_SEAL_SHA256, "model_weights_changed": False,
        "feedback_of_mixed_frames_into_model": False}
    seal = write_json(output / "SEALED_POLICIES_ROUND2.json", seal_value)
    result = {"schema": "hepta.conservative-output-calibration-result.v2", "scientific_round": 2,
        "source_hashes": source_hashes, "inputs": identities, "models": results, "controls": control_rows,
        "control_window_scores_file": {"name": "CONTROL_WINDOWS.json", **controls_identity},
        "constant_velocity_prediction_seconds": control_costs, "training_motion_quantiles": list(QUANTILES),
        "copy_last_prediction_seconds": {"train": copy_train_seconds, "validation": copy_validation_seconds},
        "motion_and_training_threshold_seconds": motion_threshold_seconds,
        "training_motion_thresholds": thresholds, "actual_neural_forward_windows": actual_neural,
        "cached_policy_candidates": candidate_count, "cached_policy_training_window_scores": candidate_count * len(tx),
        "cached_policy_validation_window_scores": candidate_count * len(vx), "seal": seal,
        "new_external_source_evaluated": False, "actual_backprop_steps": 0, "actual_optimizer_steps": 0,
        "stable_cross_source_gain_qualification": False, "production_activation": False,
        "elapsed_seconds": time.perf_counter() - began,
        "environment": {"torch": torch.__version__, "numpy": np.__version__, "threads": torch.get_num_threads(),
            "interop_threads": torch.get_num_interop_threads(), "affinity": sorted(os.sched_getaffinity(0)),
            "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}
    write_json(output / "SELECTION_RESULT_ROUND2.json", result)
    print(json.dumps({"complete": True, "actual_neural_forward_windows": actual_neural,
                      "candidate_count": candidate_count, "seal": seal, "seconds": result["elapsed_seconds"]}), flush=True)


if __name__ == "__main__":
    main()
