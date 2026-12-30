"""External KTH prediction using previously sealed models; no model selection."""
import io
import json
import os
from pathlib import Path
import resource
import time

import numpy as np
import torch

from head_edit_v1 import check_inputs, compact_metrics, external_windows, load_checkpoint, sha, write_json
from patch_models import control_prediction, model_factory
from video_metrics import parameters_digest, score


def aggregate(scores, captures):
    comparison = {}
    for reference in ("original_hcsn", "original_mlp", "copy_last"):
        rows = {}
        for capture in captures:
            candidate = sum(scores[f"edited_hcsn_{seed}"]["capture_mse"][capture]
                            for seed in (2993, 2995)) / 2
            if reference == "copy_last":
                baseline = scores[reference]["capture_mse"][capture]
            else:
                baseline = sum(scores[f"{reference}_{seed}"]["capture_mse"][capture]
                               for seed in (2993, 2995)) / 2
            rows[capture] = {"candidate_mse": candidate, "reference_mse": baseline,
                             "mse_improvement": baseline - candidate}
        categories, subjects = {}, {}
        for capture, row in rows.items():
            _, category, subject, _ = capture.split("/")
            categories.setdefault(category, []).append(row["mse_improvement"])
            subjects.setdefault(subject, []).append(row["mse_improvement"])
        comparison[reference] = {"per_capture": rows,
            "per_category_mean_improvement": {k: float(np.mean(v)) for k, v in categories.items()},
            "per_subject_mean_improvement": {k: float(np.mean(v)) for k, v in subjects.items()},
            "mean_improvement": float(np.mean([r["mse_improvement"] for r in rows.values()])),
            "improved_captures": sum(r["mse_improvement"] > 0 for r in rows.values()),
            "worsened_captures": sum(r["mse_improvement"] < 0 for r in rows.values()),
            "tied_captures": sum(r["mse_improvement"] == 0 for r in rows.values())}
    return comparison


def main():
    began = time.perf_counter()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    root = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
    output = Path("artifacts")
    output.mkdir(mode=0o700, exist_ok=True)
    declaration = json.loads((root / "TASK_INPUT_MANIFEST.json").read_bytes())
    identities = check_inputs(root, declaration)
    original_result_raw = (root / "SELECTION_RESULT.json").read_bytes()
    original_result = json.loads(original_result_raw)
    seal_raw = (root / "SEALED_MODELS.json").read_bytes()
    seal = json.loads(seal_raw)
    if (sha(seal_raw) != original_result["seal"]["sha256"] or
            seal["external_pixels_decoded"] is not False or
            seal["all_edits_and_selection_complete"] is not True or
            original_result["external_source_evaluated"] is not False):
        raise ValueError("invalid pre-external model selection seal")
    models, checkpoints = {}, {}
    for seed in (2993, 2995):
        for kind in ("hcsn", "mlp"):
            model, identity = load_checkpoint(root, kind, seed)
            name = f"original_{kind}_{seed}"
            models[name] = model
            checkpoints[name] = identity
        raw = (root / f"selected_hcsn_{seed}.pt").read_bytes()
        original_selection = next(row for row in original_result["edits"] if row["seed"] == seed)
        if sha(raw) != original_selection["selected_file"]["sha256"]:
            raise ValueError("selected checkpoint file changed")
        model = model_factory("hcsn")
        model.load_state_dict(torch.load(io.BytesIO(raw), map_location="cpu", weights_only=True), strict=True)
        model.eval()
        for parameter in model.parameters():
            parameter.requires_grad_(False)
        models[f"edited_hcsn_{seed}"] = model
    for name, model in models.items():
        if parameters_digest(model) != seal["model_identities"][name]:
            raise ValueError("model differs from original pre-external seal: " + name)
    # This process never loads training or validation arrays. It has no candidate
    # construction, fitting, adjustment or model-selection path.
    declared_external = json.loads((root / "EXTERNAL_DATA_MANIFEST.json").read_bytes())
    if (declared_external["selection_seal_sha256"] != sha(seal_raw) or
            declared_external["selection_result_sha256"] != sha(original_result_raw) or
            declared_external["decode_start"]["both_selections_complete_before_first_decoder_launch"] is not True):
        raise ValueError("external decoding is not bound to this pre-external selection")
    tx, ty, captures, manifest = external_windows(root)
    scores, window_scores = {}, {}
    with torch.no_grad():
        for name, model in models.items():
            measured = score(model, tx, ty, captures)[0]
            window_scores[name] = measured["window_horizon_mse"]
            scores[name] = compact_metrics(measured)
        for name in ("copy_last", "clipped_constant_velocity"):
            measured = score(lambda x, key=name: control_prediction(key, x), tx, ty, captures)[0]
            window_scores[name] = measured["window_horizon_mse"]
            scores[name] = compact_metrics(measured)
    for name, model in models.items():
        if parameters_digest(model) != seal["model_identities"][name]:
            raise ValueError("evaluation changed model weights")
    comparisons = aggregate(scores, captures)
    window_identity = write_json(output / "WINDOW_SCORES.json", {
        "schema": "hepta.hcsn-external-window-mse.v1", "capture_order": captures,
        "window_starts_per_capture": list(range(17)), "horizons": [1, 2, 3, 4],
        "ordering": "capture, then window start; each row contains four horizon MSEs",
        "independent_environmental_samples": False, "scores": window_scores})
    result = {"schema": "hepta.hcsn-frozen-external-evaluation.v1", "round": 1,
              "inputs": identities, "selection_result_sha256": sha(original_result_raw),
              "selection_seal_sha256": sha(seal_raw), "checkpoints": checkpoints,
              "external_manifest": manifest, "scores": scores, "comparisons": comparisons,
              "window_scores_file": {"name": "WINDOW_SCORES.json", **window_identity},
              "forward_windows": {"models": len(tx) * len(models), "controls": len(tx) * 2},
              "captured_people": 6, "categories": 6, "captures": len(captures),
              "overlapping_windows_independent": False, "seeds_independent_environmental_samples": False,
              "candidate_selection_in_this_process": False, "training_steps": 0,
              "full_source_category_cartesian_qualification": False,
              "stable_cross_source_net_usefulness_claim": False, "production_activation": False,
              "elapsed_seconds": time.perf_counter() - began,
              "environment": {"torch": torch.__version__, "numpy": np.__version__,
                  "threads": torch.get_num_threads(), "interop_threads": torch.get_num_interop_threads(),
                  "affinity": sorted(os.sched_getaffinity(0)),
                  "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}
    write_json(output / "EXTERNAL_RESULT.json", result)
    print(json.dumps({"complete": True, "forward_windows": result["forward_windows"],
                      "mse": {k: v["mse"] for k, v in scores.items()},
                      "mean_improvements": {k: v["mean_improvement"] for k, v in comparisons.items()},
                      "seconds": result["elapsed_seconds"]}), flush=True)


if __name__ == "__main__":
    main()
