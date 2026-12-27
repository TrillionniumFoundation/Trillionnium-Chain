"""Read the failed disk growth run and the separate preallocated success."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from resource_run import HERE,read,sha,unpack,parts,need,capacity,GATE,GATE_DIGEST,source
TRIAL=HERE.parent/"v10b_growth_cold"/"execution.json"


def interrupted(row,root=None):
    ref=read(TRIAL)
    r,c=row["result"],row["checked"]
    need(r["test"]==ref["gate"]["test"] and c["exe"]==ref["binary_sha256"],"growth selector")
    need(c["systemd_exit"]==c["reader_exit"]==1 and c["reader"] is None and r["exit"]==101,"failed result")
    original=read(HERE/"preallocated.json")
    target=original["result"]
    need(r["limits"]==target["limits"]=={"cpu.max":"25000 100000","memory.max":"2147483648",
         "memory.swap.max":"0","pids.max":"256"} and r["same_cgroup"] is True,"readback")
    need(c["settings"]==dict(original["checked"]["settings"],RuntimeMaxSec="17200s"),"same caps")
    raw=unpack(row["log"])
    text=raw.decode()
    need(sha(raw)==c["sha256"] and text.count("running 1 test\n")==text.count("test result:")==1 and
         "test "+r["test"]+" ... " in text and "test result: FAILED. 0 passed; 1 failed;" in text and
         "code: DiskFull" in text and "database or disk is full" in text and
         "native-growth-reference " not in text,"observed disk failure")
    if root is not None:
        need(sha((root/GATE).read_bytes())==GATE_DIGEST,"checker identity")
        with tempfile.TemporaryDirectory()as d:
            log=Path(d)/"raw.log"
            log.write_bytes(raw)
            reader=subprocess.run([sys.executable,"-B",GATE,log,"--test",r["test"]],cwd=root,capture_output=True)
            need(reader.returncode==1,"source checker must decline")
    def progress(s):
        return [json.loads(v.split("native-growth-progress ")[1]) for v in s.splitlines()
                if "native-growth-progress " in v]
    actual=progress(text)
    need(len(actual)==12 and actual==progress(ref["transcript"])[:12],"known prefix")
    events=parts(unpack(row["events"]))
    lines=raw.splitlines(keepends=True)
    ids=[i for i,line in enumerate(lines)if b"native-growth-progress "in line or b"test result:"in line]
    need([m["index"] for m in events]==ids and all(m["bytes"]==len(lines[m["index"]])for m in events),
         "all markers")
    points=[(0,r["before"])]+[(e["elapsed_ns"],e["resources"])for e in events]+[(r["elapsed_ns"],r["after"])]
    for (a,x),(b,y) in zip(points,points[1:]):
        need(a<b and x["cpu"]["usage_usec"]<=y["cpu"]["usage_usec"],"clocks")
        need(x["mem"]["memory.peak"]<=y["mem"]["memory.peak"]<=2**31,"peak")
        for v in (x,y):
            need(v["memory_events"]["oom"]==v["memory_events"]["oom_kill"]==0 and
                 0<v["mem"]["memory.current"]<=v["mem"]["memory.peak"],"memory")
    need(all(m["on_disk"]>0 for m in events[:-1]) and events[-1]["on_disk"] is None,"sampled allocations")
    return dict(marker=actual[-1],scratch_at_marker=events[-2]["on_disk"],markers=len(actual),
                elapsed_ns=r["elapsed_ns"],cpu_us=r["after"]["cpu"]["usage_usec"]-r["before"]["cpu"]["usage_usec"],
                peak_bytes=r["after"]["mem"]["memory.peak"],selector_539="FAIL_DISK_FULL",
                cold_reopen_observed=False,eligibility=False)


def report(root=None):
    row=read(HERE/"preallocated.json")
    data=capacity(row,root)
    need(read(HERE/"summary.json")==data,"capacity replay")
    fail=interrupted(read(HERE/"interrupted.json"),root)
    # Optimistic disjoint-time sensitivity, all other costs held fixed.
    seconds=data["original"]["total_seconds"]
    phases=data["original"]["phases_seconds"]
    benefit=[]
    for group in (["validator_admit"],["validator_admit","validator_activate"]):
        total=sum(phases[n]for n in group)
        need(0<total<seconds,"disjoint timers")
        benefit.append(dict(phases=group,share=round(total/seconds,8),
                simultaneous_double_speed_s=round(seconds-total/2,6),
                all_cost_removed_floor_s=round(seconds-total,6)))
    return dict(quarter_core_preallocated=data["service"],growth=fail,sensitivity=benefit,
                success_scope="463 only",global_qualification="HOLD_NO_GO")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path)
    opt=p.parse_args()
    print(json.dumps(report(opt.source),indent=2,sort_keys=True))
