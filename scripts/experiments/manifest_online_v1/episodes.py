"""Standalone additions to the pinned fanout event generator."""
from random import Random
from struct import pack
from hashlib import sha256

PANELS = ("phased", "alternate", "hot", "iid")
TRIALS = (59308401, 59308402, 59308403)
HORIZON = 96


def generate(base, panel, draw):
    seed = base*10 + PANELS.index(panel)
    bits = Random(seed).getrandbits
    for t in range(HORIZON):
        if panel == "iid":
            mode = bits(2)
            while mode == 3:
                mode = bits(2)
        else:
            mode = dict(phased=(t // 16) % 3, alternate=2 * (t % 2), hot=2)[panel]
        yield draw(seed, mode, t)


def stamp(h, counts):
    # Little-endian unsigned 16-bit counters in release, reader, interval,
    # lookup/publication/miss order. No counter exceeds 4096.
    values = [v for window in counts for group in window for row in group for v in row]
    h.update(pack("<%dH" % len(values), *values))


def online_gpu():
    import torch
    if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):
        raise ValueError("T4 required")
    dev = torch.device("cuda:0")
    masks = torch.tensor([(1 << j) - (1 << i) for i, j in spans()],
                         dtype=torch.int64, device=dev)[None, None, :, None]
    time = torch.arange(1, STEPS + 1, dtype=torch.int32, device=dev)
    records = []
    for seed in TRIALS:
        for panel in PANELS:
            trace = sha256()
            dig = sha256()
            frames = list(generate(seed, panel, epoch))
            for start in range(0, HORIZON, CHUNK):
                batch = frames[start:start+CHUNK]
                for rows in batch:
                    update(trace, rows)
                events = torch.tensor(batch, dtype=torch.int64, device=dev)[:, :, None, :]
                active = (events & masks) != 0
                writing, asked = active[:, :1], active[:, 1:]
                last_write = (writing * time).cummax(dim=3).values
                read = (asked * time).cummax(dim=3).values
                prior = torch.cat([torch.zeros_like(read[..., :1]), read[..., :-1]], dim=3)
                missed = asked & (last_write > prior)
                pubs = writing.sum(dim=(1, 3))
                table = torch.stack([torch.stack((asked[:, :n].sum(dim=(1, 3)),
                                                   pubs, missed[:, :n].sum(dim=(1, 3))), dim=2)
                                     for n in READERS], dim=1)
                if table.device.type != "cuda" or table.shape != (len(batch), 3, 258, 3):
                    raise ValueError("execution")
                torch.cuda.synchronize()
                stamp(dig, table.cpu().tolist())
            records.append([seed, panel, trace.hexdigest(), dig.hexdigest()])
    obj = dict(schema="cold-release-layout-v1", observations=records, readers=READERS,
               releases=HORIZON, steps=STEPS, intervals=spans(),
               model=torch.cuda.get_device_name(0), peak_bytes=torch.cuda.max_memory_allocated(),
               torch=str(torch.__version__), cuda=str(torch.version.cuda))
    body = json.dumps(obj, separators=(",", ":"), sort_keys=True).encode() + b"\n"
    with Path("windows.json").open("xb") as f:
        f.write(body)
    print(obj["model"], len(records), len(body), sha256(body).hexdigest())


if __name__ == "__main__":
    online_gpu()
