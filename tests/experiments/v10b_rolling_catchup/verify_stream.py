"""Validate byte-exact dual-owner development replay and live arrival records."""
import argparse
from pathlib import Path
import json

import rolling as a
from rolling import HERE,check,digest

v=a.prior.bootstrap.v
compact=v.compact
PARTS=("sample","initial","probes","answers","tail")
SECOND=10**9


def details(x,origin,h,genesis):
    check(x[:5]==[origin,h,genesis+10*h,h-origin>=6,256] and x[3] is (h-origin>=6)
          and x[5]>0 and a.previous.valid(x[6]),"reply identity")


def live(data,n,last,cadence,genesis,startup):
    trace=data["trace"]
    check(len(trace)==last-n and data["distinct"]==last//16*2560,"unique transfer total")
    prev=startup
    production=0
    ids=set()
    for h,row in enumerate(trace,n+1):
        check(len(row)==17 and row[0]==h and all(a.previous.valid(row[k]) for k in (1,3,4,5)),
              "observed live packet")
        ids.add(row[1])
        check(row[2]==49508+201*256*v.prior.populated(h),"encoded length")
        stamps=row[6:15]
        check(all(type(i) is int and 0<i<2**64 for i in stamps) and
              all(p<q for p,q in zip(stamps,stamps[1:])),"ordered production and application clocks")
        check(row[6]>=max(production,10*SECOND+(h-n-1)*cadence) and row[9]>=prev,
              "actual producer and receiver order")
        production,prev=row[8],row[14]
        expected=sum(v.prior.populated(i) for i in range(n+1,h-5))*256
        check(row[15]==expected,"first positives only")
        due=[h-d for d in (5,6) if h-d>n and v.prior.populated(h-d)]
        for item,origin in zip(row[16],due,strict=True):
            details(item,origin,h,genesis)
    check(len(ids)==last-n,"distinct live ids")
    p=data["progress"]
    before,after=p["before"],p["after"]
    check(before==after and len(before)==7 and a.previous.valid(p["tag"]) and p["bytes"]>0,
          "all persisted handoff observations")
    for i,answer in enumerate(before,1):
        details(answer,n+i,n+7,genesis)
    check(before[:2]==list(reversed(trace[6][16])) and sum(row[3] for row in before)==1,
          "one positive and six pending groups at handoff")
    cuts=[trace[6][13],*p["times"],trace[6][14]]
    check(len(cuts)==7 and all(l<r for l,r in zip(cuts,cuts[1:])),"durable handoff order")
    check(prev<data["closed"]<data["reopened"]<data["recovered"]<data["checked"],"final restart")
    origins=[i for i in range(1,last+1) if v.prior.populated(i)]
    for record,origin in zip(data["rechecked"],origins,strict=True):
        a.previous.occurrence(record,origin,last,256)
    check(len(origins)*256==data["distinct"] and data["rechecked"][-1][-1]==trace[-1][16][-1][-1],
          "complete requery at final tip")


def initial(x,n,history):
    check(x["bindings"]==[n,0,n,0,0] and len(x["rows"])==len(x["probes"])==n,
          "complete archived prefix")
    prev=x["opened"]
    pools=None
    for row,p,ref in zip(x["rows"],x["probes"],v.reference(256)[:n],strict=True):
        h=ref["h"]
        check(row[:2]==[h,history["timestamp"]+10*n] and len(row)==9,"initial observation clock")
        check(0<prev<=row[2] and all(l<r for l,r in zip(row[2:],row[3:])),"initial clocks")
        prev=row[-1]
        pools=v.prior.pool_progress(pools,p[2])
        check(p[2]==ref["pools"],"all retained pools")
        for j,k in enumerate(("admit","activate")):
            stats=v.prior.counters(p[j],j,row[4+2*j]-row[3+2*j])
            check(all(stats[name]==ref[k][name] for name in v.prior.COUNT_FIELDS),
                  "same 52 non-time fields")
    expected=[(origin,h) for phase,origin,h in v.intervals(n) if not phase]
    for row,(origin,h) in zip(x["responses"],expected,strict=True):
        check(row[:5]==[origin,h,history["timestamp"]+10*n,h-origin>=6,256] and
              row[3] is (h-origin>=6) and row[5]>0 and a.previous.valid(row[-1]),"prefix answers")
    check(x["responses"][-1][-1]==history["final"][-1][-1],"identical last prefix reply")


def case(stage,raw,meta):
    n,last,cadence=a.STAGES[stage]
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
    return obj


def native(folder,stage):
    meta=v.prior.packed(folder/"receipt.json")
    obj=case(stage,(folder/"job-0.json").read_bytes(),meta)
    return meta,obj


def pack(src,dst,append=()):
    jobs={stage:native(src/stage,stage) for stage in (append or a.STAGES)}
    dst.mkdir(parents=True,exist_ok=bool(append))
    for stage,(meta,obj) in jobs.items():
        check(not (dst/f"{stage}.json").exists(),"fresh pack target")
        (dst/f"{stage}.json").write_bytes(compact(meta))
        x=dict(obj["joining"])
        parts=(obj["sample"],x,x.pop("probes"),x.pop("responses"),x.pop("tail"))
        for label,payload in zip(PARTS,parts,strict=True):
            data=compact(payload)
            text=v.prior.encode(data)
            check(v.prior.decode(text)==data and len(text)<50000,"bounded record")
            (dst/f"{stage}-{label}.z64").write_bytes(text)


def recover(folder,stage):
    meta=v.prior.packed(folder/f"{stage}.json")
    sample,x,probes,answers,tail=[json.loads(v.prior.decode((folder/f"{stage}-{label}.z64").read_bytes()))
                                  for label in PARTS]
    x.update(probes=probes,responses=answers,tail=tail)
    raw=compact(dict(history=v.prior.history(a.STAGES[stage][0],256),joining=dict(sorted(x.items())),sample=sample))
    return raw,case(stage,raw,meta)["joining"],meta


def read(folder):
    data={}
    controls={}
    executables=set()
    common=None
    for stage in a.STAGES:
        raw,x,meta=recover(folder,stage)
        executables.add(meta["build"]["binary"])
        if stage!="smoke":
            if common is None:
                common=x["responses"],x["tail"]["progress"]["before"]
            check(common==(x["responses"],x["tail"]["progress"]["before"]),"same startup and switch answers")
            for row in x["tail"]["trace"]:
                payload=row[:6]+row[15:]
                check(controls.setdefault(row[0],payload)==payload,"same history and live answers at every shared tip")
        data[stage]=x
    check(len(executables)==1,"one observer binary")
    check(data["paced"]["tail"]["rechecked"]==data["busy"]["tail"]["rechecked"],"same long recovery")
    for mode in ("edge","edge2","edge3"):
        check(data[mode]["tail"]["rechecked"]==data["busy"]["tail"]["rechecked"],"same spacing trial recovery")
    for mode in ("renew","renew2"):
        check(data[mode]["tail"]["rechecked"]==data["steady"]["tail"]["rechecked"],"same short recovery")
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
