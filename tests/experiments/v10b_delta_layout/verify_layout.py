"""Read the exact native fixture outputs and check both layouts on the same histories."""
import argparse
import json
from pathlib import Path
import re

import layout_setup as setup
from layout_setup import HERE, FACTOR, check, digest
import verify_raw as prior

SOURCES=("layout_setup.py","layout.rs.in","selector.rs.in")
LAYOUTS=("rowid","keyed")


def cases(smoke=False):
    for layout in LAYOUTS:
        yield f"smoke-{layout}",64,16,0,layout
    if not smoke:
        for b in (64,256):
            for pair in range(2):
                for offset in range(2):
                    layout=LAYOUTS[offset^pair^(b==256)]
                    yield f"full-{b}-{pair}-{layout}",b,128,pair,layout


def schedule(n):
    heights=(16,) if n==16 else (48,128)
    for r in range(1 if n==16 else 8):
        for j in range(len(heights)):
            h=heights[(r+j)%len(heights)]
            for slot in range(2):
                yield h,r,slot,4*((r+slot)%2)


def row_count(height):
    return 2+4*prior.populated(height)+2*(height>20)


def raw_details(obj,n,layout):
    item=obj["layout"]
    meta=item["final"]
    sample=obj["replay"]["sample"]
    keyed=layout=="keyed"
    check(item["layout"]==layout and meta["wr"]==int(keyed),"table organization")
    check(meta["ddl"]==setup.DDL+(" WITHOUT ROWID" if keyed else ""),"exact delta table")
    check((meta["journal"],meta["sync"])==("wal",2),"same WAL and full synchronization")
    check(all(re.fullmatch("[a-f0-9]{64}",d) for d in (meta["schema"],item["logical"])),"digest encoding")
    check(len(meta["plan"])==1 and "SEARCH DELTAS" in meta["plan"][0].upper()
          and ("USING PRIMARY KEY" if keyed else "USING INDEX SQLITE_AUTOINDEX_DELTAS_1")
          in meta["plan"][0].upper(),"indexed lookup")
    check(0<item["receiver_close"]<=sample["closed"] and
          0<item["receiver_reopen"]<=sample["reopened"],"nested recovery clocks")
    check(len(item["inserts"])==len(sample["rows"])==n,"entire write trace")
    for h,((width,ns),row) in enumerate(zip(item["inserts"],sample["rows"],strict=True),1):
        check(width==row_count(h) and 0<ns<=row[5],"insertion loop within admission")
    check(item["rows"]==sum(row_count(h) for h in range(1,n+1)),"logical rows")
    page_size,total,free=meta["sizes"]
    p0,t0,f0=item["initial"]
    check(p0==page_size and 512<=p0<=65536 and p0&(p0-1)==0 and 0<=f0<t0 and
          0<=free<total and total-free>=t0-f0,"fresh and reopened page use")
    pages=meta["pages"]
    check(type(meta["dbstat"]) is bool and type(pages) is list and meta["dbstat"]==bool(pages),"dbstat evidence")
    if pages:
        expected={"deltas"} if keyed else {"deltas","sqlite_autoindex_deltas_1"}
        check({p[0] for p in pages}==expected and sum(p[2] for p in pages)<=total-free,"table pages")
        for _,kind,count,allocated,payload,unused in pages:
            check(kind in ("leaf","internal","overflow") and count>0 and allocated==count*page_size
                  and payload>=0 and unused>=0 and payload+unused<=allocated,"page accounting")
    return item


def walks(obj,n,reference):
    x=obj["factors"]
    check(x["blocks"]==n and x["rounds"]==(1 if n==16 else 8),"walk shape")
    trials={}
    for row,slot in zip(x["rows"],schedule(n),strict=True):
        h,r,i,mask,wall,cpu,cuts,warm,start,end,obs=row
        check((h,r,i,mask)==slot,"walk order")
        check(all(type(t) is int and 0<=t<2**64-1 for t in row[:7]+warm+start+end+obs),"unsigned data")
        baseline=reference[h][r][mask]
        old=baseline[10]
        check(row[6:10]==baseline[6:10] and len(obs)==22 and obs[:10]==old[:10]
              and obs[10::3]==old[10::3],"progress, pool charges, operations and calls")
        check(all(0<t<=wall for t in obs[11::3]) and all(0<t<=cpu for t in obs[12::3]),
              "native thread CPU and wall clocks")
        trials[h,r,mask]=row
    return trials


