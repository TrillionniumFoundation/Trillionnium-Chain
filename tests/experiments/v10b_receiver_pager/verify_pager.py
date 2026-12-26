"""Recover original output and match all live packet/receipt identities and counters."""
import argparse
from pathlib import Path
import json

import observer as a
from observer import HERE,check,digest
import verify_horizon as h
from verify_horizon import v,compact,live,p

PARTS=(*h.PARTS,*(f"m{i}" for i in range(4)))


def sample(fields,large):
    check(len(fields)==12 and all(type(k) is int for k in fields),"complete pager sample")
    target,page,count,sync,fk,used,hits,misses,writes,spills,rss,high=fields
    check(target==(-49152 if large else -2000) and page==4096 and 0<count and sync==2 and fk==1,
          "page size, target and unchanged owner settings")
    check(min(hits,misses,writes,spills)>=0 and used>0 and 0<rss<=high<2*1024*1024,"memory and counts")


def series(x,large):
    n=len(x["rows"])
    tail=x["tail"]
    profile=x["first_pager"]
    sample(profile,large)
    sample(tail["end_pager"],large)
    pools=x["probes"][-1][2][-1]
    identity=[]
    for row,measure in zip(tail["trace"],tail["meters"],strict=True):
        before,after,fresh,admit,activate,snap=measure
        for point in (before,after):
            sample(point,large)
            check(all(profile[k]<=point[k] for k in (6,7,8,9)),"same connection counts")
            profile=point
        pools=v.prior.pool_progress(pools,snap)
        observed=[]
        for j,raw in enumerate((admit,activate)):
            d=v.prior.counters(raw,j,row[11+j]-row[10+j])
            observed.append([d[k] for k in v.prior.COUNT_FIELDS])
        identity.append((observed,snap))
        restart=(row[0]-n-1)%(16 if n==16 else 80)==6
        check((fresh is not None)==restart,"actual handover")
        if fresh is not None:
            sample(fresh,large)
            profile=fresh
            pools=None
    return identity


def case(stage,raw,meta):
    n,last,cadence,gate,upgrade,large=a.STAGES[stage]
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
    series(x,large)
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
    signatures={}
    data={}
    for key,setting in a.STAGES.items():
        _,x,meta=recover(folder,key)
        builds.add(compact(meta["build"]))
        name=key.split("_")[0]
        earlier={"smoke":"smoke","dense":"middle_free","wider":"short_bound","repeat":"middle_free"}[name]
        _,ref,_=h.recover(h.HERE/"observations",earlier)
        check(p.same(ref)==p.same(x) and ref["cadence"]==x["cadence"] and ref["gate"]==x["gate"],
              "same complete workload and prior answer bytes")
        check([z["tag"] for z in x["tail"]["progress"]]==[z["tag"] for z in ref["tail"]["progress"]],
              "same handover files")
        controls=series(x,setting[-1])
        check(signatures.setdefault(setting[0],controls)==controls,"identical logical work and pool snapshots")
        data[key]=(x,meta)
    check(len(builds)==1,"same linked build for every stage")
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
