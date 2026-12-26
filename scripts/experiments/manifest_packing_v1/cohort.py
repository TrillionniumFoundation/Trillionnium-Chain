"""Fresh synthetic input. Only the standalone GPU entry point needs PyTorch."""

import hashlib
import json
import struct
from pathlib import Path
from random import Random


SIZES = (3644, 1028, 3084) * 16
N = len(SIZES)
BOUNDARIES = (0, 24, 48)
LIMIT = 16384
REPS, STEPS = 64, 256
KINDS = ("point", "module", "mixed", "shift")
MASK = (1 << N) - 1


def spans():
    for lo, hi in zip(BOUNDARIES, BOUNDARIES[1:]):
        for i in range(lo, hi):
            for j in range(i + 1, hi + 1):
                if sum(SIZES[i:j]) > LIMIT:
                    break
                yield i, j


def stream(kind, split, trial):
    """A write (if any) precedes the demand at that step. Step 0 starts cold."""
    rng = Random(7200001 + 10000 * KINDS.index(kind) + 1000 * split + trial)
    for t in range(STEPS):
        # Two partitions of 24 synthetic, same-context logical units. Module
        # queries cover the three adjacent components of one logical module.
        mode = kind
        if mode == "shift":
            mode = ("module", "point")[split]
        if mode == "mixed":
            mode = rng.choice(("point", "module", "module", "full"))
        k = rng.randrange(N)
        demand = {"point": 1 << k, "module": 7 << (k // 3 * 3), "full": MASK}[mode]
        changed = 0
        if rng.randrange(4) != 0:
            m = rng.randrange(N // 3)
            changed = (2 if rng.randrange(4) else 7) << (m * 3)
        yield demand, (changed if t else MASK)


def row_digest(rows):
    h = hashlib.sha256()
    for seq in rows:
        for q, w in seq:
            h.update(struct.pack(">QQ", q, w))
    return h.hexdigest()


def gpu_run():
    import torch

    if not torch.cuda.is_available():
        raise RuntimeError("accelerator not available")
    device = torch.device("cuda:0")
    model = torch.cuda.get_device_name(device)
    if "T4" not in model:
        raise RuntimeError("unexpected accelerator")
    intervals = list(spans())
    mask = torch.tensor([(1 << j) - (1 << i) for i, j in intervals],
                        device=device, dtype=torch.int64)[None, :, None]
    t = torch.arange(1, STEPS + 1, device=device, dtype=torch.int32)
    cohorts = []
    for kind in KINDS:
        for split in (0, 1):
            rows = [list(stream(kind, split, r)) for r in range(REPS)]
            events = torch.tensor(rows, dtype=torch.int64, device=device)
            demand = (events[:, None, :, 0] & mask) != 0
            changed = (events[:, None, :, 1] & mask) != 0
            # Last update time and *strictly previous* read, both one-based.
            write = (t * changed).cummax(dim=2).values
            read = (t * demand).cummax(dim=2).values
            prev = torch.cat((torch.zeros_like(read[:, :, :1]), read[:, :, :-1]), dim=2)
            misses = demand & (write > prev)
            counts = torch.stack([x.sum(dim=(0, 2), dtype=torch.int64)
                                  for x in (demand, changed, misses)], dim=1)
            if counts.device.type != "cuda":
                raise RuntimeError("device")
            torch.cuda.synchronize()
            cohorts.append([kind, split, row_digest(rows), counts.cpu().tolist()])
    result = {"schema": "single-record-interval-trace-v1", "model": model,
              "torch": str(torch.__version__), "cuda": str(torch.version.cuda),
              "max_allocated": torch.cuda.max_memory_allocated(),
              "spans": intervals, "cohorts": cohorts}
    wire = json.dumps(result, sort_keys=True, separators=(",", ":")).encode() + b"\n"
    with Path("counts.json").open("xb") as out:
        out.write(wire)
    print(model, len(cohorts), len(intervals), len(wire), hashlib.sha256(wire).hexdigest())


if __name__ == "__main__":
    gpu_run()
