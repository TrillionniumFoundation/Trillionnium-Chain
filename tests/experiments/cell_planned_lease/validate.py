"""Check each planned horizon against the earlier funding histories and native custody rules."""
import argparse
from collections import defaultdict
from functools import lru_cache
import json
from pathlib import Path

from plan import HERE, PRIOR, BASE, programs, driver, sha, require
from trial import BACKENDS, ROOT, provenance
import sys
sys.path.insert(0,str(PRIOR))
from check import verify_case, case_id
from verify import SIZES, status, counts, prefix, compare_native, compare_copy, strict, valid_id


@lru_cache(None)
def references():
    folder=PRIOR/"observations"
    files=json.loads((folder/"metadata.json").read_bytes())["files"]
    rows={}
    for f in sorted(folder.glob("*.jsonl")):
        require(sha(f.read_bytes())==files[f.name],"funding references")
        for line in f.read_text().splitlines():
            r=json.loads(line)
            if r["policy"]=="confirmed":
                verify_case(r)
                rows[case_id(r)[:4]]=r
    require(len(rows)==24,"references")
    return rows


def labels():
    for b in BACKENDS:
        for n,c in [(3,14),(2,16),(1,18)]:
            for q in range(1,n+1):
                for h in [4,5]:
                    for mode in ("all","bounded"):
                        yield b,c,q,h,mode,0
                    if n==3:
                        yield b,c,q,h,"bounded",1


def label(row):
    return tuple(row[k] for k in ["backend","cut","width","start","policy","delay"])


