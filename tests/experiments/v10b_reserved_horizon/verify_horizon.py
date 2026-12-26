"""Verify four reopens and all arrivals through height 448 without changing acceptance policy."""
import argparse
import json
from pathlib import Path

import horizon as a
from horizon import HERE,check,digest
import verify_reserved as p
from verify_reserved import v,compact,earlier

PLAN="c7b4e93ca97e30c13de6aa62e568aea2968c4f670bd9faf6eb909ec68d70de3f"
PARTS=("sample","initial","probes","answers","tail","q1","q2","q3","q4","final")


def live(t,n,last,cadence,genesis,startup):
    earlier.live(dict(t,progress=t["progress"][0]),n,last,cadence,genesis,startup)
    stride=(last-n)//4
    check(len(t["progress"])==4 and stride==(16 if n==16 else 80),"four handovers")
    for epoch,z in enumerate(t["progress"],1):
        j=(epoch-1)*stride+6
        row=t["trace"][j]
        h=n+j+1
        check(z["epoch"]==epoch and z["version"]==min(epoch,2) and
              z["bytes"]>0 and a.previous.valid(z["tag"]),"expected checkpoint")
        before=z["before"]
        check(before==z["after"] and len(before)==7 and sum(q[3] for q in before)==1,
              "one positive and six pending on every change")
        for i,answer in enumerate(before):
            earlier.details(answer,h-6+i,h,genesis)
        check(before[:2]==list(reversed(row[16])),"same routine replies")
        cuts=[row[13],*z["times"],row[14]]
        check(len(cuts)==7 and all(l<r for l,r in zip(cuts,cuts[1:])),"ordered handover")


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
    p.booking(x,n,last,cadence,gate,upgrade,meta["ticks_per_s"],r["cpu_ns"])
    check(digest((HERE/"PLAN.md").read_bytes())==PLAN,"frozen plan")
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
    data={}
    executables=set()
    common=None
    _,prior,_=p.recover(p.HERE/"observations","middle")
    ref=p.same(prior)
    for name in a.STAGES:
        _,x,m=recover(folder,name)
        executables.add(m["build"]["binary"])
        if name!="smoke":
            sig=p.same(x)
            check(sig[0]==ref[0] and sig[1][:2]==ref[1] and sig[3][:160]==ref[3],
                  "exact previous 160 live packets and answers")
            pair=sig,[(z["tag"],z["bytes"]) for z in x["tail"]["progress"]]
            if common is None:
                common=pair
            check(common==pair,"same full 320 and identical checkpoint data")
        data[name]=(x,m)
    check(len(executables)==1,"same external driver")
    return data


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
