"""Match the two socket programs by input, order, profile, version and result."""
import hashlib
import json
from pathlib import Path
from statistics import median
import sys

from summarize import HERE, PROFILES, analyze, require, unique

PINS = {
    "paired.jsonl": "eaf5ce568ec5de77787fa33c96a5afd6873eb90e17c9802167cc95104870532b",
    "crossover.py": "fc0c629274dd168199017550f025743446dcfd45c18716e9ddd860de2b1a56fd",
    "sc1.jsonl": "da106e89199760b97340a622d239c958da731361f689e7c75f5b402c91f8d078",
    "resident_warm_v1.rs": "0d9b77f77ef4a24ab008cc4db6fc69ad88b836d8307843aeac5e45ea484fabc8",
    "../tcp/roster.json": "5971bf71bade636925b107829ffd5be029593d7acf2596612fd14eea060517c2",
}


def stable(r):
    return {key: ({k: x for k, x in v.items() if k != "us"} if key in ("cold", "update") else v)
            for key, v in r.items()}


def summarize(records, roster):
    require(len(records) == 256, "incomplete crossover")
    sides = {"original": [], "nodelay": []}
    for k, r in enumerate(records):
        i, rest = divmod(k, 8)
        pos = rest // 4
        order = ("original", "nodelay") if i % 4 in (0, 3) else ("nodelay", "original")
        require(set(r) == {"arm", "position", "observation"} and r["arm"] == order[pos]
                and type(r["position"]) is int and r["position"] == pos, "assignment")
        sides[r["arm"]].append(r["observation"])
    for data in sides.values():
        analyze(data, roster)
    matched = list(zip(sides["original"], sides["nodelay"], strict=True))
    require(all(stable(a) == stable(b) for a, b in matched), "non-time observation changed")
    summary = {}
    for profile, name in enumerate(PROFILES):
        obs = [(a, b) for a, b in matched if a["profile"] == profile]
        summary[name] = {}
        for phase in ("cold", "update"):
            pairs = [(a[phase]["us"], b[phase]["us"], a["index"]) for a, b in obs]
            x = [a for a, _, _ in pairs]
            y = [b for _, b, _ in pairs]
            summary[name][phase] = dict(original_us=median(x), nodelay_us=median(y),
                                        median_reduction_us=median(a-b for a, b, _ in pairs),
                                        median_ratio=median(a/b for a, b, _ in pairs),
                                        faster=sum(a > b for a, b, _ in pairs),
                                        by_first=[median(a/b for a, b, i in pairs if
                                                         (i%4 in (0, 3)) == base_first)
                                                  for base_first in (True, False)])
    return dict(profiles=summary, pairs=len(matched), same_non_time_fields=True,
                live_operators=0, production_activation=False)


def read(capture=None):
    for filename, digest in PINS.items():
        require(hashlib.sha256((HERE / filename).read_bytes()).hexdigest() == digest, "changed source")
    roster = json.loads((HERE / "../tcp/roster.json").read_text(), object_pairs_hook=unique)
    records = [json.loads(line, object_pairs_hook=unique)
               for line in (capture or HERE / "paired.jsonl").read_text().splitlines()]
    return summarize(records, roster)


if __name__ == "__main__":
    if len(sys.argv) > 2:
        raise SystemExit("usage: socket_results.py [fresh_capture]")
    print(json.dumps(read(Path(sys.argv[1]) if len(sys.argv) == 2 else None), indent=2, allow_nan=False))
