"""Verify retained confirmations and compare schedules under observed work on a fixed branch."""
import argparse
from bisect import bisect_left
from collections import Counter
from hashlib import sha256
from heapq import heappop, heappush
from itertools import accumulate
import json
from pathlib import Path
import re

from native import ORDER, HELPER

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CLOCK = {"even": [10]*5, "pulse": [5, 20, 5, 20, 10], "graded": [8, 6, 15, 20, 10]}
PIN = "f3b65abeb43b61b80e2733446f74b86ddf470e59d1fa9abc8a04de9a04dc709b"


def ensure(ok, name):
    if not ok:
        raise ValueError(name)


def natural(n):
    return type(n) is int and n >= 0


def online(steps, populated, depth=6, mult=6):
    """First possible height by inclusion, or None. At most one new row per height."""
    ensure(natural(populated) and natural(depth) and natural(mult), "input")
    ans, queue, totals, heap = [None]*populated, [], 0, []
    for h, w in enumerate(steps, 1):
        ensure(natural(w) and w > 0, "increment")
        totals += w
        if h <= populated:
            queue.append(totals + mult*w)
        j = h-depth
        if 1 <= j <= populated:
            heappush(heap, (queue[j-1], j))
        while heap and heap[0][0] <= totals:
            _, included = heappop(heap)
            ans[included-1] = h
    ensure(len(queue) == populated, "missing inclusion")
    return ans


def oracle(steps, n, d=6, m=6):
    prefix = list(accumulate(steps, initial=0))
    out = []
    for j in range(1, n+1):
        need = prefix[j] + m*steps[j-1]
        h = max(j+d, bisect_left(prefix, need))
        out.append(h if h < len(prefix) else None)
    return out


def inspect(blocks, case):
    ensure(len(blocks) == 80 and case in CLOCK, "clock")
    times, work, totals, tips = [0], [0], [0], set()
    active, first, early, late = [], [None]*64, [], []
    rows = links = 0
    for h, row in enumerate(blocks, 1):
        height, when, unit, total, tip, observations = row
        ensure(all(natural(n) for n in (height, when, unit, total)) and unit > 0, "fields")
        ensure(h == height and times[-1]+CLOCK[case][(h-1)//16] == when, "time")
        ensure(total == totals[-1]+unit, "cumulative")
        ensure(re.fullmatch("[0-9a-f]{64}", tip) and tip not in tips, "block")
        tips.add(tip)
        work.append(unit)
        times.append(when)
        totals.append(total)
        if h <= 64:
            active.append(h)
        ensure(len(active) == len(observations), "coverage")
        rows += len(active)
        links += h if active else 0
        carry = []
        for j, seen in zip(active, observations):
            delta, needed = total-totals[j], 6*work[j]
            confirmed = h-j >= 6 and delta >= needed
            ensure(all(natural(n) for n in seen) and seen == [j, delta, needed, int(confirmed)], "row")
            if h-j == 5 and delta >= needed:
                early.append(j)
            if h-j == 6 and delta < needed:
                late.append(j)
            if confirmed:
                first[j-1] = h
            else:
                carry.append(j)
        active = carry
    ensure(not active and None not in first, "end of observation")
    ensure(online(work[1:], 64) == first == oracle(work[1:], 64), "eligibility")
    lag = [h-j for j, h in enumerate(first, 1)]
    elapsed = sorted(times[h]-times[j] for j, h in enumerate(first, 1))
    fifo = list(accumulate(first, max))
    poll = Counter(h for j, end in enumerate(first, 1) for h in range(j+6, end+1))

    def plan(data):
        return dict(calls=len(data), rows=sum(data.values()), links=sum(data), peak=max(data.values()))

    return dict(work_by_start=[[i, v] for i, v in enumerate(work) if i and v != work[i-1]],
                recorded=dict(observations=rows, links=links, credit=totals[-1],
                              first_heights=first, first_depth_histogram=dict(sorted(Counter(lag).items())),
                              met_work_at_five=early, short_at_six=late, last_confirmation=max(first),
                              p95_logical_seconds=elapsed[60], max_logical_seconds=max(elapsed)),
                counterfactual=dict(poll_after_six=plan(poll), exact=plan(Counter(first)), fifo=plan(Counter(fifo)),
                                    fifo_delays=[[j, wait-h] for j, (h, wait) in enumerate(zip(first, fifo), 1)
                                                 if wait > h]))


def sha(file):
    return sha256(file.read_bytes()).hexdigest()


def check(path, retained):
    receipt = path / "receipts.json"
    if retained:
        ensure(sha(receipt) == PIN, "retained receipt")
    meta = json.loads(receipt.read_bytes())
    pin = meta["inputs"]
    ensure(sha(HERE/"native.py") == pin["driver"] and sha(HERE/"observer.rs") == pin["caller"], "caller")
    ensure(sha(HERE.parent/"confirmation_native_schedule/run.py") == HELPER == pin["build_helper"], "helper")
    ensure(len(pin["pins"]) == 6 and all(sha(ROOT/k) == v for k, v in pin["pins"].items()), "dependencies")
    cfg = json.loads((ROOT/"config/pon/devnet-v1.json").read_bytes())
    ensure(cfg["not_mainnet"] and [cfg[k] for k in ("confirmation_depth", "confirmation_work_multiplier",
                                                 "retarget_interval", "target_spacing_seconds")] == [6, 6, 16, 10],
           "development parameters")
    ensure(len(meta["runs"]) == len(ORDER), "runs")
    records, bodies = {}, {}
    for i, (owner, case) in enumerate(ORDER):
        filename = path/f"trial-{i}.json"
        ensure(meta["runs"][i] == dict(clock=case, owner=owner, exit=0, stdout=sha(filename)), "order")
        b = filename.read_bytes()
        ensure(bodies.setdefault(case, b) == b, "owner agreement")
        records[case] = inspect(json.loads(b), case)
    return dict(paths=records, native_runs=len(ORDER), production=False, independent_histories=False)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--observations", type=Path, help="optional freshly collected directory")
    args = p.parse_args()
    records = check(args.observations or HERE/"observations", args.observations is None)
    print(json.dumps(records, indent=2, sort_keys=True))