def references():
    return {(b,n):data for b,n,data in prior.records(FACTOR/"observations")}


def read_case(raw,spec,refs):
    name,b,n,pair,layout=spec
    obj=json.loads(raw)
    check(prior.CALLER.compact(obj)==raw,"byte-exact source")
    prior.replay(obj["replay"],n,b,prior.reference(b))
    detail=raw_details(obj,n,layout)
    trace=walks(obj,n,refs[b,n])
    return obj,(detail,obj["replay"]["sample"],trace)


def compare(trials):
    logical={}
    schemas={}
    builds=set()
    for (_,b,n,_,layout),(info,_,_) in trials.items():
        meta=info["final"]
        check(logical.setdefault((b,n),info["logical"])==info["logical"],"same complete logical rows")
        check(schemas.setdefault(layout,meta["schema"])==meta["schema"],"stable per-layout schema")
        builds.add((meta["sqlite"],meta["sizes"][0],meta["dbstat"]))
    check(len(builds)==1,"same SQLite, page size and dbstat availability")
    check(set(schemas)==set(LAYOUTS) and len(set(schemas.values()))==2,"distinct native schema IDs")
    return trials


def fixed():
    return {"revision":setup.prepare.REV,"original_owner":setup.ORIGINAL,"owner":setup.OWNER,
            "original_tests":setup.prepare.ORIGINAL,"tests":setup.PATCHED,
            "module":setup.MODULE,"fixture":setup.FIXTURE,"test":setup.TEST,
            "sources":{key:digest((HERE/key).read_bytes()) for key in SOURCES}}


def unpacked(folder,smoke=False):
    refs=references()
    observed={}
    raw_items={}
    for spec in cases(smoke):
        name=spec[0]
        raw=(folder/f"{name}.json").read_bytes()
        obj,observed[spec]=read_case(raw,spec,refs)
        raw_items[name]=(raw,obj)
    return compare(observed),raw_items


def pack(folder,dst):
    _,raw_items=unpacked(folder)
    dst.mkdir(parents=True,exist_ok=False)
    outputs=[]
    for name,(raw,obj) in raw_items.items():
        parts={"sample":obj["replay"]["sample"],"table":{"layout":obj["layout"],"factors":obj["factors"]}}
        for label,data in parts.items():
            payload=prior.CALLER.compact(data)
            record=prior.encode(payload)
            check(prior.decode(record)==payload and len(record)<50_000,"bounded lossless record")
            (dst/f"{name}-{label}.z64").write_bytes(record)
        outputs.append([name,len(raw),digest(raw)])
    (dst/"receipt.json").write_bytes(prior.CALLER.compact(dict(**fixed(),outputs=outputs)))


def read(folder):
    meta=prior.packed(folder/"receipt.json")
    outputs=meta.pop("outputs")
    check(meta==fixed() and digest(setup.module())==setup.MODULE,"caller identity")
    refs=references()
    trials={}
    for spec,entry in zip(cases(),outputs,strict=True):
        name,b,n,pair,layout=spec
        sample,table=[json.loads(prior.decode((folder/f"{name}-{label}.z64").read_bytes()))
                      for label in ("sample","table")]
        check(set(table)=={"factors","layout"},"archive fields")
        obj={"factors":table["factors"],"layout":table["layout"],
             "replay":{"history":prior.history(n,b),"sample":sample}}
        raw=prior.CALLER.compact(obj)
        check(entry==[name,len(raw),digest(raw)],"complete native output bytes")
        _,trials[spec]=read_case(raw,spec,refs)
    return compare(trials)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--smoke",action="store_true")
    parser.add_argument("--pack",type=Path)
    args=parser.parse_args()
    if args.smoke:
        trials=unpacked(args.folder,True)[0]
    else:
        if args.pack:
            pack(args.folder,args.pack)
        trials=read(args.pack or args.folder)
    print("verified",len(trials),"owner pairs and",sum(len(x[2]) for x in trials.values()),"walks")
