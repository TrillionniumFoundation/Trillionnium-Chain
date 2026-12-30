"""Direct terminal-head edits of real HCSN checkpoints; freeze before test."""
from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path
import resource
import time
import zipfile

import numpy as np
import torch

from patch_models import control_prediction, model_factory, patchify
from video_metrics import parameters_digest, score, windows

SEEDS = (2993, 2995)
STEP = {2993: 400, 2995: 200}
LAMBDAS = (0.0001, 0.01, 1.0, 100.0)
ALPHAS = (0.25, 0.5, 1.0)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with Path(path).open("xb") as output:
        output.write(raw)
    return {"bytes": len(raw), "sha256": sha(raw)}


def state_bytes(state):
    result = io.BytesIO()
    torch.save({k: v.detach().clone() for k, v in state.items()}, result)
    return result.getvalue()


def check_inputs(root, manifest):
    rows = {}
    for row in manifest["files"]:
        raw = (root / row["name"]).read_bytes()
        if len(raw) != row["bytes"] or sha(raw) != row["sha256"]:
            raise ValueError("input identity mismatch: " + row["name"])
        rows[row["name"]] = {"bytes": len(raw), "sha256": sha(raw)}
    return rows


def load_checkpoint(root, kind, seed):
    archive = root / f"{kind}_{seed}.zip"
    step = STEP[seed] if kind == "hcsn" else 400
    suffix = f"step_{step:04d}.pt"
    with zipfile.ZipFile(archive) as inp:
        candidates = [name for name in inp.namelist() if name.endswith("/" + suffix) or name == suffix]
        if len(candidates) != 1:
            raise ValueError("ambiguous original checkpoint member")
        raw = inp.read(candidates[0])
    model = model_factory(kind)
    model.load_state_dict(torch.load(io.BytesIO(raw), map_location="cpu", weights_only=True), strict=True)
    model.eval()
    for parameter in model.parameters():
        parameter.requires_grad_(False)
    return model, {"archive": archive.name, "member": candidates[0], "bytes": len(raw),
                   "sha256": sha(raw), "parameters_digest": parameters_digest(model)}


def backbone_digest(model):
    digest = hashlib.sha256()
    for name, value in sorted(model.state_dict().items()):
        if name in ("head.2.weight", "head.2.bias"):
            continue
        digest.update(name.encode() + b"\0")
        digest.update(value.contiguous().numpy().tobytes())
    return digest.hexdigest()


@torch.no_grad()
def fixed_design(model, x, y):
    start_time = time.perf_counter()
    gram = torch.zeros((33, 33), dtype=torch.float64)
    cross = torch.zeros((33, 48), dtype=torch.float64)
    clipped = total = rows = 0
    for start in range(0, len(x), 8):
        state = model.initialize(x[start:start + 8])
        for horizon in range(4):
            hidden = torch.cat([v for pair in state["neural"] for v in pair], -1)
            features = model.head[1](model.head[0](hidden)).double()
            features = torch.cat((features, torch.ones((len(features), 1), dtype=torch.float64)), 1)
            residual = patchify((y[start:start + 8, horizon] - state["last"])[:, None])[:, 0].double() / 0.1
            clipped += int((residual.abs() > 0.95).sum())
            total += residual.numel()
            target = torch.atanh(residual.clamp(-0.95, 0.95))
            gram += features.T @ features
            cross += features.T @ target
            rows += len(features)
            if horizon < 3:
                state = model.advance(state, model.predict(state))
    gram /= rows
    cross /= rows
    return gram, cross, {"rows": rows, "original_rollout_windows": len(x),
                         "clipped_targets": clipped, "target_coordinates": total,
                         "seconds": time.perf_counter() - start_time}


def packed_head(model):
    return torch.cat((model.head[2].weight.T.double(), model.head[2].bias[None].double()), 0)


@torch.no_grad()
def set_head(model, weights):
    if weights.shape != (33, 48) or not bool(torch.isfinite(weights).all()):
        raise ValueError("invalid head candidate")
    model.head[2].weight.copy_(weights[:-1].T.float())
    model.head[2].bias.copy_(weights[-1].float())


