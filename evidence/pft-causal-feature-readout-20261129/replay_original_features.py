"""Reexecute one sealed historical HCSN training feature program, without training.

The original source/runtime, selected parent, raw generated inputs, normalization
and cached outputs must agree exactly before native input is made available.
Only the original training split is constructed. All output is create-only.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback


ENTRY = time.perf_counter()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def write_json(path, value):
    with Path(path).open("xb") as stream:
        stream.write(canonical(value) + b"\n")


def main(args):
    args.output.mkdir(parents=True, exist_ok=False)
    status = {
        "schema": "hcsn-causal-feature-replay-observation-v1",
        "status": "started",
        "pid": os.getpid(),
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "executable": sys.executable,
        "runner_sha256": sha(__file__),
        "feature_program_executed": False,
        "original_training_cache_replayed": False,
        "native_input_ready": False,
        "source_scope": "original historical synthetic-source HCSN training inputs",
        "constructed_splits": [],
        "training_reexecuted": False,
        "candidate_replaced": False,
        "live_user_trajectory": False,
        "final_use_verified": False,
        "consensus_credit_authorized": False,
        "phases": [],
    }
    write_json(args.output / "STARTED.json", status)
    try:
        source_receipt = json.loads((args.inputs / "SOURCE_RECEIPT.json").read_bytes())
        for name, expected in source_receipt["sources"].items():
            if sha(args.inputs / "source" / name) != expected:
                raise ValueError("source copy changed: " + name)

        import numpy as np
        import torch
        from qualification.hcsn_closure_20261124 import baselines_run, programs
        from qualification.hcsn_closure_20261124 import pft_ring_qualification as ring
        from qualification.hcsn_smallnet_20261124.train import runtime_identity

        torch.set_num_threads(1)
        with programs.phase(status["phases"], "original_guards_and_selected_parent_load"):
            p = baselines_run.load(args.program_root)
            programs.validate_protocol(p)
            original = args.program_root / "n8-s17011"
            ring_protocol = json.loads((args.inputs / "ORIGINAL_RING_PROTOCOL.json").read_bytes())
            ring_manifest = json.loads((args.inputs / "ORIGINAL_RING_MANIFEST.json").read_bytes())
            binding = ring_manifest["objective_binding"]
            if programs.identity(ring_protocol) != binding["protocol_sha256"]:
                raise ValueError("original ring protocol identity differs")
            for name, expected in ring_protocol["source_sha256"].items():
                if sha(Path(ring.__file__).parent / name) != expected:
                    raise ValueError("original ring source differs: " + name)
            frozen = ring_protocol["originals"]["n8-s17011"]
            if sha(original / "SEAL.json") != frozen["seal_sha256"]:
                raise ValueError("original seal identity differs")
            seal = programs.validate_prepared(original, p)
            prepared = json.loads((original / "PREPARED.json").read_bytes())
            parent, parent_identity = baselines_run.load_parent(p, "n8-s17011")
            parent.eval()
            if parent_identity != seal["parent_identity"]:
                raise ValueError("selected parent identity differs")
            if programs.tensor_digest(parent.state_dict()) != seal["parent_digest"]:
                raise ValueError("selected parent tensor digest differs")
            if binding["parent_digest"] != seal["parent_digest"]:
                raise ValueError("PFT parent differs from selected parent")
            if sha(original / "TRAIN_FEATURES.npz") != binding["train_sha256"]:
                raise ValueError("original training cache differs")
            candidate_raw = (args.inputs / "HISTORICAL_CANDIDATE.json").read_bytes()
            candidate = json.loads(candidate_raw)
            if hashlib.sha256(candidate_raw).hexdigest() != "001f322da2ac470f83a9e502971b79e47c0dca3baa9211fc4abd10ba10b115ae":
                raise ValueError("sealed PFT candidate bytes differ")
            contract = candidate["contract"]
            if contract["parent_model_sha256"] != seal["parent_digest"]:
                raise ValueError("candidate parent differs")
            if contract["feature_program_sha256"] != sha(ring.__file__):
                raise ValueError("candidate feature program differs")
            status.update(
                runtime=runtime_identity(), parent_identity=parent_identity,
                original_program_protocol_sha256=programs.identity(p),
                original_ring_protocol_sha256=programs.identity(ring_protocol),
                original_parent_digest=seal["parent_digest"],
                original_seal_sha256=sha(original / "SEAL.json"),
                original_train_cache_sha256=sha(original / "TRAIN_FEATURES.npz"),
                source_receipt_sha256=sha(args.inputs / "SOURCE_RECEIPT.json"),
                original_guards=["baselines_run.load", "programs.validate_protocol", "programs.validate_prepared", "baselines_run.load_parent"],
            )

        with programs.phase(status["phases"], "original_train_input_generation_and_digest_check"):
            training = programs.make_pair_data("train", p)
            status["constructed_splits"].append("train")
            status["raw_train_input_digest"] = training.digest()
            status["original_raw_train_input_digest"] = prepared["train_digest"]
            if training.digest() != prepared["train_digest"]:
                raise ValueError("reexecuted raw training inputs differ")
            raw_inputs = {}
            lane_ids = {}
            for lane, batch in (("a", training.a), ("b", training.b)):
                for name in ("x", "y", "source", "initial_margin", "late_step"):
                    raw_inputs[lane + "_" + name] = getattr(batch, name).numpy()
                lane_ids[lane] = list(batch.ids)
            np.savez_compressed(args.output / "RAW_TRAIN_INPUTS.npz", **raw_inputs)
            write_json(args.output / "RAW_TRAIN_IDS.json", lane_ids)

        with programs.phase(status["phases"], "original_causal_parent_forward"):
            cache = programs.extract(parent, training, chunk=p["chunk"])
            status["feature_program_executed"] = True
            actual = {**{k: v.numpy() for k, v in cache.items()},
                      "labels": training.labels.numpy(), "source": training.a.source.numpy()}
            np.savez_compressed(args.output / "REPLAY_TRAIN_FEATURES.npz", **actual)

        def compare(actual_array, expected_array):
            same_schema = actual_array.shape == expected_array.shape and actual_array.dtype == expected_array.dtype
            same_bytes = same_schema and actual_array.tobytes(order="C") == expected_array.tobytes(order="C")
            return {
                "shape": list(actual_array.shape), "dtype": actual_array.dtype.str,
                "same_schema": same_schema, "exact_bytes": same_bytes,
                "max_abs_difference": float(np.max(np.abs(actual_array.astype(np.float64) - expected_array.astype(np.float64)))),
                "actual_array_sha256": hashlib.sha256(actual_array.tobytes(order="C")).hexdigest(),
                "original_array_sha256": hashlib.sha256(expected_array.tobytes(order="C")).hexdigest(),
            }

        with programs.phase(status["phases"], "original_cache_and_normalization_comparison"):
            with np.load(original / "TRAIN_FEATURES.npz", allow_pickle=False) as archived:
                if set(archived.files) != set(actual):
                    raise ValueError("original cache schema differs")
                comparison = {key: compare(value, archived[key]) for key, value in actual.items()}
            status["cache_comparison"] = comparison
            if not all(value["exact_bytes"] for value in comparison.values()):
                raise ValueError("recomputed parent features differ; preserved for diagnosis")
            status["original_training_cache_replayed"] = True
            x = ring.design(actual)
            scale = np.maximum(np.sqrt(np.mean(x * x, axis=0)), 1e-6)
            status["normalization_comparison"] = compare(scale, np.asarray(binding["scale"], dtype=np.float64))
            if not status["normalization_comparison"]["exact_bytes"]:
                raise ValueError("recomputed normalization differs; original pin retained")
            x = x / scale
            y = 2 * actual["labels"].astype(np.float64) - 1
            xs, ys = [], []
            for index, entry in enumerate(ring_manifest["peers"]):
                path = args.inputs / f"source-shard-{index}.npz"
                if sha(path) != entry["sha256"]:
                    raise ValueError("original PFT shard changed")
                with np.load(path, allow_pickle=False) as reference:
                    xs.append(reference["x"].astype(np.float64))
                    ys.append(reference["y"].astype(np.float64))
            status["native_features_comparison"] = compare(x, np.vstack(xs))
            status["native_labels_comparison"] = compare(y, np.vstack(ys))
            if not status["native_features_comparison"]["exact_bytes"] or not status["native_labels_comparison"]["exact_bytes"]:
                raise ValueError("actual causal features differ from the original shard sequence")
            normalization = programs.identity({"transform": binding["feature_transform"], "scale": scale.tolist()})
            time_semantics = programs.identity({"original_protocol": binding["protocol_sha256"], "scope": "frozen final-state cache; no time resampling"})
            if normalization != contract["normalization_sha256"] or time_semantics != contract["time_semantics_sha256"]:
                raise ValueError("normalization or time identity differs")
            if programs.tensor_digest(parent.state_dict()) != seal["parent_digest"]:
                raise ValueError("protected parent changed during forward")
            np.savez_compressed(args.output / "NATIVE_INPUT.npz", x=x, y=y)
            with (args.output / "NATIVE_FEATURES.f64le").open("xb") as stream:
                stream.write(np.asarray(x, dtype="<f8").tobytes(order="C"))
            status.update(
                native_input_ready=True, normalization_sha256=normalization,
                time_semantics_sha256=time_semantics,
                feature_program_sha256=contract["feature_program_sha256"],
                parent_unchanged=True, rows=len(x), dimension=x.shape[1],
                time_execution={"ticks": p["length"], "lanes": 2, "rows_per_lane": len(training.a.y),
                                "chunk": p["chunk"], "retained_feature": "feature[-1]",
                                "initialization": "selected parent.initial_state(initial_margin from original train inputs)",
                                "resampling": False},
                status="completed",
            )
        return 0
    except Exception:
        status["status"] = "failed"
        status["error"] = traceback.format_exc()
        print(status["error"], file=sys.stderr, flush=True)
        return 1
    finally:
        status.update(
            finished_utc=datetime.now(timezone.utc).isoformat(),
            wall_seconds_from_entry=time.perf_counter() - ENTRY,
            process_cpu_seconds=time.process_time(),
            peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
            files={p.name: {"bytes": p.stat().st_size, "sha256": sha(p)} for p in sorted(args.output.iterdir()) if p.is_file()},
        )
        write_json(args.output / "RESULT.json", status)
        print(json.dumps(status, sort_keys=True), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--program-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    raise SystemExit(main(parser.parse_args()))
