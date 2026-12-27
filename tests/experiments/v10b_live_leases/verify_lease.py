"""Check unchanged historical observations and top-level timing of isolated live statement reuse."""
import argparse
from pathlib import Path
import json
import generate_lease as a
from generate_lease import HERE,check,digest
import verify_horizon as h
from verify_horizon import v,compact,live,p

PARTS=(*h.PARTS,*(f"m{i}" for i in range(4)))


def series(x,mode):
    n=len(x["rows"])
    tail=x["tail"]
    pools=x["probes"][-1][2][-1]
    identity=[]
    for row,meter in zip(tail["trace"],tail["meters"],strict=True):
        height=row[0]
        first,second,peak,admit,activate,snap=meter
        check(0<peak<=tail["peak"]<2*1024*1024,"sampled RSS")
        pools=v.prior.pool_progress(pools,snap)
        observed=[]
        for j,(raw,obs) in enumerate(((admit,first),(activate,second))):
            d=v.prior.counters(raw,j,row[11+j]-row[10+j])
            check(d["verify_history_calls"]==2-j,"same original walk count")
            check(d["record_calls"]==[4*height+17,2*height+4][j],"both SQL record calls retained")
            check(len(obs)==11 and all(type(k)==int and k>=0 for k in obs),"walk counters")
            heads=[height,height-1] if j==0 else [height]
            count=len(heads)
            check(obs[:2]==[count,count] and obs[2]>=sum(4*(h+1)+5 for h in heads),
                  "walk, return and progress checkpoints")
            calls=[sum(z) for z in zip(*((2*h+1,h+1,h,h+1) for h in heads),strict=True)]
            expected=calls+[count]*4 if mode==2 else [0]*8
            check(obs[3:]==expected,"all bound statements and exact per-walk checkouts")
            observed.append(([d[k] for k in v.prior.COUNT_FIELDS],obs[:3]))
        identity.append((observed,snap))
        if (height-n-1)%(16 if n==16 else 80)==6:
            pools=None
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
          r["wall_ns"]>=x["tail"]["checked"]+obj["sample"]["checked"],"scope and elapsed time")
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


def selection(smoke_only):
    if smoke_only:
        return {k:a.STAGES[k] for k in ("smoke_native","smoke_leased")}
    return a.STAGES


def pack(src,dst,smoke_only=False):
    jobs={stage:native(src/stage,stage) for stage in selection(smoke_only)}
    dst.mkdir(parents=True,exist_ok=False)
    for stage,(meta,obj) in jobs.items():
        (dst/f"{stage}.json").write_bytes(compact(meta))
        x=dict(obj["joining"])
        probes=x.pop("probes")
        answers=x.pop("responses")
        t=x.pop("tail")
        rows=t.pop("trace")
        final=t.pop("rechecked")
        meters=t.pop("meters")
        width=len(rows)//4
        quarters=[rows[i:i+width] for i in range(0,len(rows),width)]
        metered=[meters[i:i+width] for i in range(0,len(meters),width)]
        parts=(obj["sample"],x,probes,answers,t,*quarters,final,*metered)
        for label,payload in zip(PARTS,parts,strict=True):
            raw=compact(payload)
            body=v.prior.encode(raw)
            check(v.prior.decode(body)==raw and len(body)<50000,"bounded record")
            (dst/f"{stage}-{label}.z64").write_bytes(body)


def recover(folder,stage):
    meta=v.prior.packed(folder/f"{stage}.json")
    parts=[json.loads(v.prior.decode((folder/f"{stage}-{p}.z64").read_bytes())) for p in PARTS]
    sample,x,probes,answers,t,q1,q2,q3,q4,final,m0,m1,m2,m3=parts
    t.update(trace=q1+q2+q3+q4,rechecked=final,meters=m0+m1+m2+m3)
    x.update(probes=probes,responses=answers,tail=dict(sorted(t.items())))
    history=v.prior.history(a.STAGES[stage][0],256)
    raw=compact(dict(history=history,joining=dict(sorted(x.items())),sample=sample))
    return raw,case(stage,raw,meta)["joining"],meta


def read(folder,smoke_only=False):
    builds=set()
    data={}
    controls={}
    for name,setting in selection(smoke_only).items():
        _,x,m=recover(folder,name)
        builds.add(compact(m["build"]))
        prior="smoke" if name.startswith("smoke_") else "short_bound" if name.startswith("wider_") else "middle_free"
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
    parser.add_argument("--smoke-only",action="store_true")
    args=parser.parse_args()
    if args.stage:
        native(args.folder,args.stage)
        print("verified",args.stage)
    else:
        if args.pack:
            pack(args.folder,args.pack,args.smoke_only)
        print("verified",sorted(read(args.pack or args.folder,args.smoke_only)))
