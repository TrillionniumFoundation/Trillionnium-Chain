"""Retain every receiver measurement. Identical replies are rejoined to the paired control."""
import argparse
import json
from pathlib import Path
import sys
import observer as o
import verify_native as orig
from verify_native import check, digest, compact

D=o.D
H=orig.v.prior
PLAN=[[64,0],[256,0],[256,110],[64,104],[64,110],[256,115],[256,120],[64,116],[64,122],[256,123],[256,126],[64,126],[64,126],[256,126],[256,123],[64,122],[64,116],[256,120],[256,115],[64,110],[64,104],[256,110],[256,0],[64,0]]
ROWS=[("pilot-b",64,16,9)]+[("q"+str(i),b,128,k) for i,(b,k) in enumerate(PLAN)]
ID="c3e9a752628f27fb294c402cd7dfa3023612e69d07cef3bed1f922a1472f98ed"


def read(path):
    return json.loads(path.read_bytes())


def original():
    seen={}
    for _,b,n,x in orig.read(o.prior.HERE/"observations"):
        check(seen.setdefault((b,n),x["responses"])==x["responses"],"pinned baseline")
    return seen


def header(a):
    prev=read(o.prior.HERE/"observations/full.json")["build"]
    check(a["original"]==o.prior.PIN and a["test"]==o.PIN==digest(o.generate()),"observer")
    check(a["build"]["binary"]==ID and all(prev[k]==a["build"][k]for k in
          ("revision","linked","rustc","profiles","cargo_json")),"matched original inputs")


