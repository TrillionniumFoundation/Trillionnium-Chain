"""Reconstruct original values, placements, range reads, missing-page sets and cache states."""
import argparse
from itertools import product
import json
from pathlib import Path

from oracle import (HERE,GENS,U,MODES,TYPES,need,numeric,graph,geometry,map_bytes,
                    capacities,identity)

FROZEN=HERE/"records"
DIGEST="9ffa78a2e76c2f79ecb4c646a46bc47d7929357caf303b7ba3c3e52f8c910d05"


def load(path):
    return json.loads(path.read_bytes())


def pin():
    files=[HERE/(k+".py") for k in ("build","device","matrix","prepare","read","receive","relay","trial")]
    files+=sorted(FROZEN.glob("*.json"))+sorted((FROZEN/"local").glob("*"))+sorted((FROZEN/"offers").glob("*"))
    listing="".join(f"{identity(f.read_bytes())[1]}  {f.relative_to(HERE)}\n" for f in files)
    need(identity(listing.encode())[1]==DIGEST,"retained captures")


def verify_row(observed,expected):
    need(observed["elapsed"]>0 and observed["cpu"]>0,"positive measurement")
    test={k:v for k,v in observed.items() if k not in ("elapsed","cpu")}
    need(test==expected,("measurement",test,expected))


def compare(rows,sequence,versions,gr,extents,costs,control,limit):
    cache={}
    hold=0
    seen=set()
    declarations=set()
    predicted=[]
    for (g,flavor,k),row in zip(sequence,rows,strict=True):
        ids=gr["all"][g]
        if flavor=="scatter":
            ids=[ids[i] for i in gr["points"]]
        if flavor=="keep":
            ids=gr["fresh"][4][:k]
        demand=list(dict.fromkeys(ids))
        missed=[x for x in demand if x not in cache]
        blocked=[x for x in missed if flavor=="blocked" and gr["owner"][x]==4]
        lengths=gr["objects"]
        exp=dict(g=g,refs=len(demand),hits=len(demand)-len(missed),
                 control=0 if g in declarations else control[g],
                 short=[len(blocked),sum(len(lengths[x]) for x in blocked)],
                 data=0,calls=0,decoded=0,repeated=0,peak=hold)
        declarations.add(g)
        if not blocked:
            groups={extents[x] for x in missed}
            exp.update(calls=2*len(groups),data=sum(costs[t][0] for t in groups),
                       repeated=sum(costs[t][0] for t in groups&seen),
                       decoded=sum(costs[t][1] for t in groups))
            seen.update(groups)
            if flavor!="blocked":
                for x in demand:
                    n=len(lengths[x])
                    if n>limit:
                        continue
                    if x in cache:
                        cache.pop(x)
                        hold-=n
                    while hold+n>limit:
                        hold-=cache.pop(next(iter(cache)))
                    cache[x]=n
                    hold+=n
                    exp["peak"]=max(hold,exp["peak"])
            if flavor=="keep":
                exp["output"]=identity(b"".join(lengths[x] for x in ids))
            else:
                kind="scatter" if flavor=="scatter" else "full"
                exp["output"],exp["numeric"]=versions[g][1][kind]
        exp["used"]=hold
        verify_row(row,exp)
        predicted.append(exp)
    return predicted


def check_layout(folder,versions,gr,u,mode,kind,geo,pub):
    key=f"{u}-{mode}-{kind}"
    records=load(folder/(key+".json"))
    descriptors,extents,costs,sizes=geo
    controls={}
    for g,p in zip(GENS,pub[key],strict=True):
        raw,compressed=map_bytes(gr,descriptors,u,mode,kind,g)
        controls[g]=len(compressed)
        objs=gr["fresh"][g]
        need(p["allocation"]>=sum(sizes[g])+len(compressed),"logical file length")
        verify_row(p,dict(g=g,new=len(objs),raw=sum(len(gr["objects"][x]) for x in objs),
                       deps=sorted({gr["owner"][x] for x in gr["all"][g]}),refs=len(gr["all"][g]),
                       groups=len({extents[x] for x in objs}),data=sizes[g],view=[len(raw),len(compressed)],
                       allocation=p["allocation"]))
    total=sum(map(len,gr["objects"]))
    need(len(records)==12,"trace coverage")
    args=(versions,gr,extents,costs,controls)
    for flavor,limit in product(("full","scatter"),(0,131072,1573202,total)):
        series=records[f"{flavor}-{limit}"]
        expected=compare(series,[(g,flavor,0) for g in GENS*2],*args,limit)
        if limit==total:
            need(all(x["data"]+x["control"]==0 for x in expected[6:]),"entirely warm")
    for retained in (0,4,8,9):
        seq=([(4,"keep",retained)] if retained else [])+[(g,"blocked",0) for g in GENS]
        compare(records[f"partial-{retained}"],seq,*args,total)
    return sum(len(x) for x in records.values())


def run(folder):
    pub=load(folder/"publication.json")
    need(len(pub)==12,"layouts")
    versions={g:numeric(g) for g in GENS}
    observed=0
    for unit in U:
        gr=graph(versions,unit)
        sizes,readable=capacities(gr)
        print("unit",unit,"union",sizes[GENS],"generations 5 and 7",sizes[5,7],
              "ready combinations",len(readable),"mapped states",sum(readable.values()),flush=True)
        for mode in MODES:
            for indexed,kinds in ((False,("bundle","ranges")),(True,("indexed",))):
                geo=geometry(gr,unit,mode,indexed)
                for k in kinds:
                    observed+=check_layout(folder,versions,gr,unit,mode,k,geo,pub)
    need(observed==1476,"all requests")
    print("PASS layout checks",observed,"requests,",2*63*64,"retention cases",flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--records",type=Path,default=FROZEN)
    a=p.parse_args()
    pin()
    from jobs import receipts
    receipts()
    run(a.records)
