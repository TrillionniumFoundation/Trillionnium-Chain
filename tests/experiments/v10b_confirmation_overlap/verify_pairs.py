"""Recover each stdout and reconcile overlapping query timers with all original evidence."""
import argparse
from functools import lru_cache
import json
from pathlib import Path
import sys

import caller as c
from caller import HERE,check,digest
sys.path.insert(0,str(HERE.parent/"v10b_history_factorial"))
import verify_raw as prior

compact=c.previous.CALLER.compact


@lru_cache(maxsize=2)
def reference(batch):
    return prior.reference(batch)


def intervals(n):
    for h in range(1,n+1):
        for lag in (5,6):
            if prior.populated(h-lag):
                yield 0,h-lag,h
    for h in range(1,n+1):
        if prior.populated(h):
            yield 1,h,n


def occupancy(interval):
    phase,origin,tip,ls,le,rs,re,elapsed=interval
    check(all(type(x) is int and 0<=x<2**64 for x in interval),"unsigned timer")
    check(ls<le<=elapsed and rs<re<=elapsed,"two complete reads in one envelope")
    left,right=le-ls,re-rs
    shared=max(0,min(le,re)-max(ls,rs))
    outside=elapsed-(left+right-shared)
    check(0<=shared<=min(left,right) and outside>=0,"disjoint accounting")
    return left,right,shared,outside,elapsed


def verify_sample(sample,timers,mode,b,n):
    check((sample["arm"],sample["producer"],sample["workers"],sample["batch"],sample["confirmed"])==
          (1,"legacy",8,b,b*(n//16)*10),"unchanged transfer population")
    check(len(sample["rows"])==len(sample["probes"])==n and
          sample["authenticated_bindings"]==[n,0,n,0,0],"all blocks and parent bindings")
    by_tip={}
    final=[]
    for row,key in zip(timers,intervals(n),strict=True):
        check(tuple(row[:3])==key,"each depth and reopen query in source order")
        left,right,shared,outside,total=occupancy(row)
        if mode!="paired":
            check(row[4]<=row[5] and shared==0,"serial order")
        if key[0]==0:
            by_tip[key[2],key[2]-key[1]]=(left,right,total)
        else:
            final.append((left,right,total))
    check(sample["requery"]==[sum(x[k] for x in final) for k in (0,1)],"full reopened clocks")
    stamp=0
    prev=None
    for row,p,ref in zip(sample["rows"],sample["probes"],reference(b)[:n],strict=True):
        h=ref["h"]
        check(len(row)==13 and all(type(x) is int and x>=0 for x in row) and
              min(row[:8])>0 and p[0]==0 and p[1]>0,"ordinary clocks")
        paired_ns=0
        for pos,lag in ((8,5),(10,6)):
            left,right,total=by_tip.get((h,lag),(0,0,0))
            check(row[pos:pos+2]==[left,right],"individual source call durations")
            paired_ns+=total
        check(sum(row[:8])+p[1]+paired_ns<=row[-1]-stamp,"disjoint ordinary and query envelopes")
        stamp=row[-1]
        prev=prior.pool_progress(prev,p[4])
        check(p[4]==ref["pools"],"stable pools")
        for k,stage in enumerate(("admit","activate")):
            measured=prior.counters(p[2+k],k,row[5+k])
            check(all(ref[stage][key]==measured[key] for key in prior.COUNT_FIELDS),
                  "same 52 non-time observations per stage")
    phases=[sample[k] for k in ("opened","online","closed","reopened","restored")]
    check(min(phases)>0 and stamp<=sample["online"] and
          sum(phases)+sum(x[2] for x in final)<=sample["checked"],"complete life cycle")


def metadata(receipt,smoke):
    prior_build=prior.packed(c.BASE/"observations/receipt.json")["build"]
    build=receipt["build"]
    check(receipt["test"]==digest(c.generate())==c.PIN and receipt["smoke"] is smoke and
          receipt["flags"]==c.previous.CALLER.FLAGS,"frozen caller")
    check(all(build[k]==prior_build[k] for k in ("revision","linked","profiles","rustc"))
          and c.previous.valid(build["binary"]) and c.previous.valid(build["cargo_json"]),
          "matching native libraries and profile")


def job(raw,rec,point):
    batch,n,r,slot,mode=point
    check([rec[k] for k in ("batch","n","round","slot","mode")]==list(point),"scheduled job")
    obj=json.loads(raw)
    check(compact(obj)==raw and digest(raw)==rec["stdout"] and obj["mode"]==mode,"source bytes")
    check(rec["exit"]==rec["stderr_bytes"]==0 and rec["cpu_ns"]>0
          and rec["wall_ns"]>=obj["sample"]["checked"],"complete process")
    check(obj["history"]==prior.history(n,batch),"same blocks, state, verdicts and recovered responses")
    verify_sample(obj["sample"],obj["timers"],mode,batch,n)
    return obj


def source(folder,smoke):
    receipt=prior.packed(folder/"receipt.json")
    metadata(receipt,smoke)
    items=[]
    for i,(rec,point) in enumerate(zip(receipt["runs"],c.plans(smoke),strict=True)):
        item=job((folder/f"job-{i}.json").read_bytes(),rec,point)
        items.append(item)
    return receipt,items


def pack(folder,dst):
    checked=[(name,*source(folder/name,smoke)) for name,smoke in (("smoke",True),("full",False))]
    dst.mkdir(parents=True,exist_ok=False)
    for name,receipt,items in checked:
        (dst/f"{name}.json").write_bytes(compact(receipt))
        for i,item in enumerate(items):
            for field in ("sample","timers"):
                data=compact(item[field])
                text=prior.encode(data)
                check(len(text)<50_000 and prior.decode(text)==data,"bounded lossless record")
                (dst/f"{name}-{i}-{field}.z64").write_bytes(text)


def read(folder):
    results={}
    for name,smoke in (("smoke",True),("full",False)):
        receipt=prior.packed(folder/f"{name}.json")
        metadata(receipt,smoke)
        for i,(rec,point) in enumerate(zip(receipt["runs"],c.plans(smoke),strict=True)):
            batch,n,r,slot,mode=point
            sample,timers=[json.loads(prior.decode((folder/f"{name}-{i}-{field}.z64").read_bytes()))
                           for field in ("sample","timers")]
            raw=compact(dict(history=prior.history(n,batch),mode=mode,sample=sample,timers=timers))
            job(raw,rec,point)
            results[point]=(rec,sample,timers)
    return results


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("--smoke",action="store_true")
    p.add_argument("--pack",type=Path)
    a=p.parse_args()
    if a.smoke:
        print("smoke jobs",len(source(a.folder,True)[1]))
    else:
        if a.pack:
            pack(a.folder,a.pack)
        trials=read(a.pack or a.folder)
        print("verified",len(trials),"jobs and",sum(len(x[2]) for x in trials.values()),"paired queries")
