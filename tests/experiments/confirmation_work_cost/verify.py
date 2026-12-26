"""Reconstruct every stdout and compare paired local read costs with no dropping of slow runs."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import accumulate
import json
from pathlib import Path
from statistics import median
import subprocess
import sys

from native import CLOCKS, ORDER, OWNERS, HELPER

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OTHER = HERE.parent / "confirmation_work_windows"
PIN = "6468c3c50b455c61f2c1b460a76639a2356a5754fe940f29a74fab7855a886b1"
NAMES = ("poll", "heap", "fifo", "stats_heap")


def ensure(cond, label):
    if not cond:
        raise ValueError(label)


def digest(data):
    return sha256(data).hexdigest()


def dump(o):
    return json.dumps(o, sort_keys=True, indent=2)+"\n"


def schedule(first, mode):
    finish = list(accumulate(first, max)) if mode == "fifo" else first[:]
    poll = mode == "poll"
    heights = Counter(h for j, end in enumerate(finish, 1)
                      for h in range(j+6 if poll else end, end+1))
    return [len(heights), sum(heights.values()), sum(heights),
            max(finish) if mode == "stats_heap" else 0], finish


def base():
    out = subprocess.check_output([sys.executable, "-B", "verify.py"], cwd=OTHER)
    ensure(out == (OTHER/"summary.json").read_bytes(), "baseline")
    summary = json.loads(out)["paths"]
    refs = {}
    for i, clock in enumerate(CLOCKS):
        rows = json.loads((OTHER/f"observations/trial-{2*i}.json").read_bytes())
        refs[clock] = [r[4] for r in rows], summary[clock]["recorded"]["first_heights"]
    return refs


def verify_row(entry, reference, expected, receipt):
    owner, clock, rotation, tips_hash, rows = entry
    tips, first = reference
    ensure(type(rotation) is int and (owner, clock, rotation) == expected, "trial order")
    ensure(tips_hash == digest(dump(tips).encode()), "same tips")
    ensure(len(rows) == 4, "client count")
    raw = "["+json.dumps(tips)+"\n"
    for name, row in zip(NAMES, rows):
        ensure(len(row) == 7 and all(type(x) is int and x >= 0 for x in row[:6]+row[6]), "fields")
        counts, finish = schedule(first, name)
        ensure(counts == row[:4] and finish == row[-1], "schedule")
        ensure(min(row[4], row[5]) > 0, "timer")
        raw += ",["+",".join(map(str, row[:6]))+","+json.dumps(row[6])+"]\n"
    ensure(receipt == dict(exit=0, stdout=digest((raw+"]\n").encode())), "raw stdout")
    return rows


def summarize(block):
    out = {}
    for col, label in [(4, "cpu"), (5, "wall")]:
        values = list(zip(*[[row[col] for row in obs] for obs in block]))
        ctrl = values[0]
        out[label] = {k: dict(median_ns=median(v), faster=sum(a < b for a, b in zip(v, ctrl)),
                              median_pct_poll=round(median(100*a/b for a, b in zip(v, ctrl)), 3),
                              median_saved_ns=median(b-a for a, b in zip(v, ctrl)))
                      for k, v in zip(NAMES, values)}
    return dict(pairs=len(block), **out)


def check(path, retained=True):
    buf = (path/"receipts.json").read_bytes()
    if retained:
        ensure(digest(buf) == PIN, "original receipt")
    meta = json.loads(buf)
    ref = json.loads((OTHER/"observations/receipts.json").read_bytes())
    refs = base()
    inp = meta["inputs"]
    ensure(inp["pins"] == ref["inputs"]["pins"] and inp["build_helper"] == HELPER, "same source")
    for k, file in [("driver", "native.py"), ("caller", "observer.rs")]:
        ensure(inp[k] == digest((HERE/file).read_bytes()), "driver")
    ensure(meta["node_profile"] == ref["node_profile"] and meta["cargo"] == ref["cargo"], "profile")
    if retained:
        ensure(meta["linked_sha256"] == ref["linked_sha256"], "same linked libraries")
    ensure(len(meta["runs"]) == len(ORDER) == 48, "runs")
    groups = {(clock, owner): [] for clock in CLOCKS for owner in OWNERS}
    for r in range(8):
        trials = json.loads((path/f"trial-{r}.json").read_bytes())
        ensure(len(trials) == 6, "round")
        for n, run in enumerate(trials):
            i = r*6+n
            owner, clock, rot = ORDER[i]
            ensure(rot == r, "rotation")
            group = groups[clock, owner]
            group.append(verify_row(run, refs[clock], ORDER[i], meta["runs"][i]))
    out = {}
    for clock in CLOCKS:
        arms = [groups[clock, o] for o in OWNERS]
        ensure(all(len(rows) == 8 for rows in arms), "complete groups")
        both = arms[0]+arms[1]
        out[clock] = dict(all_owners=summarize(both),
                          owners={o: summarize(groups[clock, o]) for o in OWNERS},
                          counts={k: schedule(refs[clock][1], k)[0] for k in NAMES})
    return dict(histories=3, processes=48, per_process_policies=4, clocks=out, production=False)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--observations", type=Path)
    a = p.parse_args()
    print(dump(check(a.observations or HERE/"observations", a.observations is None)), end="")
