"""Reconstruct exact observation bytes and compare original and joining owner receipts."""
import argparse
from pathlib import Path
import json

import native_observer as c
from native_observer import HERE,check,digest
v=c.bootstrap.v
compact=v.compact
PARTS=("sample","clocks","probes","responses")


def metadata(meta,smoke):
    native=v.prior.packed(c.BASE/"observations/receipt.json")["build"]
    check(meta["test"]==c.PIN==digest(c.generate()) and meta["flags"]==c.previous.CALLER.FLAGS
          and meta["smoke"] is smoke,"observer identity")
    check(all(native[k]==meta["build"][k] for k in ("revision","linked","rustc","profiles")) and
          all(c.previous.valid(meta["build"][k]) for k in ("cargo_json","binary")),"native build")


def joining(x,hist,b,n):
    check(x["distinct"]==10*(n//16)*b and x["bindings"]==[n,0,n,0,0],"ledger counts")
    check(len(x["rows"])==len(x["probes"])==n,"all observations")
    prev=x["opened"]
    check(0<prev<x["release"] and x["release"]>=c.bootstrap.SPACING,"startup and next release")
    pools=None
    for row,p,ref in zip(x["rows"],x["probes"],v.reference(b)[:n],strict=True):
        h=ref["h"]
        check(len(row)==9 and all(type(t) is int and 0<=t<2**64-1 for t in row),"clock fields")
        check(row[:2]==[h,hist["timestamp"]+10*max(h,n-1)],"joining development clock")
        if h==n:
            check(prev<=x["release"]<=row[2],"successor release gate")
        check(prev<=row[2] and all(a<z for a,z in zip(row[2:],row[3:])),"ordered events")
        pools=v.prior.pool_progress(pools,p[2])
        check(p[2]==ref["pools"],"all pool charges")
        for k,stage in enumerate(("admit","activate")):
            elapsed=row[4+2*k]-row[3+2*k]
            actual=v.prior.counters(p[k],k,elapsed)
            check(all(actual[name]==ref[stage][name] for name in v.prior.COUNT_FIELDS),
                  "52 matching non-time observations per phase")
        prev=row[-1]
    check(prev<x["closed"]<x["reopened"]<x["recovered"]<x["checked"],"full recovery")
    due=[q for r in hist["blocks"] for q in r[-1]]+hist["final"]
    for record,(phase,origin,h),prior in zip(x["responses"],v.intervals(n),due,strict=True):
        check(record[:5]==[origin,h,hist["timestamp"]+10*max(h,n-1),prior[4],b]
              and record[3] is (h-origin>=6) and prior[0]==origin and prior[1]==h-origin
              and record[5]>0 and c.previous.valid(record[6]),"full ordered reply")
        if h>=n-1:
            check(record[-1]==prior[-1],"same answer at identical observation time")


def case(raw,record,b,n):
    obj=json.loads(raw)
    check(raw==compact(obj) and digest(raw)==record["stdout"],"original output bytes")
    check(record["batch"]==b and record["n"]==n and record["exit"]==record["stderr_bytes"]==0
          and record["cpu_ns"]>0 and record["wall_ns"]>=obj["sample"]["checked"]+obj["joining"]["checked"],
          "two sequential lifecycles")
    v.prior.replay(obj,n,b,v.reference(b))
    joining(obj["joining"],obj["history"],b,n)
    return obj


def unpacked(folder,smoke):
    meta=v.prior.packed(folder/"receipt.json")
    metadata(meta,smoke)
    jobs=[]
    for i,(row,(b,n)) in enumerate(zip(meta["runs"],c.plans(smoke),strict=True)):
        jobs.append(case((folder/f"job-{i}.json").read_bytes(),row,b,n))
    return meta,jobs


def pack(folder,dest):
    source=[(name,*unpacked(folder/name,smoke)) for name,smoke in (("smoke",True),("full",False))]
    dest.mkdir(parents=True,exist_ok=False)
    for name,meta,jobs in source:
        (dest/f"{name}.json").write_bytes(compact(meta))
        for i,obj in enumerate(jobs):
            clocks=dict(obj["joining"])
            parts=(obj["sample"],clocks,clocks.pop("probes"),clocks.pop("responses"))
            for label,payload in zip(PARTS,parts,strict=True):
                raw=compact(payload)
                data=v.prior.encode(raw)
                check(v.prior.decode(data)==raw and len(data)<50000,"bounded lossless record")
                (dest/f"{name}-{i}-{label}.z64").write_bytes(data)


def read(folder):
    common={}
    result=[]
    for name,smoke in (("smoke",True),("full",False)):
        meta=v.prior.packed(folder/f"{name}.json")
        metadata(meta,smoke)
        for i,(row,(b,n)) in enumerate(zip(meta["runs"],c.plans(smoke),strict=True)):
            sample,clocks,probes,responses=[json.loads(v.prior.decode(
                (folder/f"{name}-{i}-{label}.z64").read_bytes())) for label in PARTS]
            clocks.update(probes=probes,responses=responses)
            x=dict(sorted(clocks.items()))
            raw=compact(dict(history=v.prior.history(n,b),joining=x,sample=sample))
            case(raw,row,b,n)
            check(common.setdefault((b,n),responses)==responses,"identical delayed-time answers")
            result.append((i,b,n,x))
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--smoke",action="store_true")
    parser.add_argument("--pack",type=Path)
    args=parser.parse_args()
    if args.smoke:
        print("smoke",len(unpacked(args.folder,True)[1]))
    else:
        if args.pack:
            pack(args.folder,args.pack)
        print("verified",len(read(args.pack or args.folder)),"independent joining owners")
