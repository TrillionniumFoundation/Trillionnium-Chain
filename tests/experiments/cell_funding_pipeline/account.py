"""Offline verification by replaying confirmed transaction slots and both closed snapshots."""
import argparse
from collections import Counter
import json
from pathlib import Path

from pipeline import HERE, PREVIOUS, ROOT, driver, programs, provenance, require, sha, MARKS
from verify import SIZES, status, counts, prefix, compare_native, compare_copy, strict, valid_id

BACKENDS=("authenticated","growth")
CUTS=(14,16,18,19)


def predict(width,spare,miss):
    """Compute individual earliest task heights by consuming explicit per-block slots."""
    require(1<=width<=4 and 0<=spare<=3 and 0<=miss<=3,"inputs")
    available=[h for h in range(1,9) for _ in range(width)]
    initial=available[:4+spare]
    start=initial[3]+6
    residual=[h for h in available[4+spare:] if h>start]
    deficit=max(0,miss-spare)
    success=deficit<=len(residual)
    final=initial+(residual[:deficit] if success else [])
    stop=final[3+miss]+6 if success else start
    require(7<=start<=stop<=14 and max(initial)<=start,"timing")
    return initial,final,start,stop,success


def observe(seen,heights,txs,h):
    due=[k for k in heights if k<=h]
    expected=[[v,h-v,2*(h-v),12,h-v>=6] for v in due]
    require(valid_id(seen["tip"]) and strict(seen,dict(ancestry=h,height=h,clock=10*h+1,
            bodies=len(set(due)),items=expected,tip=seen["tip"])),"observed confirmations")
    for k,block in zip(heights,txs):
        if k==h:
            require(block[2]==seen["tip"],"included tip")


def check(row,backend,q,p,c):
    require(strict([row[k] for k in ["backend","width","spare","cut"]],[backend,q,p,c]),"scenario")
    copied,completed,_=status(c)
    miss=3-copied
    a,z,start,stop,served=predict(q,p,miss)
    setup=row["setup"]
    local=row["local"]
    before=setup["observations"]
    middle=local["observations"]
    txs=local["transactions"]
    require(setup["transactions"]==txs[:len(a)] and len(txs)==len(z) and
        all(len(t)==3 and all(map(valid_id,t)) for t in txs) and
        all(len({t[i] for t in txs})==len(z) for i in [0,1]),"funding identity")
    require(valid_id(setup["commitment"]) and row["marker"]==f"observed {c} {MARKS[c-1]}","effect prefix")
    require(len(before)==start and len(middle)==stop-start+1 and strict(before[-1],middle[0])
            and strict(middle[-1],row["again"]["observation"]),"observation windows")
    seen=before+middle[1:]
    require(len(set(s["tip"] for s in seen))==stop,"distinct tips")
    for h,s in enumerate(seen,1):
        observe(s,z,txs,h)
    require(len(before[-1]["items"])>=4 and all(v[-1] for v in before[-1]["items"][:4]) and
            not before[-2]["items"][3][-1],"first original readiness")

    require(local["admit"] is served and local["repair"]==(SIZES[copied:] if served else []),
            "confirmed repairs")
    if served:
        require(all(v[-1] for v in seen[-1]["items"][:4+miss]) and
                not seen[-2]["items"][3+miss][-1],"earliest joint readiness")
    def book(at,height,n=0):
        target=counts(at,n)
        target.update(height=height,byte_blocks=651*30)
        return target
    first=local["initial"]
    compare_native(first,book(c,start),before[-1]["tip"])
    objects=[[int(i<copied),s if i<copied else 0,0,4096] for i,s in enumerate(SIZES)]
    compare_copy(row["initial"],first,prefix(c),objects,[])
    end=local["dispatch"]["ledger"]
    receipt=None
    if served:
        compare_native(end,book(25,stop,miss),seen[-1]["tip"])
        slots=[[1,s if i<copied else 0,s if i>=copied else 0,4096] for i,s in enumerate(SIZES)]
        events=prefix(c)+"0134"*miss+"4"*(4-completed)
        compare_copy(row["final"],end,events,slots,SIZES[copied:])
        receipt=local["dispatch"]["result"]["receipt"]
        require(valid_id(receipt),"receipt")
    else:
        require(strict(end,first) and strict(row["initial"],row["final"]),"unchanged pending")
    def data(replay):
        result=(dict(read=651,receipt=receipt,replay=replay) if served else
                dict(read=0,error="NATIVE_CELL_OWNER: cell: chunk digest"))
        return dict(ledger=end,result=result,service=served,
                    horizon=[served and h<=16 for h in range(stop+1,stop+7)])
    require(strict(local["dispatch"],data("Pending")) and strict(row["again"]["read"],data("Done")),
            "service and disconnected read")
    batches=before+middle+[row["again"]["observation"]]
    used=miss if served else 0
    return Counter(cases=1,complete=int(served),active_tasks=used,extra_tasks=len(z)-4,
                   unused=len(z)-4-used,extra_bytes=239*(len(z)-4),
                   repair_bytes=sum(local["repair"]),service_blocks=(16-stop if served else 0),
                   observed_blocks=sum(data("Done")["horizon"]),read_calls=len(batches),
                   txn_observations=sum(len(v["items"]) for v in batches),
                   unconfirmed_surplus=sum(not v[4] for v in seen[-1]["items"][4+used:]))


