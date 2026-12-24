"""Paired local diagnostic CLI resource observations; no service qualification."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import tempfile
import time

KEY = "TRNM_BENCH_PROFILE_EPOCH_TEXT_PROFILE"
PROFILES = ("rust-v1", "selfhost-linux-x64-report-v1")
VOLATILE = {"elapsed_ms", "profile.report.elapsed_ms", "profile.report.capture_started_at_epoch",
            "profile.report.capture_started_at_iso", "profile.report.capture_stamp",
            "profile.report.capture_stamp_epoch", "profile.report.path", "profile.report.artifact_basename"}

def readback(stdout):
    text=stdout.decode("utf-8")
    fields=dict(line.split("=",1) for line in text.splitlines()[1:])
    if "profile.report.persist_error" in fields:
        raise ValueError("ordinary report selection refused")
    p=Path(fields["profile.report.path"])
    assert p.name==f'executor-profile-summary-{int(fields["profile.report.capture_started_at_epoch"])}.txt'
    assert p.name==fields["profile.report.artifact_basename"]
    counters=(0,0)
    while True:
        candidate=(text+f"profile.report.output_line_count={counters[0]}\nprofile.report.output_bytes={counters[1]}\n").encode()
        next_counts=(candidate.count(b"\n"),len(candidate))
        if next_counts==counters:break
        counters=next_counts
    assert p.read_bytes()==candidate
    assert fields["elapsed_ms"]==fields["profile.report.elapsed_ms"]
    return {k:v for k,v in fields.items() if k not in VOLATILE}, len(candidate)

def observe(binary, workload,strategy,n,repeats,profile):
    env=os.environ.copy();env[KEY]=profile
    args=[str(binary),"--workload",workload,"--strategy",strategy,"--txs",str(n),"--keys","9",
          "--read-fanout","4","--write-every","3","--determinism-repeats",str(repeats),"--profile"]
    with tempfile.TemporaryFile() as stdout,tempfile.TemporaryFile() as stderr:
        start=time.monotonic_ns()
        proc=subprocess.Popen(args,env=env,stdout=stdout,stderr=stderr)
        _,status,usage=os.wait4(proc.pid,0)
        end=time.monotonic_ns()
        proc.returncode=os.waitstatus_to_exitcode(status)
        assert proc.returncode==0
        stdout.seek(0);stderr.seek(0)
        assert not stderr.read()
        stable,size=readback(stdout.read())
    return stable,dict(cpu_ns=round((usage.ru_utime+usage.ru_stime)*1e9),
                    wall_ns=end-start,max_rss_kib=usage.ru_maxrss,persisted_bytes=size)

def summary(values):
    a=sorted(values)
    return dict(p50=statistics.median(a),p95=a[math.ceil(0.95*len(a))-1],min=a[0],max=a[-1])

def main(binary,output):
    binary=Path(binary).resolve(strict=True)
    affinity=os.sched_getaffinity(0)
    cpu=min(affinity)
    os.sched_setaffinity(0,{cpu})
    rows=[]
    try:
        for rep in range(3):
            for workload in ("classic","mixed","hot-streak"):
                for strategy in ("original","footprint-desc","write-first","write-last","hot-bucket-interleave","auto-adaptive","aggressive-greedy"):
                    for n,repeats in ((65,0),(513,1)):
                        results={}
                        for profile in (PROFILES if len(rows)%2==0 else PROFILES[::-1]):
                            results[profile]=observe(binary,workload,strategy,n,repeats,profile)
                        assert results[PROFILES[0]][0]==results[PROFILES[1]][0]
                        rows.append(dict(rep=rep,workload=workload,strategy=strategy,txs=n,repeats=repeats,
                                         original=results[PROFILES[0]][1],selected=results[PROFILES[1]][1]))
    finally:
        os.sched_setaffinity(0,affinity)
    report=dict(schema="trnm.bench.profile-report.ordinary-cli-cost.v1",
                binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
                measurements="wait4 per-process user+system CPU, monotonic process wall, Linux max RSS; paired alternating order, single identical CPU affinity",
                includes_process_start_scheduler_original_Rust_lines_HIA_candidate_and_actual_write=True,
                pairs=len(rows),persisted_exact_bytes=True,stable_fields_match=True,
                qualification=False,rows=rows,summary={profile:{k:summary([r[profile][k] for r in rows]) for k in ("cpu_ns","wall_ns","max_rss_kib")} for profile in ("original","selected")})
    Path(output).write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k!="rows"},sort_keys=True))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--binary",required=True);p.add_argument("--output",required=True)
    args=p.parse_args();main(args.binary,args.output)
