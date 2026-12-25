"""Prepare independent scalar checks for two synthetic local version choices."""
from pathlib import Path
import sys

import numpy as np

from factor_train import inputs, D, R, SEED, TRAIN, HOLD


def fill(root):
    dest = root / "canary"
    dest.mkdir()
    for i in range(32):
        x = inputs(SEED + i//2)[0][TRAIN+HOLD].astype("<f8")
        (dest / f"{i}-input").write_bytes(x.tobytes())
        for tag, source in [("base", "parent"), ("candidate", f"{i}-factored")]:
            weights = np.fromfile(root / source, dtype="<f4").astype(np.float64)
            w = weights[:D*D].reshape(D, D)
            a = weights[D*D:D*(D+R)].reshape(D, R)
            b = weights[D*(D+R):].reshape(R, D)
            y = x @ (w + a @ b)
            (dest / f"{i}-{tag}").write_bytes(y.astype("<f8").tobytes())


if __name__ == "__main__":
    fill(Path(sys.argv[1]))
