"""Cross-check TCP counters against the source roster and cold output bytes."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys


HERE = Path(__file__).resolve().parent
PINS = {
    "adapter_inputs.py": "96c8d29ae5905b687e1965d5e84604c21daec79b381a7ea81ea03b286fcb5fd7",
    "layout_fetch_v1.rs": "1d2f73a07cf6667522445812c5028eaffbfd1e9d113c0329126abc2db699dfcd",
    "trial1.jsonl": "f6dc75fe4bd2b58a85b189c91ed10b85ae64bc0633c17e6afa3216fc277bc46b",
    "trial2.jsonl": "59bee2c93b2c2b0b4225605da68880986846193ba920d7444b96da45661fcf93",
    "roster.json": "5971bf71bade636925b107829ffd5be029593d7acf2596612fd14eea060517c2",
}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def unique(pairs):
    obj = dict(pairs)
    check(len(pairs) == len(obj), "duplicate keys")
    return obj


def same(known, observed):
    check(json.dumps(known, sort_keys=True, allow_nan=False) ==
          json.dumps(observed, sort_keys=True, allow_nan=False), "trial or counter mismatch")


def read(directory=HERE, fresh=False, capture="trial1.jsonl"):
    for name, pin in PINS.items():
        check(digest(HERE / name) == pin, "changed archive or fixture")
    roster = json.loads((directory / "roster.json").read_bytes(), object_pairs_hook=unique)
    lines = (directory / capture).read_text().splitlines()
    records = [json.loads(line, object_pairs_hook=unique) for line in lines]
    return analyze(roster, records, directory if fresh else None)


def analyze(roster, records, cold=None):
    check(len(roster) == len(records) == 64, "pair count")
    times = {"factored": [], "folded": []}
    manifests = set()
    for i in range(32):
        order = ("factored", "folded")
        if i % 4 in (1, 2):
            order = order[::-1]
        for j, layout in enumerate(order):
            item = records[2*i+j]
            name = f"{i}-{layout}"
            target = roster[2*i + int(layout == "folded")]
            sha = target["sha256"]
            same(dict(name=name, condition="shift" if i%2 == 0 else "stationary",
                      action="adopt" if i%2 == 0 else "no_update", seed=251225+i//2, sha256=sha), target)
            if cold is not None:
                check(digest(cold / name) == sha == digest(cold / ("read-"+name)), "cold readback")
            n = 1 if layout == "factored" else 64
            us = item["elapsed_us"]
            check(type(us) is int and us > 0, "timing")
            for value in (item["manifest"], sha):
                check(isinstance(value, str) and len(value) == 64 and
                      all(char in "0123456789abcdef" for char in value), "identity")
            check(item["manifest"] not in manifests, "repeated manifest")
            manifests.add(item["manifest"])
            same(dict(i=i, layout=layout, target=sha, cold_equal=True, connections=n,
                      served=16393*n, received=16393*n, downloaded=16384*n, delta_bytes=2872,
                      manifest=item["manifest"], elapsed_us=us), item)
            times[layout].append(us)
    differences = [b-a for a, b in zip(times["factored"], times["folded"], strict=True)]
    return dict(pairs=len(differences), verified_files=len(records),
                connections=sum(item["connections"] for item in records),
                total_response_bytes=sum(item["received"] for item in records),
                median_us={k: median(v) for k, v in times.items()},
                median_paired_us=median(differences), factored_faster=sum(d > 0 for d in differences),
                independent_operator=False, production_activation=False)


if __name__ == "__main__":
    if len(sys.argv) > 2:
        raise SystemExit("usage: summarize.py [fresh_folder]")
    obs = read(Path(sys.argv[1]), True) if len(sys.argv) == 2 else [read(), read(capture="trial2.jsonl")]
    print(json.dumps(obs, indent=2))
