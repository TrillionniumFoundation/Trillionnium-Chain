"""Count nonempty per-publication segments independently of cache state."""
from hashlib import sha256
import json
import platform
import sys

import numpy as np

from build import BASE, GEN, pinned
from episodes import HORIZON, PANELS, TRIALS, generate

pinned(BASE / "demand.py", GEN)
sys.path.insert(0, str(BASE))
from demand import READERS, STEPS, epoch, spans


def segments(frame, pairs):
    # Every write begins a new interval, including that step's reads.
    # A reader downloads exactly once in each nonempty interval.
    raw = np.array(frame, dtype="<u8")
    mask = np.array([(1<<stop) - (1<<start) for start, stop in pairs], dtype="<u8")
    hits = (mask[:, None, None] & raw[None]) != 0
    out = np.zeros((len(READERS), len(pairs), 3), dtype="<u2")
    for i, group in enumerate(hits):
        starts = np.flatnonzero(group[0])
        if not len(starts) or starts[0] != 0:
            raise ValueError("not cold")
        requests = group[1:]
        active = np.logical_or.reduceat(requests, starts, axis=1)
        for j, n in enumerate(READERS):
            out[j, i] = np.count_nonzero(requests[:n]), len(starts), np.count_nonzero(active[:n])
    return out


def run():
    records = []
    pairs = spans()
    for seed in TRIALS:
        for panel in PANELS:
            original = sha256()
            counted = sha256()
            for frame in generate(seed, panel, epoch):
                original.update(np.array(frame, dtype="<u8").tobytes(order="C"))
                counted.update(segments(frame, pairs).tobytes(order="C"))
            records.append([seed, panel, original.hexdigest(), counted.hexdigest()])
    return dict(schema="cold-release-layout-v1", intervals=pairs, readers=READERS, steps=STEPS,
                releases=HORIZON, observations=records, engine="CPU segmented OR",
                python=platform.python_version(), numpy=str(np.__version__))


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
