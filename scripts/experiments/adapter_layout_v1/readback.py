"""Reconstruct each synthetic dataset and re-evaluate the actual saved candidate bytes."""
import argparse
import base64
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
from statistics import median

import numpy as np

from factor_train import D, R, N, SEED, TRAIN, HOLD, base, inputs

PIN = "14afa8fe5318086af335140d536580ce49cb1dbb1afb3b613aba48711e006531"
WIDTH = 16384


def check(ok, message):
    if not ok:
        raise ValueError(message)


def chunks(array):
    raw = array.astype("<f4", copy=False).tobytes()
    check(len(raw) % WIDTH == 0, "block size")
    return [raw[i:i+WIDTH] for i in range(0, len(raw), WIDTH)]


def inspect(row, seed, condition, w, existing):
    check((row["seed"], row["condition"]) == (seed, condition), "trial identity")
    raw = base64.b64decode(row["factors"], validate=True)
    check(len(raw) == WIDTH, "factor dimensions")
    v = np.frombuffer(raw, dtype="<f4")
    check(np.all(np.isfinite(v)), "nonfinite factor")
    a, b = v[:D*R].reshape(D, R), v[D*R:].reshape(R, D)
    x, ta, tb, noise, _ = inputs(seed)
    y = noise.astype(np.float64)
    if condition == "shift":
        y += x.astype(np.float64) @ (ta.astype(np.float64) @ tb)
    # Validate using the materialized residual in binary64. Training used
    # left-associated factors. All synthetic data inputs are binary fractions.
    delta = a.astype(np.float64) @ b
    forecast = x.astype(np.float64) @ delta
    prediction = (x @ a) @ b
    merged = w + a @ b
    different = (x @ merged) - (x @ w + prediction)
    check(np.isfinite(different).all(), "fp32 output")
    scores = {}
    for label, sl in (("train", slice(0, TRAIN)), ("selection", slice(TRAIN, TRAIN+HOLD)),
                      ("test", slice(TRAIN+HOLD, None))):
        parent = float(np.mean(y[sl]**2))
        candidate = float(np.mean((forecast[sl]-y[sl])**2))
        scores[label] = (parent, candidate)
    check(math.isclose(scores["train"][1], row["train_minimum"], rel_tol=0, abs_tol=1.e-12),
          "QR residual")
    adopt = scores["selection"][1] <= 0.95 * scores["selection"][0]
    check(row["action"] == ("adopt" if adopt else "no_update"), "decision")
    return dict(seed=seed, condition=condition, action=row["action"], scores=scores,
                factor_chunks_new=int(raw not in existing),
                merged_chunks_new=sum(c not in existing for c in chunks(merged)),
                fp32_disagreements=int(np.count_nonzero(different)),
                fp32_max_abs=float(np.abs(different).max()))


def summarize(data):
    check(data["schema"] == "synthetic-reduced-rank-v1" and data["backend"] == "numpy_cpu",
          "experiment")
    for key in ("hepta_execution", "production_activation", "independent_operator"):
        check(data[key] is False, "scope")
    w = base()
    existing = set(chunks(w) + [bytes(WIDTH)])
    check(len(existing) == 65, "base layout")
    population = [(seed, task) for seed in range(SEED, SEED+N) for task in ("shift", "stationary")]
    rows = [inspect(row, s, t, w, existing)
            for row, (s, t) in zip(data["rows"], population, strict=True)]
    output = {}
    for task in ("shift", "stationary"):
        subset = [r for r in rows if r["condition"] == task]
        stat = dict(actions=dict(Counter(r["action"] for r in subset)),
                    factor_new_total=sum(r["factor_chunks_new"] for r in subset),
                    merged_new_total=sum(r["merged_chunks_new"] for r in subset),
                    fp32_different_trials=sum(r["fp32_disagreements"] > 0 for r in subset),
                    max_discrepancy=max(r["fp32_max_abs"] for r in subset),
                    test_gain_positive=sum(r["scores"]["test"][0] > r["scores"]["test"][1]
                                           for r in subset))
        for phase in ("train", "selection", "test"):
            stat[phase] = [median(r["scores"][phase][i] for r in subset) for i in (0, 1)]
        output[task] = stat
    return output


def archive():
    raw = Path(__file__).with_name("projection.json").read_bytes()
    check(hashlib.sha256(raw).hexdigest() == PIN, "archive digest")
    return json.loads(raw)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fresh", type=Path)
    args = parser.parse_args()
    result = summarize(json.loads(args.fresh.read_bytes()) if args.fresh else archive())
    print(json.dumps(result, indent=2, allow_nan=False))
