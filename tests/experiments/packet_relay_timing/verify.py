"""Reconcile each direction and clock in the stop-and-wait relay experiment."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from statistics import median
from pathlib import Path

from native import HERE, ROOT, HELPER, ORDER

PIN = "fd26cf6f734e855cbe0651ab9f3949ce9db3c612c1c5650487c32ce74fe5697d"
N = 256
KNOWN = (0, 0, 240, 240, 256, 256)
SHIFTS = (0, 1, 5, 2, 4, 3)
BYTE_NS = 100


def need(ok, description):
    if not ok:
        raise ValueError(description)


def natural(x):
    return type(x) is int and x >= 0


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def cost(n, hits, compact):
    need(natural(n) and n <= N and natural(hits) and hits <= n and type(compact) is bool, "roster")
    miss = n - hits if compact else 0
    return [49512 + (32 if compact else 201)*n, 3+2*miss if miss else 0,
            4+201*miss if miss else 0, 41]


def floor(rtt_ms, nbytes):
    need(natural(nbytes) and rtt_ms in (1, 8), "link")
    return rtt_ms * 500000 + BYTE_NS * nbytes if nbytes else 0


def frames(traces, index, expected, rtt, elapsed):
    # Alternate outgoing and returning frames, omitting unused repair turns.
    items = []
    for length in expected:
        need(length > 0, "empty frame")
        trace = traces[len(items) % 2]
        need(index + len(items)//2 < len(trace), "incomplete trace")
        item = trace[index + len(items)//2]
        need(len(item) == 3 and all(natural(x) for x in item), "delay tuple")
        need(item[:2] == [length, floor(rtt, length)] and item[2] >= item[1], "service floor")
        items.append(item)
    need(sum(x[2] for x in items) <= elapsed, "sequential holds within elapsed")
    return index + len(items)//2, items


def trial(row, mode, rtt):
    m, pre, pre_ns, pre_cpu, wall, cpu, total, heights, log, out, back = row
    need(m == mode and all(natural(x) for x in row[:7]) and wall*cpu > 0, "positive clocks")
    need(total == 16*49508 + 10*N*201 and len(log) == len(heights) == 16, "complete original")
    hits = KNOWN[mode]
    compact = bool(mode % 2)
    need(pre == (12 + 2010*hits if hits else 0), "cache fill")
    index = 0
    holds = []
    if pre:
        index, _ = frames([out, back], index, [pre-8, 8], rtt, pre_ns)
    for h, (obs, frame) in enumerate(zip(heights, log), 1):
        need(len(frame) == 5 and all(natural(x) for x in frame+obs), "counters")
        n, known = (N, hits) if h <= 10 else (0, 0)
        need(frame[:4] == cost(n, known, compact), "frame charges")
        need(obs == [n-known if compact else 0, max(h-6, 0)*N], "receipt progression")
        index, group = frames([out, back], index, [x for x in frame[:4] if x], rtt, frame[4])
        holds.extend(group)
    need(index == len(out) == len(back), "no extra frames")
    need(sum(v[-1] for v in log) <= wall, "wall clock coverage")
    post = sum(row[0] for row in holds)
    scheduled = sum(x[1] for x in holds)
    actual = sum(x[2] for x in holds)
    return dict(pre=pre, post=post, both=pre+post, after_ns=wall, total_ns=wall+pre_ns,
                requested_ns=scheduled, measured_ns=actual, residual_ns=wall-actual,
                frames=len(holds), after_cpu_ns=cpu, total_cpu_ns=cpu+pre_cpu)


def compare(pairs, left, right):
    # Negative deltas favor the identifier path (right).
    def diff(q):
        return [b[right][q]-b[left][q] for b in pairs]
    result = {}
    for key in ("pre", "post", "both", "frames", "requested_ns"):
        values = diff(key)
        need(len(set(values)) == 1, "identical schedule")
        result[key] = values[0]
    for key in ("after_ns", "total_ns", "measured_ns", "residual_ns", "after_cpu_ns", "total_cpu_ns"):
        values = diff(key)
        result[key] = dict(median=median(values), low=min(values), high=max(values),
                           lower=sum(v < 0 for v in values))
    return result


def examine(path, retained=True):
    if retained:
        need(sha(path/"receipts.json") == PIN, "receipt")
    meta = json.loads((path/"receipts.json").read_bytes())
    ref = json.loads((HERE.parent/"packet_relay_cost/observations/receipts.json").read_bytes())
    inp = meta["inputs"]
    need(inp["caller"] == sha(HERE/"observer.rs") and inp["driver"] == sha(HERE/"native.py"), "source")
    need(inp["build_helper"] == HELPER == sha(HERE.parent/"confirmation_native_schedule/run.py"), "helper")
    need(inp["pins"] == ref["inputs"]["pins"] and all(sha(ROOT/k) == v for k,v in inp["pins"].items()), "pins")
    need(meta["node_profile"] == ref["node_profile"] and meta["flags"] == ref["flags"], "profile")
    if retained:
        for k in ("linked_sha256","rustc","cargo","transfer_source_sha256"):
            need(meta[k] == ref[k], "matched input "+k)
    ids = json.loads((HERE.parent/"history_prefetch/trace-256.json").read_bytes())["ids"]
    need(len(meta["runs"]) == len(ORDER) == 12, "roster")
    groups = {1: [], 8: []}
    balance = Counter()
    for i, key in enumerate(ORDER):
        p = path/f"trial-{i}.json"
        rtt, rotation, observed, rows = json.loads(p.read_bytes())
        need(meta["runs"][i] == dict(stdout=sha(p), exit=0), "stdout")
        need((rtt, rotation) == key and ids == observed and len(rows) == 6, "history")
        samples = {}
        for column, row in enumerate(rows):
            m = (rotation + SHIFTS[column]) % 6
            samples[m] = trial(row, m, rtt)
            balance[rtt,m,column] += 1
        groups[rtt].append(samples)
    need(len(balance) == 72 and set(balance.values()) == {1}, "balanced order")
    report = {}
    for rtt, records in groups.items():
        arms = []
        for m in range(6):
            times = {q: median(s[m][q] for s in records) for q in records[0][m]}
            arms.append(dict(mode=m, compact=bool(m%2), known=KNOWN[m], medians=times))
        pairs = {f"{j}-{i}":compare(records,i,j) for i,j in [(0,1),(2,3),(4,5),(0,3),(0,5)]}
        report[rtt] = dict(arms=arms, differences=pairs)
    return dict(artificial_link=True, data_Bps=10000000, rtt_ms=report,
                processes=12, histories=1, receives=72, confirmed_per_run=2560,
                finality=False, qualified_throughput=None, production=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--observations", type=Path)
    args = cli.parse_args()
    print(json.dumps(examine(args.observations or HERE/"observations", args.observations is None),
                     indent=2, sort_keys=True))
