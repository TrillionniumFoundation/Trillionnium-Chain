"""Check each native receipt, original prediction, per-stream bytes and one shared wire clock."""
import argparse
import base64
from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import median
import zlib

from paced import HERE, PREVIOUS
from basis import cases, carrier, fragments
from verify import verify
from audit import MIB, NS, NATIVE
from study import require, sha, source
from oracle import N


def records(args, table, extras):
    plan = json.loads((HERE/"plan.json").read_bytes())
    d, prior = args.records, args.prior
    m = json.loads((d/"metadata.json").read_bytes())
    b = json.loads((prior/"metadata.json").read_bytes())
    require(sha((HERE/"plan.json").read_bytes()) ==
            "d021816485afc0e7022517f2e0d48099ee866ad86fab81fd0e91988f7b0e1e91"
            and m["scripts"] == {n: sha((HERE/n).read_bytes()) for n in
                                  ("plan.json", "paced.py", "relay.py")}, "plan and scripts")
    require(m["source"] == b["source"] == NATIVE and NATIVE["sha"] == plan["candidate"]
            and not m["smoke"] and not b["smoke"], "native candidate")
    require(sha((PREVIOUS/"verify.py").read_bytes()) ==
            "fae215f0c066493ae447db30f84007b77471f3dc4115f44f1ae263b1d14e06f7"
            and b["scripts"] == {n: sha((PREVIOUS/n).read_bytes()) for n in
                                 ("run.py", "basis.py", "delta.rs")}, "previous probes")
    require(m["prior"] == sha((prior/"metadata.json").read_bytes()) and
            m["library"] == b["libs"] and m["binary"] == b["binary"], "same build")
    if d.resolve() == (HERE/"records").resolve():
        require(m["prior"] == plan["prior"], "previous source records")
    if args.candidate:
        require(source(args.candidate) == NATIVE and
                {k: sha(v) for k, v in fragments(args.candidate).items()} == b["helpers"],
                "candidate files and application inputs")
    if args.work:
        require(sha((args.work/"delta").read_bytes()) == m["binary"], "exact prior executable")
        for name, digest in b["helpers"].items():
            require(Path(name).name == name and sha((args.work/name).read_bytes()) == digest,
                    "compiled application inputs")
    if args.deps:
        for name, digest in m["library"].items():
            require(Path(name).name == name and sha((args.deps/name).read_bytes()) == digest,
                    "linked libraries")
    if m["prior"] == plan["prior"]:
        # Reproduce the stipulated estimates from the original unpaced observations.
        groups = defaultdict(list)
        for i in range(4):
            raw = (prior/f"round-{i}.txt").read_bytes()
            require(sha(raw) == b["files"][f"round-{i}.txt"], "previous round hash")
            batch = json.loads(zlib.decompress(base64.b64decode(raw.strip(), validate=True)))
            for r in batch:
                if r["name"] in plan["cases"]:
                    groups[r["name"], r["adaptive"]].append(verify(r, table, extras, Counter()))
        for i, name in enumerate(plan["cases"]):
            pairs = list(zip(groups[name, False], groups[name, True], strict=True))
            penalty = median(q["ms"]-p["ms"] for p, q in pairs)
            savings = {p["rx"]+p["tx"]-q["rx"]-q["tx"] for p, q in pairs}
            require(len(pairs) == 4 and round(penalty, 3) == plan["prior_extra_ms"][i]
                    and savings == {plan["prior_saved_peer_bytes"][i]}, "original prediction")
    names = {f"round-{i}.txt" for i in range(6)}
    require(set(m["files"]) == names == {q.name for q in d.glob("round-*.txt")}, "rounds")
    leading = Counter()
    for i in range(6):
        path = d/f"round-{i}.txt"
        raw = path.read_bytes()
        require(sha(raw) == m["files"][path.name], "observations")
        batch = json.loads(zlib.decompress(base64.b64decode(raw.strip(), validate=True)))
        require(len(batch) == 16, "eight pairs")
        observed = []
        for j in range(8):
            a, c = batch[2*j:2*j+2]
            rate, kind = a["relay"]["rate"], a["name"]
            expected_rate = (16, 48, 128, 0)[(j//2+i) % 4]
            expected_kind = ("packed", "spread")[(i+j//4+j) % 2]
            first = bool((i+(16, 48, 128, 0).index(rate)+int(kind == "spread")) % 2)
            require(expected_rate == rate == c["relay"]["rate"] and expected_kind == kind == c["name"]
                    and a["adaptive"] == first and c["adaptive"] != first, "paired order")
            leading[kind, rate, first] += 1
            observed.extend((a, c))
        yield from observed
    require(len(leading) == 16 and set(leading.values()) == {3}, "matched first position")


def link(r, result):
    relay = r["relay"]
    require(relay["host"] == "127.0.0.1" and 0 < relay["peak_bytes"] <= 524288, "local cap")
    first, last = relay["first_offset_ns"], relay["last_offset_ns"]
    require(0 < first < last <= r["update_ns"] and 0 < relay["cpu_ns"] <= r["update_ns"],
            "relay time")
    if r["adaptive"]:
        wires = [r["aux"]["provider"]["wire"]]
    else:
        wires = [item["service"]["calls"][0]["wire"] for item in r["delivery"]["sources"]]
    segments = 0
    ports = set()
    for source, f in zip(wires, relay["flows"], strict=True):
        require(f["sent"] == f["admitted"] == source[1:3], "both directions conserved")
        for name in ("client", "relay", "uplink", "provider"):
            require(0 < f[name] < 65536, "local port")
        ports.update([f["relay"], f["provider"]])
        for count, n in zip(f["segments"], f["sent"], strict=True):
            require(0 < count <= n <= 16384*count, "bounded segment counts")
            segments += count
    require(len(ports) == 2*len(wires), "separate listening endpoints")
    require(result["tx"] == sum(w[1] for w in wires) and result["rx"] == sum(w[2] for w in wires),
            "receiver and relay")
    amount = result["tx"]+result["rx"]
    charge, span = relay["charge_ns"], last-first
    speed = relay["rate"]*MIB
    if speed:
        lower = (amount*NS+speed-1)//speed
        require(lower <= charge < lower+segments, "aggregate serialization and ceiling error")
    else:
        require(charge == 0, "same relay without pacing")
    require(0 <= relay["last_overrun_ns"] <= relay["maximum_overrun_ns"]
            and relay["idle_ns"] >= 0 and span == charge+relay["idle_ns"]+relay["last_overrun_ns"],
            "service, idle and last write")
    return {**result, "span": span/1e6, "charge": charge/1e6,
            "relay_cpu": relay["cpu_ns"]/1e6, "actual": amount*NS/(MIB*span)}


def analyze(groups):
    plan = json.loads((HERE/"plan.json").read_bytes())
    counts = Counter()
    print("case rate | direct / sparse median link MiB/s, update ms, worker CPU ms, relay CPU ms")
    print("then prior prediction ms, observed paired median ms, range ms, sparse wins, payload clock ms")
    for i, name in enumerate(plan["cases"]):
        for j, rate in enumerate(plan["rates_mib_s"]):
            prediction = plan["prior_extra_ms"][i]
            if rate:
                prediction -= (plan["prior_saved_peer_bytes"][i]-
                               plan["external_metadata_and_pins_bytes"])*1000/(MIB*rate)
            require((prediction < 0) == plan["prediction_side_faster"][i][j], "signed prediction")
            arms = [groups[name, rate, mode] for mode in (False, True)]
            require(all(len(a) == 6 for a in arms), "denominators")
            gaps = [b["ms"]-a["ms"] for a, b in zip(*arms, strict=True)]
            summary = [[round(median(d[k] for d in a), 4) for a in arms]
                       for k in ("actual", "ms", "cpu", "relay_cpu")]
            print(name, rate, *summary, round(prediction, 3), round(median(gaps), 3),
                  [round(min(gaps), 3), round(max(gaps), 3)], sum(g < 0 for g in gaps),
                  [round(median(d["charge"] for d in a), 4) for a in arms])
            counts["matched"] += (median(gaps) < 0) == (prediction < 0)
            counts["observations"] += 1
    print(dict(counts))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records", type=Path, default=HERE/"records")
    p.add_argument("--prior", type=Path, default=PREVIOUS/"records")
    for key in ("candidate", "work", "deps"):
        p.add_argument("--"+key, type=Path)
    args = p.parse_args()
    table = cases()
    extras = {k: carrier(table, k) for k in ("packed", "spread")}
    totals, groups = Counter(), defaultdict(list)
    clocks = Counter()
    for r in records(args, table, extras):
        d = verify(r, table, extras, totals)
        sample = link(r, d)
        groups[r["name"], r["relay"]["rate"], r["adaptive"]].append(sample)
        clocks.update(update=r["update_ns"], trial=r["elapsed_ns"], workers=r["cpu_us"]*1000,
                      relay=r["relay"]["cpu_ns"], shaped=sample["rx"]+sample["tx"])
    require(len(groups) == 16 and totals["typed"] == 288*N, "observed sample count")
    analyze(groups)
    print(dict(totals), dict(clocks))
    print("PASS 48 paired trials, 96 warm starts, 96 updates, 96 independent offline reads")


if __name__ == "__main__":
    main()
