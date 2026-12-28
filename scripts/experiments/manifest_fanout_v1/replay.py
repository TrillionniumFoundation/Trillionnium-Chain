"""Independent time-step replay of each subscriber's local stale bit per interval."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from demand import EPOCHS, KINDS, READERS, SEEDS, SIZES, STEPS, epoch, update


def intervals():
    result = []
    for start in range(len(SIZES)):
        total = 0
        for stop in range(start, len(SIZES)):
            total += SIZES[stop]
            if total > 16384 or (stop == 24 and start < stop):
                break
            result.append([start, stop + 1])
    return result


def count(source, masks):
    # [step, release, event, interval]. Only current dirty bits persist.
    steps = np.array(source, dtype=np.uint64).transpose(2, 0, 1)
    if len(steps) != STEPS:
        raise ValueError("window size")
    dirty = np.ones((len(source), max(READERS), len(masks)), dtype=bool)
    reads = np.zeros(dirty.shape, dtype=np.int32)
    misses = np.zeros_like(reads)
    sends = np.zeros((len(source), 1, len(masks)), dtype=np.int32)
    for tick in steps:
        active = (tick[:, :, None] & masks) != 0
        writing = active[:, :1, :]
        asking = active[:, 1:, :]
        sends += writing
        dirty |= writing
        reads += asking
        misses += dirty & asking
        dirty[asking] = False
    result = []
    for n in READERS:
        result.append(np.stack([reads[:, :n, :].sum(axis=(0, 1)), sends.sum(axis=(0, 1)),
                                misses[:, :n, :].sum(axis=(0, 1))], axis=1).tolist())
    return result


def reference():
    pairs = intervals()
    masks = np.array([sum(1 << i for i in range(a,b)) for a,b in pairs], dtype=np.uint64)
    rows = []
    for seed in SEEDS:
        for k, name in enumerate(KINDS):
            h = sha256()
            epochs = [epoch(seed, k, n) for n in range(EPOCHS)]
            for data in epochs:
                update(h, data)
            rows.append([seed, name, h.hexdigest(), count(epochs, masks)])
    return dict(schema="fanout-intervals-v1", readers=list(READERS), intervals=pairs, observations=rows)


if __name__ == "__main__":
    expected = reference()
    if len(sys.argv) == 2:
        stored = json.loads(Path(sys.argv[1]).read_bytes())
        for key, value in expected.items():
            if json.dumps(value) != json.dumps(stored[key]):
                raise ValueError("counter mismatch " + key)
        print("reference counter matched all", len(expected["observations"]), "workloads")
    elif len(sys.argv) == 1:
        print(json.dumps(expected, sort_keys=True, separators=(",", ":")))
    else:
        raise ValueError("one optional JSON file")
