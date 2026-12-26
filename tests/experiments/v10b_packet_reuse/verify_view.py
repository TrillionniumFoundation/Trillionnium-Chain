"""Check unchanged historical observations and top-level timing of local packet views."""
import argparse
from pathlib import Path
import json
import generate_view as a
from generate_view import HERE,check,digest
import verify_horizon as h
from verify_horizon import v,compact,live,p

PARTS=(*h.PARTS,*(f"m{i}" for i in range(4)))


def series(x,mode):
    n=len(x["rows"])
    tail=x["tail"]
    pools=x["probes"][-1][2][-1]
    identity=[]
    equal=0
    for row,meter in zip(tail["trace"],tail["meters"],strict=True):
        height=row[0]
        first,second,peak,admit,activate,snap=meter
        check(0<peak<2*1024*1024 and 0<tail["peak"]<2*1024*1024,"sampled RSS")
        pools=v.prior.pool_progress(pools,snap)
        observed=[]
        for j,(raw,obs) in enumerate(((admit,first),(activate,second))):
            d=v.prior.counters(raw,j,row[11+j]-row[10+j])
            check(d["verify_history_calls"]==2-j,"same original walk count")
            check(d["record_calls"]==[4*height+17,2*height+4][j],"both SQL record calls retained")
            if mode==0:
                check(obs==[0]*5,"unmodified branch")
            else:
                packets,txs,tx_bytes,proof_bytes,shadow=obs
                check(0<=packets==d["packet_computations"],"every cache miss projected")
                check(0<=txs<=256*packets and txs%256==0 and tx_bytes==199*txs,"same transfer shape")
                check(proof_bytes==49188*packets,"all proof bytes")
                check(shadow==(packets if mode==2 else 0),"independent reparsing")
                check(49508*packets+tx_bytes+2*txs<=d["packet_bytes_observed"],"full wire accounting")
                equal+=packets
            observed.append([d[k] for k in v.prior.COUNT_FIELDS])
        identity.append((observed,snap))
        if (height-n-1)%(16 if n==16 else 80)==6:
            pools=None
    check(not mode or equal>0,"exercise the local codec")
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


def read(folder):
    builds=set()
    data={}
    controls={}
    measured={}
    for name,setting in a.STAGES.items():
        _,x,m=recover(folder,name)
        builds.add(compact(m["build"]))
        prior="smoke" if name=="smoke" else "short_bound" if name.startswith("wider_") else "middle_free"
        _,ref,_=h.recover(h.HERE/"observations",prior)
        check(p.same(x)==p.same(ref) and x["gate"]==ref["gate"] and x["cadence"]==ref["cadence"],
              "same history and answers")
        check([z["tag"] for z in x["tail"]["progress"]]==[z["tag"] for z in ref["tail"]["progress"]],
              "same checkpoint observations")
        signature=series(x,setting[-1])
        check(controls.setdefault(setting[0],signature)==signature,"52 non-time fields and arithmetic pools")
        if setting[-1]:
            probes=[(a[:4],b[:4]) for a,b,*_ in x["tail"]["meters"]]
            check(measured.setdefault(setting[0],probes)==probes,"same material as shadow")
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
