"""Preserve original opt-in controls and cgroup measurements without machine paths."""
import argparse
import base64
import json
from pathlib import Path
import sys
import zlib

D=Path(__file__).resolve().parent
sys.path[:0]=[str(D.parent/x) for x in ("v10b_release_capacity","v10b_workspace_cpu")]
import verify as prior
from capture import seal,sha,need,read
PLAN=[[454,100],[459,100],[459,25],[454,25],[454,25],[459,25],[459,100],[454,100],[454,25],[459,25],[459,100],[454,100],[454,100],[459,100],[459,25],[454,25]]
PILOTS=[("v10b-large-a-454",454,25),("v10b-large-b-454",454,25),("v10b-large-b-459",459,25)]
TABLE=PILOTS+[("v10b-paired-account-a/row-"+str(i),c,p)for i,(c,p)in enumerate(PLAN)]
RAW,META=prior.read()
TYPE={454:"verify",459:"roots"}
TIME={"elapsed_ns","thread_cpu_ns","warm_p50_ns","warm_p99_ns","warm_max_ns","cold_elapsed_ns"}


def compact(row):
    return json.dumps(row,sort_keys=True,separators=(",",":"))+"\n"


def parts(raw):
    return [json.loads(k)for k in raw.splitlines()]


def without_clock(rows):
    return [{k:v for k,v in x.items()if k not in TIME}for x in rows]


def unpack(record):
    b=zlib.decompress(base64.b64decode(record["data"],validate=True))
    need(record["size"]==len(b) and record["sha256"]==sha(b),"original bytes")
    return b


def gather(source,out):
    out.mkdir()
    for i,(tag,index,pct) in enumerate(TABLE):
        root=source/tag
        report=read(root/"checked.json")
        raw=root/"raw.log"
        need(sha(raw.read_bytes())==report["sha256"],"test log")
        row=dict(result=read(root/"result.json"),events=seal(root/"events.jsonl"),checked=report)
        if i==0:
            kept="new output directory required: NotPresent"
            need(raw.read_text().splitlines().count(kept)==1,"setup error")
            row["failed_before_measurement"]=kept
        else:
            row["log"]=seal(raw)
            row["events_native"]=seal(root/("cost/observations.jsonl"if index==454 else "root.jsonl"))
        (out/(str(i)+".json")).write_text(compact(row))


def service(obs,index,pct,success=True):
    checked=obs["checked"]
    r=obs["result"]
    if index==539:
        original=dict(name="store::growth_reference::tests::native_growth_reference_65537_signed_accounts_and_cold_reopen",
                      binary_sha256=META["463"]["binary_sha256"])
    else:
        original=META[str(index)]
    need(checked["exe"]==original["binary_sha256"] and r["test"]==original["name"],"test identity")
    need(r["same_cgroup"] is True and r["limits"]=={"cpu.max":str(1000*pct)+" 100000",
         "memory.max":"2147483648","memory.swap.max":"0","pids.max":"256"},"service readback")
    s=checked["settings"]
    need(s["MemoryMax"]=="2G" and s["MemorySwapMax"]=="0" and s["TasksMax"]=="256"
         and s["CPUQuota"]==str(pct)+"%" and s["CPUQuotaPeriodSec"]=="100ms" and s["Nice"]=="10"
         and s["NoNewPrivileges"]=="yes","requested service")
    begin,end=r["before"],r["after"]
    marks=parts(unpack(obs["events"]))
    prev=0
    charge=begin["cpu"]["usage_usec"]
    for item in marks:
        need(prev<item["elapsed_ns"]<=r["elapsed_ns"],"event clock")
        now=item["resources"]["cpu"]["usage_usec"]
        need(charge<=now<=end["cpu"]["usage_usec"],"charge progression")
        prev=item["elapsed_ns"]
        charge=now
    for m in [begin]+[k["resources"]for k in marks]+[end]:
        mem=m["mem"]
        need(0<mem["memory.current"]<=mem["memory.peak"]<=2**31 and 1<=mem["pids.current"]<=256,"memory")
        need(m["memory_events"]["oom"]==m["memory_events"]["oom_kill"]==0,"oom counts")
    def delta(k):
        return end["cpu"][k]-begin["cpu"][k]
    need(delta("usage_usec")>0 and delta("nr_periods")>=delta("nr_throttled")>=0,"accounting")
    if not success:
        need(r["exit"]==101 and checked["systemd_exit"]==checked["reader_exit"]==1 and
             checked["reader"] is None and obs["failed_before_measurement"]=="new output directory required: NotPresent"
             and index==454 and "events_native" not in obs,"startup")
        return
    need(r["exit"]==checked["systemd_exit"]==checked["reader_exit"]==0 and checked["reader"]==dict(
         executed_tests=1,result="PASS",scope="named-libtest-execution-only",test=r["test"]),"named result")
    log=unpack(obs["log"])
    lines=log.splitlines(keepends=True)
    need(sha(log)==checked["sha256"] and ("test "+r["test"]+" ... ").encode() in log and
         b"test result: ok. 1 passed; 0 failed; 0 ignored;" in log,"log")
    serial=[j for j,line in enumerate(lines)if len(line)>450 or any(value in line for value in
            (b"native-growth-progress ",b"native-growth-reference ",b"pon_capacity_phase_v1 ",b"test result:"))]
    need(serial==[x["index"] for x in marks] and all(x["bytes"]==len(lines[x["index"]])for x in marks),
         "exact service event positions")
    return dict(cpu_us=delta("usage_usec"),throttled=delta("nr_throttled"),periods=delta("nr_periods"),
                elapsed_ns=r["elapsed_ns"],peak_bytes=end["mem"]["memory.peak"])


def check(row,i):
    _,index,pct=TABLE[i]
    costs=service(row,index,pct,i!=0)
    if i==0:
        return
    rows=parts(unpack(row["events_native"]))
    need(without_clock(rows)==without_clock(parts(RAW[TYPE[index]])),"all non-time fields")
    if index==454:
        prior.account(rows)
        need(all(0<x["elapsed_ns"]for x in rows[1:-1]),"elapsed")
    else:
        prior.roots(rows)
        need(all(min(x["elapsed_ns"],x["thread_cpu_ns"])>0 for x in rows if x["kind"]=="root"),"elapsed")
    return i,index,pct,costs,rows


def load(folder=D/"observations"):
    need({f.name for f in folder.iterdir()}=={str(i)+".json" for i in range(len(TABLE))},"attempts")
    return [check(read(folder/(str(i)+".json")),i) for i in range(len(TABLE))][1:]


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path)
    p.add_argument("folder",type=Path)
    args=p.parse_args()
    if args.archive:
        gather(args.archive,args.folder)
    cases=load(args.folder)
    print("verified initial setup failure and",len(cases),"passes including two pilots")
