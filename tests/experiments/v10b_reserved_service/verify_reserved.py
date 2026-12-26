"""Reconstruct the exact logs and verify FCFS reservations, replies and both checkpoints."""
import argparse
import json
from pathlib import Path

import reserve as a
from reserve import HERE,check,digest
import verify_stream as earlier
from verify_stream import SECOND,compact,v,initial,details

PARTS=("sample","initial","probes","answers","tail","first","second","final")
ITEM=300_000_000
SWITCH=300_000_000
D=6*SECOND
PRODUCTION=150_000_000


def costs(n,last):
    stride=16 if n==16 else 80
    return [ITEM+SWITCH*(i%stride==6) for i in range(last-n)]


def booking(x,n,last,cadence,gate,upgrade,ticks,cpu):
    check(x["gate"] is bool(gate) and x["upgrade"] is bool(upgrade),"requested variant")
    tail=x["tail"]
    rows=tail["trace"]
    budgets=costs(n,last)
    processed=n
    elapsed=0
    ticks0=x["first_cpu"]
    consumed=x["prefix_cpu"]
    check(0<ticks and 0<=ticks0<consumed,"startup CPU")
    for i,(row,(book,c)) in enumerate(zip(rows,tail["bookings"],strict=True)):
        due,seen,initial,ready,reserved,end=book
        check(due==10*SECOND+i*cadence and max(elapsed,due)<=seen<=end<=row[6],"production request clocks")
        check(processed<=initial<=ready<row[0],"acknowledgements in order")
        if ready>n:
            check(rows[ready-n-1][14]<=end,"complete check before counted acknowledgement")
        want=lambda prev:sum(budgets[prev-n:i+1])
        check(reserved==want(ready),"sum of all outstanding reservations")
        if gate:
            check(reserved<=D and (initial==ready or want(ready-1)>D),"wait only until sufficient")
        else:
            check(ready==initial,"no reservation wait in control")
        check(c>=consumed,"monotone CPU ticks")
        consumed=c
        processed=ready
        elapsed=row[8]
    check(consumed<=tail["checked_cpu"] and
          (tail["checked_cpu"]-ticks0-2)*SECOND<=ticks*cpu,"accounted process CPU")


def live(data,n,last,cadence,genesis,startup):
    # Apply every existing live rule, including all final confirmations.
    earlier.live(dict(data,progress=data["progress"][0]),n,last,cadence,genesis,startup)
    check(len(data["progress"])==2,"two handovers")
    stride=(last-n)//2
    for epoch,p in enumerate(data["progress"],1):
        i=(epoch-1)*stride+6
        h=n+i+1
        row=data["trace"][i]
        check(p["epoch"]==epoch and p["bytes"]>0 and a.previous.valid(p["tag"]),"checkpoint identity")
        before=p["before"]
        check(before==p["after"] and len(before)==7 and sum(q[3] for q in before)==1,
              "handoff retains six pending and one positive")
        for offset,q in enumerate(before):
            details(q,h-6+offset,h,genesis)
        check(before[:2]==list(reversed(row[16])),"same routine replies")
        stamps=[row[13],*p["times"],row[14]]
        check(len(stamps)==7 and all(l<r for l,r in zip(stamps,stamps[1:])),"handover order")


def case(stage,raw,meta):
    n,last,cadence,gate,upgrade=a.STAGES[stage]
    baseline=v.prior.packed(a.BASE/"observations/receipt.json")["build"]
    build=meta["build"]
    check(meta["test"]==digest(a.generate())==a.PIN and meta["flags"]==a.previous.CALLER.FLAGS and
          meta["stage"]==stage and len(meta["runs"])==1 and
          all(baseline[k]==build[k] for k in ("linked","rustc","profiles","revision")) and
          all(a.previous.valid(build[k]) for k in ("binary","cargo_json")),"observer and libraries")
    r=meta["runs"][0]
    obj=json.loads(raw)
    check(r["stdout"]==digest(raw) and compact(obj)==raw and r["exit"]==r["stderr_bytes"]==0 and
          r["batch"]==256 and r["n"]==n,"raw process bytes")
    v.prior.replay(obj,n,256,v.reference(256))
    x=obj["joining"]
    check(x["cadence"]==cadence and r["cpu_ns"]>0 and
          r["wall_ns"]>=x["tail"]["checked"]+obj["sample"]["checked"],"scope and elapsed time")
    initial(x,n,obj["history"])
    live(x["tail"],n,last,cadence,obj["history"]["timestamp"],x["rows"][-1][-1])
    booking(x,n,last,cadence,gate,upgrade,meta["ticks_per_s"],r["cpu_ns"])
    check([p["version"] for p in x["tail"]["progress"]]==[1,1+upgrade],"checkpoint formats")
    return obj