def verify(folder):
    record=json.loads((folder/"metadata.json").read_bytes())
    prior=json.loads((PREVIOUS/"observations/metadata.json").read_bytes())
    require(record["production"] is False and record["schema"]==1,"scope")
    require(record["base"]==provenance()==prior["inputs"] and
            record["profile"]==sha((ROOT/"config/pon/devnet-v1.json").read_bytes())==prior["profile"],
            "profile and native source")
    require(record["code"]==sha(driver()) and record["marker"]==sha(programs()["instrumented"])
            and record["script"]==sha((HERE/"pipeline.py").read_bytes()),"programs")
    binaries=record["binaries"]
    require(set(binaries)=={"lease-instrumented","funding-pipeline"} and
            all(map(valid_id,binaries.values())) and len(set(binaries.values()))==2,"executables")
    for mode,libraries in record["libraries"].items():
        require(set(libraries)==set(prior["libraries"][mode]),"library set")
        for name,item in libraries.items():
            ref=prior["libraries"][mode][name]
            require(item["features"]==ref["features"] and item["profile"]==ref["profile"] and
                    valid_id(item["sha256"]),"build configuration")
    require(set(record["libraries"])=={"control","instrumented"},"two builds")
    names={f"{b}-{q}-{p}.jsonl" for b in BACKENDS for q in range(1,5) for p in range(4)}
    require(names==set(record["files"])=={f.name for f in folder.glob("*.jsonl")},"complete matrix")
    plans={key:Counter() for key in ("0","1","2","3","adaptive")}
    per_width={str(q):{} for q in range(1,5)}
    all_cases=Counter()
    roots=set()
    tx_ids={}
    for name in sorted(names):
        f=folder/name
        require(record["files"][name]==sha(f.read_bytes()),"record bytes")
        b,w,s=f.stem.split("-")
        q,p=int(w),int(s)
        observations=[json.loads(line) for line in f.read_text().splitlines()]
        require(len(observations)==len(CUTS),"all interruption cases")
        cells=per_width[w].setdefault(s,Counter())
        for c,row in zip(CUTS,observations):
            counts_now=check(row,b,q,p,c)
            require(strict(row["setup"],observations[0]["setup"]),"information available at signing")
            roots.add(row["setup"]["commitment"])
            for j,t in enumerate(row["local"]["transactions"]):
                require(tx_ids.setdefault((b,j),t[:2])==t[:2],"same task and transaction identifiers")
            plans[s].update(counts_now)
            cells.update(counts_now)
            all_cases.update(counts_now)
            if p==(0 if q==4 else 3):
                plans["adaptive"].update(counts_now)
    require(len(roots)==1 and len(tx_ids)==14,"common release, seven sender entries per backend")
    return dict(total=all_cases,by_spares=plans,by_width=per_width)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",nargs="?",type=Path,default=HERE/"observations")
    args=parser.parse_args()
    print(json.dumps(verify(args.folder),indent=2,sort_keys=True))
