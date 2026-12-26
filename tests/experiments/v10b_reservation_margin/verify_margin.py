"""Verify all prior semantics, exact reservation decisions and disjoint new observation times."""
import argparse
import json
from pathlib import Path

import margin as a
from margin import HERE,check,digest
import verify_horizon as prior
from verify_horizon import PARTS,p,v,compact,live
from verify_reserved import SECOND,D

ITEM=500_000_000
SWITCH=500_000_000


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
    p.initial(x,n,obj["history"])
    live(x["tail"],n,last,cadence,obj["history"]["timestamp"],x["rows"][-1][-1])
    booking(x,n,last,cadence,gate,upgrade,meta["ticks_per_s"],r["cpu_ns"])
    for row,marks in zip(x["tail"]["trace"],x["tail"]["checks"],strict=True):
        points=[row[12],*marks,row[13]]
        check(len(marks)==5 and all(s<=t for s,t in zip(points,points[1:])),"ordered state timing")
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
        width=len(rows)//4
        quarters=[rows[i:i+width] for i in range(0,len(rows),width)]
        parts=(obj["sample"],x,probes,answers,t,*quarters,final)
        for label,payload in zip(PARTS,parts,strict=True):
            raw=compact(payload)
            body=v.prior.encode(raw)
            check(v.prior.decode(body)==raw and len(body)<50000,"bounded record")
            (dst/f"{stage}-{label}.z64").write_bytes(body)


def recover(folder,stage):
    meta=v.prior.packed(folder/f"{stage}.json")
    parts=[json.loads(v.prior.decode((folder/f"{stage}-{p}.z64").read_bytes())) for p in PARTS]
    sample,x,probes,answers,t,q1,q2,q3,q4,final=parts
    t.update(trace=q1+q2+q3+q4,rechecked=final)
    x.update(probes=probes,responses=answers,tail=dict(sorted(t.items())))
    history=v.prior.history(a.STAGES[stage][0],256)
    raw=compact(dict(history=history,joining=dict(sorted(x.items())),sample=sample))
    return raw,case(stage,raw,meta)["joining"],meta


def read(folder):
    trials={}
    binaries=set()
    for name in a.STAGES:
        raw,x,m=recover(folder,name)
        binaries.add(m["build"]["binary"])
        old="smoke" if name=="smoke" else "middle_cap"
        _,y,receipt=prior.recover(prior.HERE/"observations",old)
        check(p.same(x)==p.same(y) and x["cadence"]==y["cadence"],"same schedule and full history")
        check([s["tag"] for s in x["tail"]["progress"]]==[s["tag"] for s in y["tail"]["progress"]],
              "same checkpoint files")
        check([b[0][0] for b in x["tail"]["bookings"]]==[b[0][0] for b in y["tail"]["bookings"]],
              "same planned arrivals")
        trials[name]=(x,m)
    check(len(binaries)==1,"one additional observer")
    return trials


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--pack",type=Path)
    parser.add_argument("--stage",choices=tuple(a.STAGES))
    args=parser.parse_args()
    if args.stage:
        native(args.folder,args.stage)
        print("verified",args.stage)
    else:
        if args.pack:
            pack(args.folder,args.pack)
        print("verified",sorted(read(args.pack or args.folder)))