def native(folder,stage):
    meta=v.prior.packed(folder/"receipt.json")
    obj=case(stage,(folder/"job-0.json").read_bytes(),meta)
    return meta,obj


def pack(src,dst):
    jobs={stage:native(src/stage,stage) for stage in a.STAGES}
    dst.mkdir(parents=True,exist_ok=False)
    for stage,(meta,obj) in jobs.items():
        (dst/f"{stage}.json").write_bytes(compact(meta))
        x=dict(obj["joining"])
        probes=x.pop("probes")
        answers=x.pop("responses")
        t=x.pop("tail")
        rows=t.pop("trace")
        final=t.pop("rechecked")
        half=len(rows)//2
        parts=(obj["sample"],x,probes,answers,t,rows[:half],rows[half:],final)
        for label,payload in zip(PARTS,parts,strict=True):
            raw=compact(payload)
            body=v.prior.encode(raw)
            check(v.prior.decode(body)==raw and len(body)<50000,"bounded record")
            (dst/f"{stage}-{label}.z64").write_bytes(body)


def recover(folder,stage):
    meta=v.prior.packed(folder/f"{stage}.json")
    parts=[json.loads(v.prior.decode((folder/f"{stage}-{p}.z64").read_bytes())) for p in PARTS]
    sample,x,probes,answers,t,first,second,final=parts
    t.update(trace=first+second,rechecked=final)
    x.update(probes=probes,responses=answers,tail=dict(sorted(t.items())))
    history=v.prior.history(a.STAGES[stage][0],256)
    raw=compact(dict(history=history,joining=dict(sorted(x.items())),sample=sample))
    return raw,case(stage,raw,meta)["joining"],meta


def same(x):
    t=x["tail"]
    return (x["responses"],[p["before"] for p in t["progress"]],t["rechecked"],
            [row[:6]+row[15:] for row in t["trace"]])


def read(folder):
    data={}
    executables=set()
    common=None
    tags={}
    for stage in a.STAGES:
        raw,x,meta=recover(folder,stage)
        executables.add(meta["build"]["binary"])
        if stage!="smoke":
            if common is None:
                common=same(x)
            check(common==same(x),"identical work, all replies and reopened reads")
            for p in x["tail"]["progress"]:
                key=(p["epoch"],p["version"])
                val=p["tag"],p["bytes"]
                check(tags.setdefault(key,val)==val,"same serialized progress per format")
        data[stage]=(x,meta)
    check(len(executables)==1,"one observer executable")
    check(len(tags)==3 and tags[(2,1)]!=tags[(2,2)],"distinct encodings in epoch two")
    _,prior,_=earlier.recover(earlier.HERE/"observations","busy")
    check(common[0]==prior["responses"] and common[1][0]==prior["tail"]["progress"]["before"] and
          common[3][:80]==[r[:6]+r[15:] for r in prior["tail"]["trace"]],"same first 80 as calibration")
    return data


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("--pack",type=Path)
    p.add_argument("--stage",choices=tuple(a.STAGES))
    args=p.parse_args()
    if args.stage:
        native(args.folder,args.stage)
        print("verified",args.stage)
    else:
        if args.pack:
            pack(args.folder,args.pack)
        print("verified",sorted(read(args.pack or args.folder)))
