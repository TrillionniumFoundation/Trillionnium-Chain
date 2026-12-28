"""Independent scalar time loop with vectorized reader-local dirty bits."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from build import BASE, GEN, pinned
from episodes import HORIZON, PANELS, TRIALS, generate, stamp

pinned(BASE / "demand.py", GEN)
sys.path.insert(0, str(BASE))
from demand import READERS, SIZES, STEPS, epoch, update


def require(ok, what):
    if not ok:
        raise ValueError(what)


def intervals():
    result = []
    for start in range(len(SIZES)):
        total = 0
        for stop in range(start, len(SIZES)):
            total += SIZES[stop]
            if total > 16384 or (stop == 24 and start < stop):
                break
            result.append((start, stop+1))
    return result


def simulate(windows, spans):
    masks = np.array([sum(1 << j for j in range(a,b)) for a,b in spans], dtype=np.uint64)
    data = np.array(windows, dtype=np.uint64).transpose(2, 0, 1)
    require(data.shape == (STEPS, len(windows), max(READERS)+1), "input shape")
    require(np.all(data[0, :, 0] == (1<<48)-1), "cold release")
    dirty = np.ones((len(windows), max(READERS), len(spans)), dtype=bool)
    reads = np.zeros(dirty.shape, dtype=np.int16)
    misses = np.zeros_like(reads)
    pub = np.zeros((len(windows), len(spans)), dtype=np.int16)
    for step in data:
        event = (step[:, :, None] & masks) != 0
        write, ask = event[:, 0], event[:, 1:]
        pub += write
        dirty |= write[:, None]
        reads += ask
        misses += dirty & ask
        dirty[ask] = False
    counts = [np.stack((reads[:, :r].sum(axis=1), pub, misses[:, :r].sum(axis=1)), axis=-1)
              for r in READERS]
    return np.stack(counts, axis=1)


def evaluate():
    spans = intervals()
    require(len(spans) == 258, "interval count")
    result = []
    tables = []
    for seed in TRIALS:
        for panel in PANELS:
            h, k = sha256(), sha256()
            windows = list(generate(seed, panel, epoch))
            for frame in windows:
                update(h, frame)
            records = simulate(windows, spans)
            stamp(k, records.tolist())
            # Separate encoding paths must agree byte for byte.
            require(sha256(records.astype("<u2").tobytes(order="C")).digest() == k.digest(), "packing")
            result.append([seed, panel, h.hexdigest(), k.hexdigest()])
            tables.append(records)
    record = dict(schema="cold-release-layout-v1", observations=result, readers=list(READERS),
                  releases=HORIZON, steps=STEPS, intervals=list(map(list, spans)))
    return record, np.stack(tables)


def agree(source, expected):
    observed = json.loads(Path(source).read_bytes())
    for field, value in expected.items():
        require(value == observed[field], field)
    require("T4" in observed["model"] and observed["peak_bytes"] > 0 and observed["cuda"], "runtime")


if __name__ == "__main__":
    record, table = evaluate()
    if len(sys.argv) == 2:
        agree(sys.argv[1], record)
        print("12 streams matched,", table.size//3, "interval triples")
    elif len(sys.argv) == 1:
        print(json.dumps(record, separators=(",", ":"), sort_keys=True))
    else:
        raise ValueError("one optional GPU result")
