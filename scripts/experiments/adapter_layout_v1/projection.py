"""Fit an empirical rank-constrained residual and serialize only its two factors."""
import base64
import json
from pathlib import Path
import time

import numpy as np

from factor_train import N, R, TRAIN, HOLD, SEED, inputs


def fit(q, upper, y, rank):
    proj = q.T @ y
    left, spectrum, right = np.linalg.svd(proj, full_matrices=False)
    b = np.sqrt(spectrum[:rank, None]) * right[:rank]
    a = np.linalg.solve(upper, left[:, :rank] * np.sqrt(spectrum[:rank]))
    parent = np.square(y).sum()
    optimal = parent - np.square(spectrum[:rank]).sum()
    return a.astype("<f4"), b.astype("<f4"), optimal / y.size


def study():
    rows = []
    t0 = time.perf_counter()
    for i in range(N):
        x, ta, tb, noise, _ = inputs(SEED+i)
        x = x.astype(np.float64)
        q, upper = np.linalg.qr(x[:TRAIN], mode="reduced")
        if np.linalg.matrix_rank(upper) != upper.shape[0]:
            raise ArithmeticError("full column rank required")
        for label, y in (("shift", (x @ ta) @ tb + noise), ("stationary", noise.astype(np.float64))):
            a, b, optimum = fit(q, upper, y[:TRAIN], R)
            estimate = (x @ a) @ b
            train = float(np.square(y[:TRAIN]-estimate[:TRAIN]).mean())
            if abs(train-optimum) > 1.e-12:
                raise ArithmeticError("serialized factors miss reference optimum")
            sl = slice(TRAIN, TRAIN+HOLD)
            adopt = np.square(y[sl]-estimate[sl]).sum() <= .95 * np.square(y[sl]).sum()
            buf = a.tobytes() + b.tobytes()
            rows.append(dict(seed=SEED+i, condition=label, train_minimum=optimum,
                             action="adopt" if adopt else "no_update",
                             factors=base64.b64encode(buf).decode("ascii")))
    return dict(schema="synthetic-reduced-rank-v1", numpy=np.__version__,
                seconds=time.perf_counter()-t0, rows=rows, backend="numpy_cpu",
                hepta_execution=False, production_activation=False, independent_operator=False)


if __name__ == "__main__":
    with Path("projection.json").open("x") as output:
        json.dump(study(), output, separators=(",", ":"), allow_nan=False)
        output.write("\n")
