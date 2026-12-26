"""Verify the complete live receipt and every step of the extra post-recovery walks."""
import argparse
import json
from pathlib import Path

import generate_dependency as a
from generate_dependency import HERE,check,digest
import verify_horizon as h
from verify_horizon import v,compact,live,p

PARTS=h.PARTS
ORDERS=[[0,1,2],[2,1,0],[1,2,0],[0,2,1],[2,0,1],[1,0,2]]


def volume(height):
    loaded=10*(height//16)+min(height%16,10)
    return 49508*height+51456*loaded


def natural(x):
    return type(x)==int and x>=0


def series(x,mode):
    t=x["tail"]
    height=t["trace"][-1][0]
    check(natural(t["peak"]) and 0<t["peak"]<2*1024*1024,"sampled RSS")
    check(len(t["dependencies"])==height+1 and len(t["walks"])==37,"one probe and 12 triplets")
    callbacks=total=0
    for i,event in enumerate(t["dependencies"]):
        check(len(event)==7 and all(map(natural,event)),"typed dependency probe")
        block,count,done,*calls=event
        check(block==height-i and (count>0 if block else count==0),"strict descending to anchor")
        total+=count
        callbacks+=4+count//256
        check(done==callbacks,"all loop, delta and row progress boundaries")
        check(calls==[2*i+1+int(block>0),i+1,min(i+1,height),i+1],"current-only SQL dependency")
    check(sum(calls)==5*height+3,"complete query dependency count")
    elapsed=0
    anchor_progress=None
    last_pool=None
    identity=None
    for i,row in enumerate(t["walks"]):
        r,j,method,ns,progress,used,opened,before,values,after=row
        check(all(map(natural,row[:5])) and all(map(natural,used+opened+values)),"typed walk")
        if i==0:
            check([r,j,method]==[0,0,3],"probe first")
            anchor_progress=progress-callbacks
        else:
            check([r,j]==[(i-1)//3+1,(i-1)%3] and method==ORDERS[(r-1)%6][j],"balanced triplet")
        check(anchor_progress>=5 and progress==callbacks+anchor_progress,"all checkpoints including anchor")
        check(used==(calls if method else [0]*4) and opened==([1]*4 if method==2 else used),"preparation count")
        check(last_pool is None or before==last_pool,"same recovered owner")
        for pool in (before,after):
            check(len(pool)==6 and all(map(natural,pool)) and max(pool[::2])<=64 and
                  max(pool[1::2])<=v.prior.CAP,"bounded arithmetic pools")
        last_pool=after
        check(len(values)==len(v.prior.FIELDS)==72 and ns>0,"walk timing")
        d=dict(zip(v.prior.FIELDS,values,strict=True))
        for stage in v.prior.OLD.STAGES+v.prior.OLD.SITES:
            check((d[stage+"_calls"]>0 or d[stage+"_wall_ns"]==0) and d[stage+"_wall_ns"]<=ns,
                  "nested timer "+stage)
        for key,count in dict(record=2*height+2,packet=height+2,delta=height+2,verify_state=1,
                              verify_history=1,account_graph=1,admission=0,activation=0,publish=0,
                              admission_persistence=0,atomic=0,reorg_step=0,reorg_termination=0).items():
            check(d[key+"_calls"]==count,"unchanged calls "+key)
        check(d["packet_bytes_observed"]==volume(height) and d["record_bytes_observed"]>0 and
              d["delta_rows_observed"]==total and d["delta_payload_bytes_observed"]>0,"all logical reads")
        check(d["delta_leaf_hits"]+d["delta_leaf_computations"]==total and
              d["decode_calls"]==d["decode_exact_hits"]+d["decode_original_decodes"] and
              d["complete_commitment_calls"]==d["complete_hits"]+d["complete_computations"],"work conservation")
        if i:
            signature=([d[name] for name in v.prior.COUNT_FIELDS],before,after)
            check(identity is None or identity==signature,"same warmed work and charges")
            identity=signature
        elapsed+=ns
    check(elapsed<=t["walk_ns"],"enclosing time")
    return identity


def case(stage,raw,meta):
    n,last,cadence,gate,upgrade,mode=a.STAGES[stage]
    baseline=v.prior.packed(a.BASE/"observations/receipt.json")["build"]
    build=meta["build"]
    check(meta["test"]==digest(a.generate())==a.PIN and meta["flags"]==a.previous.CALLER.FLAGS and
          meta["stage"]==stage and len(meta["runs"])==1 and
          all(baseline[k]==build[k] for k in ("rustc","profiles","revision")) and
          all(a.previous.valid(build[k]) for k in ("binary","cargo_json")),"observer and libraries")
    r=meta["runs"][0]
    obj=json.loads(raw)
    check(r["stdout"]==digest(raw) and compact(obj)==raw and r["exit"]==r["stderr_bytes"]==0 and
          r["batch"]==256 and r["n"]==n,"raw process bytes")
    v.prior.replay(obj,n,256,v.reference(256))
    x=obj["joining"]
    check(x["cadence"]==cadence and r["cpu_ns"]>0 and
          r["wall_ns"]>=x["tail"]["checked"]+x["tail"]["walk_ns"]+obj["sample"]["checked"],"scope and elapsed time")
    p.initial(x,n,obj["history"])
    live(x["tail"],n,last,cadence,obj["history"]["timestamp"],x["rows"][-1][-1])
    p.booking(x,n,last,cadence,gate,upgrade,meta["ticks_per_s"],r["cpu_ns"])
    check(meta["patch"]==a.PATCHED and build["linked"].keys()==baseline["linked"].keys() and
          all(a.previous.valid(k) for k in build["linked"].values()) and
          build["linked"]["trnm_pon_node"]!=baseline["linked"]["trnm_pon_node"],"isolated linked library")
    series(x,mode)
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
    builds=set()
    data={}
    controls={}
    for name,setting in a.STAGES.items():
        _,x,m=recover(folder,name)
        builds.add(compact(m["build"]))
        prior="smoke" if name=="smoke" else "middle_free"
        _,ref,_=h.recover(h.HERE/"observations",prior)
        check(p.same(x)==p.same(ref) and x["gate"]==ref["gate"] and x["cadence"]==ref["cadence"],
              "same history and answers")
        check([z["tag"] for z in x["tail"]["progress"]]==[z["tag"] for z in ref["tail"]["progress"]],
              "same checkpoint observations")
        signature=series(x,setting[-1])
        check(controls.setdefault(setting[0],signature)==signature,"52 non-time fields and arithmetic pools")
        data[name]=(x,m)
    check(len(builds)==1,"same instrumented binary")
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
