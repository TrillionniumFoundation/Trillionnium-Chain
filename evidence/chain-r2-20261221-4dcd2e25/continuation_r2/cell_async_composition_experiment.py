#!/usr/bin/env python3
"""Bounded synthetic checks; no network, real model, ledger or product authority."""
from __future__ import annotations
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import random
import sys
import time
from fractions import Fraction as F

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
SEED = 20261221
EXACT_CASES = 256
NONLINEAR_CASES = 256
OUTPUT = "cell_async_composition_result.json"


def qloss(h, b, x):
    return sum(x[i] * h[i][j] * x[j] for i in range(len(x))
               for j in range(len(x))) / 2 + sum(a * c for a, c in zip(b, x))


def qcase(h, b, w, parents, updates):
    n = len(w)
    loss = lambda x: qloss(h, b, x)
    old = [loss(v) - loss([v[j] + u[j] for j in range(n)])
           for v, u in zip(parents, updates)]
    now = [loss(w) - loss([w[j] + u[j] for j in range(n)]) for u in updates]
    gain = loss(w) - loss([w[j] + sum(u[j] for u in updates) for j in range(n)])
    radii = [abs(u[i]) * sum(abs(h[i][j]) * abs(w[j] - v[j]) for j in range(n))
             for i, (v, u) in enumerate(zip(parents, updates))]
    stale = sum(radii)
    interaction = sum(abs(h[i][j] * updates[i][i] * updates[j][j])
                      for i in range(len(updates)) for j in range(i + 1, len(updates)))
    center = sum(old)
    checks = [abs(gain - center) <= stale + interaction,
              abs(gain - sum(now)) <= interaction]
    checks += [abs(now[i] - old[i]) <= radii[i] for i in range(len(updates))]
    values = dict(gain=gain, old_sum=center, stale=stale, interaction=interaction,
                  lower=center - stale - interaction, upper=center + stale + interaction,
                  only_interaction=center - interaction, only_stale=center - stale,
                  error=abs(gain - center))
    return {"exact": {k: str(v) for k, v in values.items()},
            "approx": {k: float(v) for k, v in values.items()},
            "inputs": {"h": [[str(v) for v in row] for row in h],
                       "b": [str(v) for v in b], "w": [str(v) for v in w],
                       "parents": [[str(v) for v in row] for row in parents],
                       "updates": [[str(v) for v in row] for row in updates]},
            "old_gain_positive": all(v > 0 for v in old),
            "exact_checks": checks, "violations": sum(not v for v in checks)}


def rational_cases():
    a = qcase([[F(1)]], [F(0)], [F(-1)], [[F(1)]], [[F(-1)]])
    a["equality_verified"] = F(a["exact"]["gain"]) == F(-3, 2) == F(a["exact"]["lower"])
    equality = [{"name": "stale_one_block_equality", **a}]
    a = qcase([[F(2), F(2)], [F(2), F(2)]], [F(-2), F(-2)],
              [F(0), F(0)], [[F(0), F(0)], [F(0), F(0)]],
              [[F(3, 2), F(0)], [F(0), F(3, 2)]])
    a["equality_verified"] = F(a["exact"]["gain"]) == F(-3) == F(a["exact"]["lower"])
    equality.append({"name": "interaction_two_blocks_equality", **a})
    if any(r["violations"] or not r["equality_verified"] for r in equality):
        return equality, []
    rng = random.Random(SEED)
    rows = []
    n = 4
    for case_id in range(EXACT_CASES):
        a = [[rng.randint(-3, 3) for _ in range(n)] for _ in range(n)]
        h = [[F(sum(a[k][i] * a[k][j] for k in range(n)) + (i == j))
              for j in range(n)] for i in range(n)]
        b = [F(rng.randint(-3, 3), 2) for _ in range(n)]
        w = [F(rng.randint(-4, 4), 2) for _ in range(n)]
        parents = [[w[j] + (F(rng.randint(-4, 4), 2) if case_id % 2 else F(0))
                    for j in range(n)] for _ in range(n)]
        updates = []
        for i, v in enumerate(parents):
            grad = b[i] + sum(h[i][j] * v[j] for j in range(n))
            u = [F(0) for _ in range(n)]
            u[i] = -grad / h[i][i] * F(rng.choice([1, 2]), 2)
            updates.append(u)
        row = {"case_id": case_id, "same_parent": not bool(case_id % 2),
               **qcase(h, b, w, parents, updates)}
        rows.append(row)
        if row["violations"]:
            break
    return equality, rows