def compact_metrics(metrics):
    return {key: value for key, value in metrics.items() if key != "window_horizon_mse"}


@torch.no_grad()
def edit_seed(root, seed, train, validation, output):
    model, original_identity = load_checkpoint(root, "hcsn", seed)
    original_state = {k: v.clone() for k, v in model.state_dict().items()}
    immutable_backbone = backbone_digest(model)
    x, y, _ = train
    vx, vy, names = validation
    start = time.perf_counter()
    gram, cross, design = fixed_design(model, x, y)
    w0 = packed_head(model)
    before, _ = score(model, vx, vy, names)
    candidates = [{"candidate_index": 0, "lambda": None, "alpha": 0,
                   "validation": compact_metrics(before), "parameters_digest": parameters_digest(model),
                   "head_delta_l2": 0.0}]
    best = (before["mse"], 0)
    selected_weights = w0.clone()
    linear_systems = []
    for ridge in LAMBDAS:
        solve_started = time.perf_counter()
        a = gram + ridge * torch.eye(33, dtype=torch.float64)
        rhs = cross - gram @ w0
        delta = torch.linalg.solve(a, rhs)
        linear_systems.append({"lambda": ridge,
                               "relative_residual": float((a @ delta - rhs).norm() / rhs.norm().clamp_min(1e-30)),
                               "condition_number": float(torch.linalg.cond(a)),
                               "seconds": time.perf_counter() - solve_started})
        for alpha in ALPHAS:
            set_head(model, w0 + alpha * delta)
            if backbone_digest(model) != immutable_backbone:
                raise ValueError("edit changed frozen backbone")
            metrics, _ = score(model, vx, vy, names)
            index = len(candidates)
            record = {"candidate_index": index, "lambda": ridge, "alpha": alpha,
                      "validation": compact_metrics(metrics), "parameters_digest": parameters_digest(model),
                      "head_delta_l2": float((packed_head(model) - w0).norm())}
            candidates.append(record)
            if (metrics["mse"], index) < best:
                best = (metrics["mse"], index)
                selected_weights = packed_head(model).clone()
    set_head(model, selected_weights)
    selected_raw = state_bytes(model.state_dict())
    selected_path = output / f"selected_hcsn_{seed}.pt"
    with selected_path.open("xb") as handle:
        handle.write(selected_raw)
    original = model_factory("hcsn")
    original.load_state_dict(original_state, strict=True)
    original.eval()
    for p in original.parameters():
        p.requires_grad_(False)
    result = {"seed": seed, "original": original_identity, "backbone_sha256": immutable_backbone,
              "selected_index": best[1], "selected": candidates[best[1]], "candidates": candidates,
              "design": design, "linear_systems": linear_systems,
              "selected_file": {"name": selected_path.name, "bytes": len(selected_raw), "sha256": sha(selected_raw)},
              "edit_selection_seconds": time.perf_counter() - start,
              "gradient_steps": 0, "optimizer_steps": 0,
              "validation_forward_windows": len(vx) * len(candidates),
              "frozen_backbone_unchanged": backbone_digest(model) == immutable_backbone}
    return result, original, model


def external_windows(root):
    manifest = json.loads((root / "EXTERNAL_DATA_MANIFEST.json").read_bytes())
    expected_categories = ("boxing", "handclapping", "handwaving", "jogging", "running", "walking")
    expected_subjects = ("02", "03", "05", "06", "07", "08")
    if tuple(manifest["categories"]) != expected_categories or tuple(manifest["subjects"]) != expected_subjects:
        raise ValueError("changed external roster")
    frames, names = [], []
    for category in expected_categories:
        name = "kth_" + category + ".npz"
        raw = (root / name).read_bytes()
        row = manifest["files"][name]
        if sha(raw) != row["sha256"] or len(raw) != row["bytes"]:
            raise ValueError("external pixel identity")
        with np.load(io.BytesIO(raw), allow_pickle=False) as inp:
            if set(inp.files) != {"frames"}:
                raise ValueError("unexpected external array")
            data = inp["frames"]
        if data.shape != (6, 24, 32, 32, 3) or data.dtype != np.uint8:
            raise ValueError("external array shape/dtype")
        frames.append(data)
        names.extend(f"kth/{category}/person{subject}/d1" for subject in expected_subjects)
    array = np.concatenate(frames)
    source = torch.from_numpy(array).permute(0, 1, 4, 2, 3).contiguous().float() / 255
    chunks = torch.stack([source[c, start:start + 8] for c in range(len(names)) for start in range(17)])
    return chunks[:, :4], chunks[:, 4:], names, manifest


