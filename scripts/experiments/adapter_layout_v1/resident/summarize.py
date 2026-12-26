"""Read matched transport and RAM-use observations with explicit version checks."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
PINS = {
    "resident_warm_v1.rs": "0d9b77f77ef4a24ab008cc4db6fc69ad88b836d8307843aeac5e45ea484fabc8",
    "resident_inputs.py": "2c0738e9fb75b21c216302306675de292045754c9dc7878c12de8b1b7a1b8f1b",
    "resident2.jsonl": "d4dcfc406680ce3453ef9e07966375079ce48e4bb8ed72c6c8666b0e14bfb97d",
    "../tcp/roster.json": "5971bf71bade636925b107829ffd5be029593d7acf2596612fd14eea060517c2",
    "../tcp/adapter_inputs.py": "96c8d29ae5905b687e1965d5e84604c21daec79b381a7ea81ea03b286fcb5fd7",
}
PROFILES = ("ordered", "rarest", "persistent", "persistent_rarest")
CHUNK = 16384
ENVIRONMENT = 45 + 28


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate key")
    return obj


def analyze(rows, roster):
    require(len(rows) == 128 and len(roster) == 64, "incomplete trial population")
    controls = {}
    old, candidates = set(), set()
    for pos, row in enumerate(rows):
        i, j = divmod(pos, 4)
        profile = (i+j) % 4
        require(all(type(row[k]) is int for k in ("index", "profile", "unique_bytes", "unique_chunks", "refs")),
                "counter type")
        require((row["index"], row["profile"]) == (i, profile), "pair order")
        require(roster[2*i]["name"] == f"{i}-factored", "input identity")
        action = roster[2*i]["action"]
        require(action in ("adopt", "no_update") and row["action"] == action, "trial action")
        require((row["unique_chunks"], row["refs"], row["unique_bytes"]) ==
                (68, 132, 66*CHUNK+ENVIRONMENT), "residency counters")
        require(type(row["max_abs"]) in (int, float) and 0 <= row["max_abs"] < 1.e-10, "numeric readback")
        parent, trial = row["parent"], row["candidate"]
        for key in (parent, trial):
            require(len(key) == 128 and all(x in "0123456789abcdef" for x in key), "version commitment")
        old.add(parent)
        candidates.add(trial)
        require(parent != trial and row["used"] == (trial if action == "adopt" else parent), "selected commitment")
        invariant = (parent, trial, row["used"], action, row["max_abs"])
        require(controls.setdefault(i, invariant) == invariant, "cross-profile disagreement")
        for phase in ("cold", "update"):
            obs = row[phase]
            require(set(obs) == {"connections", "requests", "response_bytes", "suppliers",
                                 "downloaded", "cached_chunks", "rejected", "us"}, "transport schema")
            require(all(type(x) is int and x >= 0 for x in obs.values()), "transport counters")
            require(0 < obs["connections"] <= obs["requests"] <= 512 and
                    obs["downloaded"] <= obs["response_bytes"] <= 4_000_000 and
                    obs["rejected"] <= obs["requests"] and 0 < obs["us"] <= 10_000_000,
                    "transport budget")
            if profile in (0, 1):
                require(obs["requests"] == obs["connections"], "ordered dial count")
            if phase == "cold":
                require(obs["suppliers"] == 3 and obs["cached_chunks"] == 0 and
                        obs["downloaded"] == 65*CHUNK+ENVIRONMENT, "incomplete cold load")
            else:
                require(obs["cached_chunks"] == 66 and obs["downloaded"] == CHUNK, "incomplete update")
    require(len(old) == 1 and len(candidates) == 32, "version cardinality")
    report = {}
    for i, name in enumerate(PROFILES):
        report[name] = {}
        for phase in ("cold", "update"):
            values = [r[phase] for r in rows if r["profile"] == i]
            report[name][phase] = {k: median(v[k] for v in values) for k in
                                   ("connections", "requests", "response_bytes", "rejected", "us")}
    return dict(trials=len(rows), actions=dict(Counter(r["action"] for r in rows)),
                max_abs=max(r["max_abs"] for r in rows), median=report, hepta_execution=False,
                independent_operators=0, pn5_qualified=False, production_activation=False)


def read(capture=None):
    for filename, digest in PINS.items():
        require(sha256((HERE / filename).read_bytes()).hexdigest() == digest, "fixture changed")
    data = (capture or (HERE / "resident2.jsonl")).read_text()
    rows = [json.loads(line, object_pairs_hook=unique) for line in data.splitlines()]
    roster = json.loads((HERE / "../tcp/roster.json").read_text(), object_pairs_hook=unique)
    return analyze(rows, roster)


if __name__ == "__main__":
    if len(sys.argv) > 2:
        raise SystemExit("usage: summarize.py [fresh_capture]")
    print(json.dumps(read(Path(sys.argv[1]) if len(sys.argv) == 2 else None), indent=2,
                     allow_nan=False))