def nonlinear_cases():
    import numpy as np
    rng = np.random.default_rng(SEED + 1)
    rows = []
    q, width, n = 4, 2, 8
    sl = [slice(i * width, (i + 1) * width) for i in range(q)]
    for case_id in range(NONLINEAR_CASES):
        a = rng.normal(size=(10, n)) / math.sqrt(n)
        c = rng.normal(size=(6, n)) / math.sqrt(n)
        b = rng.normal(size=10)
        h = a.T @ a + 0.05 * np.eye(n)
        mu = 0.3

        def loss(x):
            z = c @ x
            residual = a @ x - b
            return float(0.5 * np.dot(residual, residual) + 0.025 * np.dot(x, x)
                         + mu * np.sum(np.logaddexp(z, -z) - math.log(2)))

        def grad(x):
            return h @ x - a.T @ b + mu * c.T @ np.tanh(c @ x)

        m = np.empty((q, q))
        for i in range(q):
            for j in range(q):
                m[i, j] = np.linalg.norm(h[sl[i], sl[j]], ord=2) + mu * sum(
                    np.linalg.norm(row[sl[i]]) * np.linalg.norm(row[sl[j]]) for row in c)
        w = rng.normal(size=n)
        stale_scale = [0.0, 0.1, 0.5, 1.0][case_id % 4]
        parents = [w + stale_scale * rng.normal(size=n) for _ in range(q)]
        updates = []
        for i, v in enumerate(parents):
            u = np.zeros(n)
            u[sl[i]] = -(0.2 if case_id % 3 else 0.8) * grad(v)[sl[i]] / m[i, i]
            updates.append(u)
        lengths = [float(np.linalg.norm(u)) for u in updates]
        old = [loss(v) - loss(v + u) for v, u in zip(parents, updates)]
        now = [loss(w) - loss(w + u) for u in updates]
        gain = loss(w) - loss(w + sum(updates))
        radii = [lengths[i] * sum(m[i, j] * np.linalg.norm(w[sl[j]] - parents[i][sl[j]])
                                 for j in range(q)) for i in range(q)]
        stale = float(sum(radii))
        interaction = float(sum(m[i, j] * lengths[i] * lengths[j]
                                for i in range(q) for j in range(i + 1, q)))
        center = sum(old)
        tol = 2e-11 * (1 + abs(gain) + abs(center) + stale + interaction)
        excesses = [abs(gain - center) - stale - interaction,
                    abs(gain - sum(now)) - interaction]
        excesses += [abs(now[i] - old[i]) - radii[i] for i in range(q)]
        values = dict(gain=gain, old_sum=center, stale=stale, interaction=interaction,
                      lower=center - stale - interaction, upper=center + stale + interaction,
                      only_interaction=center - interaction, only_stale=center - stale,
                      error=abs(gain - center))
        rows.append({"case_id": case_id, "stale_scale": stale_scale, "approx": values,
                     "tolerance": tol, "max_bound_excess": float(max(excesses)),
                     "violations": sum(int(v > tol) for v in excesses),
                     "old_gain_positive": all(v > 0 for v in old),
                     "inputs": {"a": a.tolist(), "b": b.tolist(), "c": c.tolist(), "mu": mu,
                                "w": w.tolist(), "parents": [v.tolist() for v in parents],
                                "updates": [u.tolist() for u in updates]},
                     "hessian_block_bounds": m.tolist()})
    return rows, np.__version__


def summarize(rows):
    result = {"cases": len(rows)}
    for key in ["old_sum", "only_interaction", "only_stale", "lower"]:
        if all("exact" in r for r in rows):
            pair = [(F(r["exact"][key]), F(r["exact"]["gain"])) for r in rows]
        else:
            pair = [(r["approx"][key], r["approx"]["gain"]) for r in rows]
        result[key] = {
            "accepted_positive": sum(v > 0 for v, _ in pair),
            "accepted_but_nonpositive_gain": sum(v > 0 and d <= 0 for v, d in pair),
            "conservative_rejection_of_positive_gain": sum(v <= 0 and d > 0 for v, d in pair)}
    return result


def main():
    start = time.perf_counter()
    equality, exact = rational_cases()
    exact_violations = sum(r["violations"] for r in equality + exact)
    exact_violations += sum(not r["equality_verified"] for r in equality)
    nonlinear, numpy_version = nonlinear_cases() if not exact_violations else ([], None)
    violations = exact_violations + sum(r["violations"] for r in nonlinear)
    path = globals().get("__file__")
    sha = hashlib.sha256(Path(path).read_bytes()).hexdigest() if path and Path(path).is_file() else None
    result = {
        "schema": "cell-async-composition-synthetic-v1", "seed": SEED, "source_sha256": sha,
        "scope": "synthetic conditional-bound check, not product or real model adoption",
        "environment": {"python": sys.version, "numpy": numpy_version,
                        "platform": platform.platform(), "device_used": "cpu",
                        "blas_threads_requested": os.environ.get("OPENBLAS_NUM_THREADS")},
        "counts": {"exact_generated": len(exact), "exact_equality": len(equality),
                   "nonlinear": len(nonlinear), "exact_violations": exact_violations,
                   "floating_violations": sum(r["violations"] for r in nonlinear)},
        "summaries": {"exact": summarize(exact), "nonlinear": summarize(nonlinear)},
        "exact_equality": equality, "exact_cases": exact, "nonlinear_cases": nonlinear,
        "elapsed_seconds": time.perf_counter() - start}
    data = json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False).encode()
    Path(OUTPUT).write_bytes(data)
    print(json.dumps({k: result[k] for k in
                      ["schema", "seed", "source_sha256", "counts", "summaries", "elapsed_seconds"]}))
    print(json.dumps({"artifact": OUTPUT, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}))
    return 1 if violations else 0


if __name__ == "__main__":
    raise SystemExit(main())