def loaded(h):
    if h<=0:
        return 0
    return 10*(h//16)+min(10,h%16)


def offset(k):
    return loaded(k-5)+loaded(k-6)


def apply(raw,tag,payload,split=False):
    f=raw/(tag+".z64")
    if split:
        p=compact(payload)
        b=H.encode(p)
        check(H.decode(b)==p and len(b)<200000,"pack")
        f.write_bytes(b)
    else:
        return json.loads(H.decode(f.read_bytes()))


def resources(r,lo,hi):
    check(r["begin"]==lo and r["end"]==hi and r["same"] is True and r["nice"]==10
          and r["exit"]==r["stderr_bytes"]==0 and 0<r["cpu_ns"] and 0<r["wall_ns"],"completion")
    check(r["limits"]=={"cpu.max":"25000 100000","pids.max":"256","memory.max":"2147483648",
                          "memory.swap.max":"0"},"limits")
    for step in (r["before"],r["after"]):
        check(0<step["mem"]["memory.peak"]<=2**31 and 1<=step["mem"]["pids.current"]<=256,"limits read")
    check(r["before"]["cpu"]["usage_usec"]<r["after"]["cpu"]["usage_usec"],"positive charge")


def verify_part(r,obj,b,n,lo,hi,answers):
    resources(r,lo,hi)
    x=obj["result"]
    full=hi==n
    check(r["phase"]==("continuation" if full else "prior"),"owner")
    check(x["skipped"]==offset(lo) and x["responses"]==answers[offset(lo):None if full else offset(hi)],
          "exact reply receipts")
    check(len(x["probes"])==len(x["rows"])==hi-lo and x["bindings"]==[hi-lo,0,hi-lo,0,0]
          and x["distinct"]==b*(loaded(hi-6)-loaded(lo-6)),"executed work")
    check(0<x["available"]<=x["opened"] and obj["input_ns"]>0,"separate fixture and store clocks")
    last=x["opened"]
    ts=H.history(n,b)["timestamp"]
    prev=None
    for h,row,p in zip(range(lo+1,hi+1),x["rows"],x["probes"],strict=True):
        check(row[:2]==[h,ts+10*max(n-1,h)] and len(row)==9 and
              all(type(t) is int and t>=0 for t in row),"time fields")
        if h==n:
            check(last<=x["release"]<=row[2] and x["release"]>=10**10,"release")
        check(last<=row[2] and all(s<t for s,t in zip(row[2:],row[3:])),"ordered stages")
        last=row[-1]
        prev=H.pool_progress(prev,p[2])
        for i in range(2):
            H.counters(p[i],i,row[4+2*i]-row[3+2*i])
    check(last<x["closed"],"close")
    stop=x["closed"]
    if full:
        check(stop<x["reopened"]<x["recovered"]<x["checked"],"owner reopen")
        stop=x["checked"]
    check(obj["input_ns"]+stop<=obj["full_ns"]<=r["wall_ns"],"time envelope")
    check(digest(compact(obj))==r["stdout"],"process stdout")


def collect(folder,raw=None,total=len(ROWS)):
    packing=raw is not None
    if packing:
        folder.mkdir(parents=True,exist_ok=False)
        doc=read(raw/"source/build.json")
        doc.update(schedule=read(raw/"schedule.json"),producers=[],cases=[])
    else:
        doc=read(folder/"receipt.json")
    header(doc)
    check(doc["schedule"]==PLAN,"order")
    control=original()
    sources={}
    for i,(b,n) in enumerate(((64,16),(64,128),(256,128))):
        tag="producer-"+str(i)
        if packing:
            here=raw/f"input-{b}-{n}"
            meta=read(here/"identity.json")
            check(digest((here/"fixture.bin").read_bytes())==meta["sha256"] and
                  (here/"fixture.bin").stat().st_size==meta["size"],"local input")
            doc["producers"].append(meta)
            apply(folder,tag,read(here/"producer.json")["sample"],True)
        meta=doc["producers"][i]
        check(meta["binary"]==ID and meta["elapsed_ns"]>0 and meta["exit"]==0 and
              meta["size"]>0 and orig.c.previous.valid(meta["sha256"]),"producer identity")
        a=dict(history=H.history(n,b),joining=[n,loaded(n),3*loaded(n)],sample=apply(folder,tag,None))
        H.replay(a,n,b,orig.v.reference(b))
        check(digest(compact(a))==meta["stdout"],"producer stdout")
        sources[(b,n)]=meta["sha256"]
    out=[]
    for i,(label,b,n,k) in enumerate(ROWS[:total]):
        if packing:
            doc["cases"].append(read(raw/label/"checked.json"))
        row=doc["cases"][i]
        check(row["source"]==sources[(b,n)] and row["pct"]==25 and row["systemd_exit"]==0,"paired input")
        s=row["settings"]
        check(s["MemoryMax"]=="2G" and s["CPUQuota"]=="25%" and s["CPUQuotaPeriodSec"]=="100ms"
              and s["TasksMax"]=="256" and s["Nice"]=="10" and s["MemorySwapMax"]=="0"
              and s["RuntimeMaxSec"]=="480s" and s["NoNewPrivileges"]=="yes","requested limits")
        answers=control[(b,n)]
        parts=[]
        bounds=[(0,k),(k,n)] if k else [(0,n)]
        for r,(lo,hi) in zip(row["runs"],bounds,strict=True):
            tag=label+("-prior" if hi<n else "-final")
            if packing:
                obj=read(raw/label/("prior.json" if hi<n else "continuation.json"))
                verify_part(r,obj,b,n,lo,hi,answers)
                del obj["result"]["responses"]
                apply(folder,tag,obj,True)
            obj=apply(folder,tag,None)
            x=obj["result"]
            x["responses"]=answers[offset(lo):None if hi==n else offset(hi)]
            obj["result"]=dict(sorted(x.items()))
            verify_part(r,obj,b,n,lo,hi,answers)
            parts.append(obj)
        check(sum(part["result"]["distinct"]for part in parts)==b*loaded(n) and
              sum((part["result"]["responses"]for part in parts),[])==answers,"all receipts")
        out.append((label,b,n,k,row,parts))
    check(len(doc["producers"])==3 and len(doc["cases"])==len(out)==total,"completeness")
    if packing:
        (folder/"receipt.json").write_bytes(compact(doc))
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path)
    p.add_argument("folder",type=Path)
    args=p.parse_args()
    cases=collect(args.folder,args.archive)
    print("verified",len(cases),"jobs",sum(len(c[-1])for c in cases),"joining processes")
