"""Three-way local diagnostic paired CLI resource observation. No activation."""
from __future__ import annotations
import argparse, hashlib, itertools, json, math, os, statistics
from pathlib import Path
from collections import Counter
from hia.tests import measure_bench_profile_report_cli as prior

PROFILES = ("rust-v1", "selfhost-linux-x64-v1", "selfhost-linux-x64-report-v1")
LABELS = ("original", "epoch_only", "full_report")
ORDERS = tuple(itertools.permutations(PROFILES))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def observe(binary, workload, strategy, n, repeats, profile):
    # Reuse prior exact process timing, command, input and persisted fixed-point
    # readback. Extra byte hashes occur AFTER its wait4 interval, in the parent.
    original = prior.readback
    captured = {}
    def readback(stdout):
        fields, size = original(stdout)
        rendered = dict(line.split("=",1) for line in stdout.decode("utf-8").splitlines()[1:])
        artifact = Path(rendered["profile.report.path"])
        raw = artifact.read_bytes()
        if len(raw) != size:
            raise ValueError("persisted byte readback extent changed")
        captured.update(stdout_sha256=sha(stdout), persisted_sha256=sha(raw),
                        stable_fields_sha256=sha(json.dumps(fields,sort_keys=True,separators=(",",":")).encode()))
        return fields,size
    prior.readback = readback
    try:
        fields, metrics = prior.observe(binary, workload, strategy, n, repeats, profile)
    finally:
        prior.readback = original
    if set(captured)!={"stdout_sha256","persisted_sha256","stable_fields_sha256"}:
        raise ValueError("missing genuine persisted readback")
    return fields, metrics | captured


def compare(rows, selected):
    return {metric: {
        "paired_ratio": prior.summary([r[selected][metric] / r["original"][metric] for r in rows]),
        "greater":sum(r[selected][metric]>r["original"][metric] for r in rows),
        "equal":sum(r[selected][metric]==r["original"][metric] for r in rows),
        "less":sum(r[selected][metric]<r["original"][metric] for r in rows)}
        for metric in ("cpu_ns","wall_ns","max_rss_kib")}


def main(binary,output):
    binary=Path(binary).resolve(strict=True); output=Path(output).absolute()
    if output.exists():raise ValueError("fresh output required")
    affinity=os.sched_getaffinity(0); cpu=min(affinity); os.sched_setaffinity(0,{cpu})
    rows=[]
    try:
        for rep in range(3):
            for workload in ("classic","mixed","hot-streak"):
                for strategy in ("original","footprint-desc","write-first","write-last","hot-bucket-interleave","auto-adaptive","aggressive-greedy"):
                    for n,repeats in ((65,0),(513,1)):
                        order=ORDERS[len(rows)%len(ORDERS)]
                        # Each triplet receives the same executable, CPU, options
                        # and input; all six permutations occur seven times per rep.
                        results={p:observe(binary,workload,strategy,n,repeats,p) for p in order}
                        if not all(results[p][0]==results[PROFILES[0]][0] for p in PROFILES):
                            raise ValueError("stable original/epoch/full field parity mismatch")
                        rows.append(dict(rep=rep,workload=workload,strategy=strategy,txs=n,repeats=repeats,
                                         order=[LABELS[PROFILES.index(p)] for p in order],
                                         **{label:results[profile][1] for label,profile in zip(LABELS,PROFILES)}))
    finally:
        os.sched_setaffinity(0,affinity)
    counts=Counter(tuple(r["order"]) for r in rows)
    if len(rows)!=126 or sorted(counts.values())!=[21]*6 or any(
           sorted(Counter(tuple(r["order"]) for r in rows if r["rep"]==k).values())!=[7]*6 for k in range(3)):
        raise ValueError("unbalanced paired observation roster")
    report=dict(schema="trnm.bench.profile-report.three-profile-ordinary-cli-cost.v2",
                binary_sha256=sha(binary.read_bytes()),
                original_two_cell_observer_sha256=sha(Path(prior.__file__).read_bytes()),
                measurements="wait4 per-process user+system CPU, monotonic process wall, Linux max RSS; all six balanced orders; identical single CPU affinity; process startup, original scheduler, actual persistence included",
                three_profile_rows=len(rows), distinct_workloads=42, actual_processes=len(rows)*3,
                order_counts={",".join(k):v for k,v in sorted(counts.items())},
                persisted_each_exact_original_fixed_point=True,stable_fields_match=True,
                volatile_fields=sorted(prior.VOLATILE),qualification=False,rows=rows,
                summary={label:{k:prior.summary([r[label][k] for r in rows]) for k in ("cpu_ns","wall_ns","max_rss_kib","persisted_bytes")} for label in LABELS},
                paired_comparison={label:compare(rows,label) for label in LABELS[1:]})
    with output.open("x") as f:f.write(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k!="rows"},sort_keys=True))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--binary",required=True);p.add_argument("--output",required=True);a=p.parse_args();main(a.binary,a.output)
