"""Standalone synthetic demand generator and frozen T4 counter. No model data."""
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from struct import pack

SIZES = (3644, 1028, 3084) * 16
ALL = (1 << 48) - 1
READERS = (1, 4, 16)
KINDS = ("point", "mixed", "hot")
SEEDS = (93261591, 93261592)
EPOCHS = 64
STEPS = 256
CHUNK = 8


def spans():
    return [(i, j) for i in range(48) for j in range(i+1, 49)
            if i // 24 == (j-1) // 24 and sum(SIZES[i:j]) <= 16384]


def epoch(seed, k, n):
    # Use raw uniform bits to keep the stream independent of randrange helpers.
    rng = Random(seed * 1000 + n * 5 + k).getrandbits
    writes = []
    readers = [[] for _ in range(16)]
    for t in range(STEPS):
        hot = (n + t // 32) % 16
        change = 0
        if rng(2) != 0:
            mod = hot if k == 2 and rng(2) != 0 else rng(4)
            change = (2 if rng(2) else 7) << (3 * mod)
        writes.append(change if t else ALL)
        for stream in readers:
            x = rng(6)
            while x >= 48:
                x = rng(6)
            if k == 2 and rng(2) != 0:
                x = 3 * hot + x % 3
            mode = rng(2) if k else 0
            stream.append((1 << x, 7 << (3 * (x//3)), 7 << (3 * (x//3)), ALL)[mode])
    return [writes] + readers


def update(h, data):
    for row in data:
        h.update(pack("<256Q", *row))


def gpu_run():
    import torch
    if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):
        raise ValueError("T4 required")
    place = torch.device("cuda:0")
    masks = torch.tensor([(1 << j) - (1 << i) for i, j in spans()],
                         dtype=torch.int64, device=place)[None, None, :, None]
    time = torch.arange(1, STEPS + 1, dtype=torch.int32, device=place)
    summaries = []
    for seed in SEEDS:
        for k, name in enumerate(KINDS):
            h = sha256()
            result = torch.zeros((3, len(spans()), 3), dtype=torch.int64, device=place)
            for start in range(0, EPOCHS, CHUNK):
                batch = [epoch(seed, k, n) for n in range(start, start+CHUNK)]
                for rows in batch:
                    update(h, rows)
                events = torch.tensor(batch, dtype=torch.int64, device=place)[:, :, None, :]
                match = (events & masks) != 0
                publish, want = match[:, :1], match[:, 1:]
                changed = torch.cummax(publish * time, dim=3).values
                accessed = torch.cummax(want * time, dim=3).values
                prev = torch.cat([torch.zeros_like(accessed[..., :1]), accessed[..., :-1]], dim=3)
                misses = want & (changed > prev)
                for i, r in enumerate(READERS):
                    result[i, :, 0] += want[:, :r].sum(dim=(0, 1, 3))
                    result[i, :, 1] += publish.sum(dim=(0, 1, 3))
                    result[i, :, 2] += misses[:, :r].sum(dim=(0, 1, 3))
            if result.device.type != "cuda":
                raise ValueError("device")
            torch.cuda.synchronize()
            summaries.append([seed, name, h.hexdigest(), result.cpu().tolist()])
    obj = dict(schema="fanout-intervals-v1", intervals=spans(), readers=READERS, observations=summaries,
               model=torch.cuda.get_device_name(0), peak_bytes=torch.cuda.max_memory_allocated(),
               torch=str(torch.__version__), cuda=str(torch.version.cuda))
    body = json.dumps(obj, separators=(",", ":"), sort_keys=True).encode() + b"\n"
    with Path("fanout.json").open("xb") as f:
        f.write(body)
    print(obj["model"], len(summaries), len(body), sha256(body).hexdigest())


if __name__ == "__main__":
    gpu_run()