def main():
    begin = time.perf_counter()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    root = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
    output = Path("artifacts")
    output.mkdir(mode=0o700, exist_ok=True)
    declaration = json.loads((root / "TASK_INPUT_MANIFEST.json").read_bytes())
    identities = check_inputs(root, declaration)
    # Byte identity checks above do not decode external pixels or compute outcomes.
    data_manifest = json.loads((root / "DATA_MANIFEST.json").read_bytes())
    train = windows(root, "train", data_manifest)
    validation = windows(root, "validation", data_manifest)
    models, edits = {}, []
    for seed in SEEDS:
        result, original, edited = edit_seed(root, seed, train, validation, output)
        models[f"original_hcsn_{seed}"] = original
        models[f"edited_hcsn_{seed}"] = edited
        edits.append(result)
    for seed in SEEDS:
        mlp, identity = load_checkpoint(root, "mlp", seed)
        models[f"original_mlp_{seed}"] = mlp
    sealed = {name: parameters_digest(model) for name, model in models.items()}
    seal = write_json(output / "SEALED_MODELS.json", {"schema": "hepta.hcsn-head-edit-seal.v1",
        "model_identities": sealed, "selections": [{"seed": row["seed"], "selected": row["selected"]} for row in edits],
        "external_pixels_decoded": False, "all_edits_and_selection_complete": True})
    external_loaded = (root / "EXTERNAL_DATA_MANIFEST.json").exists()
    external_scores = {}
    external_manifest = None
    if external_loaded:
        tx, ty, names, external_manifest = external_windows(root)
        for name, model in models.items():
            if parameters_digest(model) != sealed[name]:
                raise ValueError("model changed after seal")
            metrics, _ = score(model, tx, ty, names)
            external_scores[name] = compact_metrics(metrics)
        for name in ("copy_last", "clipped_constant_velocity"):
            metrics, _ = score(lambda x, key=name: control_prediction(key, x), tx, ty, names)
            external_scores[name] = compact_metrics(metrics)
    if any(parameters_digest(model) != sealed[name] for name, model in models.items()):
        raise ValueError("evaluation changed parameters")
    result = {"schema": "hepta.hcsn-direct-head-edit.v1", "round": 1, "inputs": identities,
              "edits": edits, "seal": seal, "external_source_evaluated": external_loaded,
              "external_manifest": external_manifest, "external_scores": external_scores,
              "actual_backprop_steps": 0, "actual_optimizer_steps": 0,
              "external_model_forward_windows": 612 * len(models) if external_loaded else 0,
              "external_control_windows": 1224 if external_loaded else 0,
              "stable_cross_source_gain_claim": False, "production_activation": False,
              "elapsed_seconds": time.perf_counter() - begin,
              "environment": {"torch": torch.__version__, "numpy": np.__version__,
                  "threads": torch.get_num_threads(), "interop_threads": torch.get_num_interop_threads(),
                  "affinity": sorted(os.sched_getaffinity(0)), "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}
    write_json(output / "RESULT.json", result)
    print(json.dumps({"completed": True, "external_source_evaluated": external_loaded,
                      "selected": [{"seed": row["seed"], "index": row["selected_index"],
                                    "validation_mse": row["selected"]["validation"]["mse"]} for row in edits],
                      "external_mse": {k: v["mse"] for k, v in external_scores.items()},
                      "seconds": result["elapsed_seconds"]}), flush=True)


if __name__ == "__main__":
    main()
