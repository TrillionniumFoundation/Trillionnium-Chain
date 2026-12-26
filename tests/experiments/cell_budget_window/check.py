"""Cross-check the observed scheduler against independent capacity and journal formulas."""
import argparse
import json
from pathlib import Path

from source import BASE, HERE, driver, sha, require
from replay import BACKENDS
from run import MARKS, provenance
from verify import (SIZES, compare_copy, compare_native, counts, prefix,
                    status, strict, valid_id, validate)


def baseline(backend,cut):
    data=BASE/"observations"
    p=data/f"{backend}-{cut//5}.jsonl"
    digest=json.loads((data/"metadata.json").read_bytes())["files"][p.name]
    require(sha(p.read_bytes())==digest,p.name)
    row=json.loads(p.read_text().splitlines()[cut%5])
    validate(row,backend,cut)
    return row


def keys():
    for b in BACKENDS:
        for c,n in [(14,3),(16,2),(18,1)]:
            for q in range(1,n+1):
                for h in range(8,12):
                    for policy in ("guard","send"):
                        yield b,c,q,h,policy
        for h in (11,12):
            yield b,19,1,h,"send"


def key(row):
    return tuple(row[k] for k in ["backend","cut","width","start","mode"])


def expected(cut,q,start,guard):
    copied,_,_ = status(cut)
    need=3-copied
    # Only future block slots up to and including height 11 can fund a
    # new repair. The sender stops at the first refused dispatch.
    capacity=max(0,11-start)*q
    held=guard and capacity<need
    sent=0 if held else min(need,capacity+q)
    done=min(sent,capacity)
    chunks=[[start+1+i//q,min(q,sent-i)] for i in range(0,sent,q)]
    return held,sent,copied,done,chunks


def validate_window(row):
    b,c,q,start,mode=key(row)
    require(key(row) in set(keys()),"case")
    require(set(row)=={"backend","cut","width","start","mode","marker","setup",
                       "prefix","first","after","last"},"fields")
    base=baseline(b,c)
    require(row["marker"]==f"observed {c} {MARKS[c-1]}" and
            strict(row["setup"],base["setup"]) and strict(row["prefix"],base["persisted"]),
            "pinned setup or exit")
    held,sent,n,r,blocks=expected(c,q,start,mode=="guard")
    h=start+len(blocks)
    sizes=SIZES[n:n+r]
    ok=n+r==3
    target=base["offline"]["outcome"]["receipt"]
    failure="NATIVE_CELL_OWNER: BUDGET_NATIVE_EFFECT_WINDOW" if sent>r else None
    serves=ok and h<12

    def outcome(replay):
        if ok:
            return dict(read=651,receipt=target,replay=replay)
        return dict(read=0,error="NATIVE_CELL_OWNER: cell: chunk digest")

    first=row["first"]
    before=first["before"]
    after=first["after"]
    expect=counts(c)
    expect["height"]=start
    compare_native(before,expect)
    require(before["journal"]==row["prefix"]["journal"],"changed before repair")
    expect.update(height=h, sequence=len(prefix(c))+4*r, claims=4+r,
                  budgets=4+r,money=1000+200*r,repair_limit=sum(sizes),repaired=sum(sizes))
    if ok:
        expect.update(sequence=16+4*r,catalog=2,active=1,incomplete=0,pending=0)
    compare_native(after,expect)
    require((after["tip"]!=before["tip"])==bool(blocks),"chain progress")
    if held:
        require(after==before,"held changes")
    events=prefix(c)+"0134"*r
    if ok:
        events+="4"*(16+4*r-len(events))
    objects=[[int(i<n+r),size if i<n else 0,size if n<=i<n+r else 0,4096]
             for i,size in enumerate(SIZES)]
    compare_copy(row["after"],after,events,objects,sizes)
    if not r:
        require(row["after"]==(base["final"] if ok else base["persisted"]), "unchanged journal")

    common=dict(service=serves,expired=int(h>=12),after=after)
    require(strict(first,dict(**common,before=before,missing=list(range(n,3)),sent=sent,
               blocks=blocks,tx_bytes=239*sent,repair=sizes,failure=failure,
               held=held,outcome=outcome("Pending"))),("dispatch",key(row)))
    require(strict(row["last"],dict(**common,before=after,missing=[],sent=0,
               blocks=[],tx_bytes=0,repair=[],failure=None,held=False,
               outcome=outcome("Done"))),("reopen",key(row)))
    return ok


def totals(rows):
    f=[r["first"] for r in rows]
    return dict(rows=len(f),service=sum(x["service"] for x in f),
                held=sum(x["held"] for x in f),tasks=sum(x["sent"] for x in f),
                blocks=sum(len(x["blocks"]) for x in f),tx_bytes=sum(x["tx_bytes"] for x in f),
                repairs=sum(len(x["repair"]) for x in f),repair_bytes=sum(sum(x["repair"]) for x in f),
                expired=sum(x["expired"] for x in f),refusals=sum(x["failure"] is not None for x in f),
                partial_bytes=sum(sum(x["repair"]) for x in f if not x["service"]),
                reads=sum(x["outcome"]["read"]==651 for x in f))


def check(folder):
    m=json.loads((folder/"metadata.json").read_bytes())
    parent=json.loads((BASE/"observations/metadata.json").read_bytes())
    require(m["schema"]==1 and m["production"] is False and
            m["parent"]==parent["provenance"]==provenance() and m["program"]==sha(driver()),
            "pinned source")
    require(m["scripts"]=={n:sha((HERE/n).read_bytes()) for n in ["schedule.rs","source.py","replay.py"]},
            "schedule sources")
    require(set(m["binaries"])=={"control","instrumented","sponsor"} and
            len(set(m["binaries"].values()))==3 and all(map(valid_id,m["binaries"].values())),
            "drivers")
    require(set(m["libraries"])=={"control","instrumented"},"library pair")
    a,d=[m["libraries"][k] for k in ("control","instrumented")]
    require(set(a)==set(d)==set(parent["metadata"]["control"]),"linked crates")
    for k in a:
        for group in ("control","instrumented"):
            v=m["libraries"][group][k]
            require(all(v[x]==parent["metadata"][group][k][x] for x in ["features","profile"])
                    and valid_id(v["sha256"]),("link",k))
        require((a[k]!=d[k])==(k=="trnm_pon_node"),"unrelated library changed")
    files={f"{b}-{i}.jsonl" for b in BACKENDS for i in range(5)}
    require(files==set(m["files"])=={f.name for f in folder.glob("*.jsonl")},"file set")
    rows={}
    for filename in sorted(files):
        p=folder/filename
        require(sha(p.read_bytes())==m["files"][filename],filename)
        lines=p.read_text().splitlines()
        require(len(lines)==10,"ten per file")
        for line in lines:
            r=json.loads(line)
            require(key(r) not in rows and filename.startswith(r["backend"]+"-"),"duplicate or backend")
            validate_window(r)
            rows[key(r)]=r
    require(set(rows)==set(keys()), "case coverage")
    for (b,c,q,h,mode),v in rows.items():
        if mode!="guard":
            continue
        old=rows[b,c,q,h,"send"]
        require(v["first"]["before"]==old["first"]["before"] and
                v["first"]["service"]==old["first"]["service"],"paired decision")
        if not v["first"]["held"]:
            require(v==dict(old,mode="guard"),"guard changed feasible execution")
    ops=[v for v in rows.values() if v["cut"]!=19]
    result={"total":totals(rows.values()),"already_copied":totals([v for v in rows.values() if v["cut"]==19])}
    for mode in ["send","guard"]:
        selected=[v for v in ops if v["mode"]==mode]
        result[mode]=totals(selected)
        result[mode+"_serial"]=totals([v for v in selected if v["width"]==1])
        result[mode+"_all_at_once"]=totals([v for v in selected if v["width"]==len(v["first"]["missing"])])
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path,nargs="?",default=HERE/"observations")
    print(json.dumps(check(p.parse_args().folder),indent=2))
