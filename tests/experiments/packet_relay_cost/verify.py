"""Reconcile raw sender and receiver records, all frame lengths and charge both phases."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
from native import HERE, ROOT, HELPER, ORDER

PIN = "a9e9fbf89fd33c1901a0f86aaa48678346a6135d709db61271bd872039703b87"
LABELS = ("full", "cold_ids", "half_ids", "partial_ids", "warm_ids", "warm_full")
SHIFTS = (0, 1, 5, 2, 4, 3)


def need(ok, name):
    if not ok:
        raise ValueError(name)


def sha(file):
    return sha256(file.read_bytes()).hexdigest()


def natural(x):
    return type(x) is int and x >= 0


def sizes(n, hits, compact):
    need(natural(n) and n <= 256 and natural(hits) and hits <= n and type(compact) is bool, "parameters")
    missing = n-hits if compact else 0
    offer = 4 + 49508 + (32 if compact else 201)*n
    request = 3 + 2*missing if missing else 0
    reply = 4 + 201*missing if missing else 0
    return [offer, request, reply, 41]


def check(row, mode, n, original):
    m, prefed, pre_ns, pre_cpu, wall, cpu, total, heights, log = row
    need(all(natural(x) for x in row[:7]) and m == mode and wall*cpu > 0, "measurement")
    hits = [0, 0, n//2, n*15//16, n, n][mode]
    compact = 1 <= mode <= 4
    need(prefed == (12+201*10*hits if hits else 0), "prefeed")
    need(len(heights) == len(log) == 16 and total == sum(original), "blocks")
    for h, (observed, frame) in enumerate(zip(heights, log), 1):
        load = n if h <= 10 else 0
        known = hits if load else 0
        need(all(natural(x) for x in observed+frame), "frame counters")
        need(frame[:4] == sizes(load, known, compact) and len(frame) == 5 and frame[-1] > 0, "packet")
        need(observed == [load-known if compact else 0, max(h-6, 0)*n], "receipt")
    need(sum(line[4] for line in log) <= wall, "elapsed")
    relay = sum(sum(line[:4]) for line in log)
    rounds = sum(1 for line in log if line[1] > 0)
    return dict(prefeed=prefed, relay=relay, total=prefed+relay, repairs=rounds, prefed_transactions=hits*10,
                missing=sum(item[0] for item in heights), confirmed=10*n), (wall, wall+pre_ns, cpu, cpu+pre_cpu)


def evaluate(path, retained=True):
    if retained:
        need(sha(path/"receipts.json") == PIN, "original build record")
    meta = json.loads((path/"receipts.json").read_bytes())
    prev = json.loads((HERE.parent/"confirmation_work_windows/observations/receipts.json").read_bytes())
    inp = meta["inputs"]
    need(inp["caller"] == sha(HERE/"observer.rs") and inp["driver"] == sha(HERE/"native.py"), "source")
    need(inp["build_helper"] == HELPER == sha(HERE.parent/"confirmation_native_schedule/run.py"), "build")
    need(inp["pins"] == prev["inputs"]["pins"] and all(sha(ROOT/k) == v for k, v in inp["pins"].items()),
         "source inputs")
    need(meta["node_profile"] == prev["node_profile"] and meta["cargo"] == prev["cargo"], "profile")
    if retained:
        need(meta["linked_sha256"] == prev["linked_sha256"], "linked inputs")
    need(len(meta["runs"]) == len(ORDER) == 12, "complete")
    data = {64: [], 256: []}
    totals = {}
    balance = Counter()
    for i, key in enumerate(ORDER):
        p = path/f"trial-{i}.json"
        n, r, ids, trials = json.loads(p.read_bytes())
        need(meta["runs"][i] == dict(stdout=sha(p), exit=0), "receipt digest")
        need((n, r) == key and len(trials) == 6, "trial")
        reference = json.loads((HERE.parent/f"history_prefetch/trace-{n}.json").read_bytes())
        need(ids == reference["ids"] and reference["sizes"] == [49508+201*n]*10+[49508]*6, "source history")
        times = {}
        for col, record in enumerate(trials):
            mode = (r+SHIFTS[col]) % 6
            balance[n, mode, col] += 1
            counts, times[mode] = check(record, mode, n, reference["sizes"])
            need(totals.setdefault((n, mode), counts) == counts, "inconsistent volumes")
        data[n].append(times)
    need(len(balance) == 72 and set(balance.values()) == {1}, "balance")
    out = {}
    for n, cases in data.items():
        info = {}
        for mode, name in enumerate(LABELS):
            counts = totals[n, mode]
            savings = totals[n, 0]["relay"]-counts["relay"]
            info[name] = dict(**counts, saved_after_prefeed=savings,
                              full_minus_total=totals[n, 0]["total"]-counts["total"])
            for j, label in enumerate(("relay_ns", "all_ns", "relay_cpu_ns", "all_cpu_ns")):
                x = [o[mode][j] for o in cases]
                y = [o[0][j] for o in cases]
                info[name][label] = dict(median=median(x), faster=sum(a < b for a, b in zip(x, y)),
                                         pct_control=round(median(100*a/b for a, b in zip(x, y)), 3))
        out[str(n)] = info
    return dict(runs=72, populated_per_run=10, drain_per_run=6, histories=2,
                production=False, transport="loopback experiment", observations=out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--observations", type=Path)
    args = p.parse_args()
    print(json.dumps(evaluate(args.observations or HERE/"observations", args.observations is None),
                     sort_keys=True, indent=2))
