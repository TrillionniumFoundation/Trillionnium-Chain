"""Check the original state transitions, typed row comparisons and post-recovery extraction."""
import argparse
import json
from pathlib import Path

import generate_scope as a
from generate_scope import HERE,check,digest
import verify_horizon as h
from verify_horizon import v,compact,live,p

PARTS=(*h.PARTS,*(f"m{i}" for i in range(4)))
ORDERS=[[1,8,32],[32,8,1],[8,32,1],[1,32,8],[32,1,8],[8,1,32]]


def volume(height):
    loaded=10*(height//16)+min(height%16,10)
    return 49508*height+51456*loaded


def walk(q,head):
    check(len(q)==20 and all(type(k)==int and k>=0 for k in q),"typed scope observation")
    check(q[1] in (0,1) and q[2] in (0,1) and q[3] in range(4),"scope flags")
    check(q[5]==head+1 and q[7:10]==[2*head+1,head+1,head] and q[11]==1,"complete walk")
    check(q[6]>=4*(head+1) and q[12]>0 and q[13]==volume(head) and q[14]>0,"events and payload widths")
    check(q[15]>0 and q[17]>=max(q[4],q[18],q[19]),"bounded scope samples")


def extraction(t):
    samples=t["extracts"]
    last=t["trace"][-1][0]
    check(len(samples)==72,"all six balanced orders for each projection")
    totals={}
    for j,z in enumerate(samples):
        check(len(z)==8 and all(type(k)==int and k>=0 for k in z),"typed timing")
        kind,r,pos,width,keys,queries,count,ns=z
        check((kind,r,pos)==(j//18,(j//3)%6,j%3) and ORDERS[r][pos]==width,"balanced extraction order")
        check(keys==[2*last+1,last+1,last,last+1][kind] and queries==(keys+width-1)//width,"SQL count")
        check(count>0 and totals.setdefault(kind,count)==count and (kind==3 or count==keys),"same returned rows")
        check(ns>0,"timer")
    check(sum(z[-1] for z in samples)<=t["extract_ns"],"enclosing benchmark wall")
    return totals


def series(x,mode):
    n=len(x["rows"])
    tail=x["tail"]
    pools=x["probes"][-1][2][-1]
    identity=[]
    old=None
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
            check(len(obs)==(2-j if mode else 0),"number of observed walks")
            if mode:
                for k,q in enumerate(obs):
                    walk(q,height-k)
                for i,key in ((7,"record_calls"),(8,"packet_calls"),(10,"delta_rows_observed"),
                              (12,"record_bytes_observed"),(13,"packet_bytes_observed"),(15,"verify_history_wall_ns")):
                    check(sum(u[i] for u in obs)<=d[key],"nested observations "+key)
            observed.append([d[k] for k in v.prior.COUNT_FIELDS])
        if mode:
            new,parent=first
            active=second[0]
            check(new[5:15]==active[5:15],"same shape after activation")
            check(old is None or old[5:15]==parent[5:15],"next parent shape")
            check(new[16]==parent[16]==sum(parent[5:12]) and active[16]==0,"exact suffix length")
            old=new
        identity.append((observed,snap))
        if (height-n-1)%(16 if n==16 else 80)==6:
            pools=None
    totals=extraction(tail)
    if mode:
        check(old[10]==totals[3],"all delta rows after recovery")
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
          r["wall_ns"]>=x["tail"]["checked"]+x["tail"]["extract_ns"]+obj["sample"]["checked"],"scope and elapsed time")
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