def check_one(row):
    b,c,q,h,p,late=label(row)
    require(label(row) in set(labels()),"case")
    old=references()[b,c,q,h]
    slots=next(k for k in range(1,4) if k*q>=3)
    d=h+slots+6 if p=="bounded" else 14
    e=d+2
    require((row["deadline"],row["end"])==(d,e) and e<=16,"advance terms")
    root=row["setup"]["commitment"]
    require(valid_id(root) and root!=old["setup"]["commitment"] and
            strict(row["setup"],dict(old["setup"],commitment=root)) and row["marker"]==old["marker"],
            "new contract or original funding")
    local=row["local"]
    copied,completed,_=status(c)
    sizes=SIZES[copied:]
    n=len(sizes)
    if not late:
        require(all(strict(old["local"][k],local[k]) for k in ("transactions","observations")),
                "matched native funding history")
    require(len(local["transactions"])==n and
            all(len(t)==3 and all(map(valid_id,t)) for t in local["transactions"]) and
            [t[:2] for t in local["transactions"]]==[t[:2] for t in old["local"]["transactions"]],
            "transaction identity")
    start=h+late
    heights=[start+1+i//q for i in range(n)]
    t=max(heights)+6
    need=t+2
    ok=t<=d
    require(t<16 and local["dispatch_height"]==t,"height")
    seen=local["observations"]
    require(len(seen)==7 and len({v["tip"] for v in seen})==7 and
            seen[0]["tip"]==local["transactions"][-1][2],"observed tips")
    for k,v in enumerate(seen):
        j=max(heights)+k
        require(valid_id(v["tip"]) and strict(v,dict(height=j,tip=v["tip"],clock=1+10*j,
            ancestry=j,bodies=len(set(heights)),
            items=[[u,j-u,2*(j-u),12,j-u>=6] for u in heights])),"confirmation conditions")
    require(local["repair"]==(sizes if ok else []) and
            local["refusal"]==(None if ok else "NATIVE_CELL_OWNER: BUDGET_NATIVE_EFFECT_WINDOW"),
            "dispatch window")
    # A new root charges every declared byte-block. Existing member terms
    # and the monetary caps do not change across these alternative contracts.
    def expected(complete):
        v=counts(25,n) if complete else counts(c)
        v["byte_blocks"]=651*(15+e-1)
        return v
    initial=local["initial"]
    expect=expected(False)
    expect["height"]=start
    compare_native(initial,expect,row["setup"]["tip"] if start==4 else None)
    require(initial["journal"]!=old["initial"]["journal"],"new binding journal")
    objects=[[int(i<copied),s if i<copied else 0,0,4096] for i,s in enumerate(SIZES)]
    compare_copy(row["initial"],initial,prefix(c),objects,[])
    after=local["dispatch"]["ledger"]
    current=expected(ok)
    current["height"]=t
    compare_native(after,current,seen[-1]["tip"])
    horizon=[ok and u<=e for u in range(t+1,t+7)]
    if ok:
        receipt=local["dispatch"]["result"]["receipt"]
        require(valid_id(receipt) and need<=e,"receipt and horizon")
        final_objects=[[1,s if i<copied else 0,s if i>=copied else 0,4096] for i,s in enumerate(SIZES)]
        compare_copy(row["final"],after,prefix(c)+"0134"*n+"4"*(4-completed),final_objects,sizes)
    else:
        require(strict(row["initial"],row["final"]) and initial["journal"]==after["journal"],
                "no physical dispatch")
    def readback(mode):
        out=(dict(read=651,replay=mode,receipt=receipt) if ok else
             dict(read=0,error="NATIVE_CELL_OWNER: cell: chunk digest"))
        return dict(service=ok,ledger=after,horizon=horizon,result=out)
    require(strict(local["dispatch"],readback("Pending")) and
            strict(row["again"],dict(observation=seen[-1],read=readback("Done"))),"reopened horizons")
    return dict(root=root,service=sum(horizon),extra=651*(e-12),end=e,late=late,
                receipt=receipt if ok else None)


def verify(folder):
    meta=json.loads((folder/"metadata.json").read_bytes())
    ref=json.loads((PRIOR/"observations/metadata.json").read_bytes())
    require(meta["schema"]==1 and meta["production"] is False and
            meta["inputs"]==provenance()==ref["parent"] and meta["sender"]==sha(driver())==ref["driver"]
            and meta["profile"]==sha((ROOT/"config/pon/devnet-v1.json").read_bytes())==ref["development"],
            "inputs")
    programs_now=programs()
    require(meta["scripts"]=={n:sha((HERE/n).read_bytes()) for n in ("plan.py","trial.py")} and
            meta["code"]=={k:sha(v) for k,v in programs_now.items()} and
            set(meta["binaries"])==set(programs_now) and len(set(meta["binaries"].values()))==3 and
            all(map(valid_id,meta["binaries"].values())),"executables")
    libraries=meta["libraries"]
    require(set(libraries)=={"control","instrumented"},"library builds")
    for mode,items in libraries.items():
        parent=ref["libraries"][mode]
        require(set(items)==set(parent),"library set")
        for k,v in items.items():
            require(valid_id(v["sha256"]) and all(v[a]==parent[k][a] for a in ("profile","features")),k)
            require((libraries["control"][k]!=libraries["instrumented"][k])==(k=="trnm_pon_node"),
                    "unrelated change")
    paths={f"runs-{i:02}.jsonl" for i in range(12)}
    require(set(meta["files"])==paths=={f.name for f in folder.glob("*.jsonl")},"files")
    rows={}
    for name in sorted(paths):
        f=folder/name
        require(sha(f.read_bytes())==meta["files"][name],"digest")
        lines=f.read_text().splitlines()
        require(len(lines)==5,"count")
        for line in lines:
            r=json.loads(line)
            key=label(r)
            require(key not in rows,"duplicate")
            rows[key]=check_one(r)
    require(set(rows)==set(labels()),"coverage")
    groups=defaultdict(list)
    mapping=defaultdict(set)
    for key,v in rows.items():
        mapping[v["end"]].add(v["root"])
        groups["delayed" if v["late"] else key[4]].append(v)
    require(len({v["root"] for v in rows.values()})==len(mapping)==4 and
            all(len(s)==1 for s in mapping.values()),"distinct contract roots")
    require(len({v["receipt"] for v in rows.values() if v["receipt"]})==4,"distinct receipts")
    return {k:dict(cases=len(a),extra_byte_blocks=sum(x["extra"] for x in a),
                   service_blocks=sum(x["service"] for x in a),
                   two_blocks=sum(x["service"]>=2 for x in a),
                   refused=sum(not x["service"] for x in a)) for k,a in groups.items()}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path,nargs="?",default=HERE/"observations")
    print(json.dumps(verify(p.parse_args().folder),indent=2))
