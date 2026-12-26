"""Check full replays, phase counts, stage meters and exact reconstruction of the three outputs."""
import argparse
import json
from pathlib import Path

import delta_setup as setup
from delta_setup import HERE, FACTOR, check, digest
import verify_raw as prior

FIELDS=("prepare_bind","step","typed","parse","canonical","lookup","leaf","combine",
        "capture","root_finish","pass_begin","pass_end")
SCRIPTS=("delta_setup.py","meter.rs.in")


def schedule(n):
    heights=(16,) if n==16 else (48,128)
    for r in range(1 if n==16 else 8):
        for j in range(len(heights)):
            h=heights[(j+r)%len(heights)]
            for i,code in enumerate(prior.ORDER):
                yield h,r,i,(r+code)%8


def calls(h,rows,leaf_misses):
    # Two values on each changed account and issuance. One on the new pending
    # reward. From height 21 one released reward disappears and its owner is
    # created with a single credit, then updated with both values present.
    values=sum(3+8*prior.populated(i)+3*(i>20)-(i==21) for i in range(1,h+1))
    blocks=h+1
    return [blocks,blocks+rows,rows,values,values,rows,leaf_misses,rows,rows,blocks,blocks,blocks]


def parse_run(data,baseline,n):
    check((data["blocks"],data["rounds"])==(n,1 if n==16 else 8),"fixture shape")
    out={}
    for x,position in zip(data["rows"],schedule(n),strict=True):
        h,r,i,mask,wall,cpu,cuts,warm,start,end,v,stages=x
        check((h,r,i,mask)==position,"balanced schedule")
        control=baseline[h][r][mask&4]
        check([cuts,warm,start,end]==control[6:10],"same original callbacks and charges")
        counts,ns=stages
        check(len(counts)==len(ns)==len(FIELDS) and len(v)==22,"measurements")
        check(all(type(z) is int and 0<=z<2**64-1 for z in x[:7]+v+counts+ns),"integer range")
        check(v[:10]==control[10][:10] and v[10::3]==control[10][10::3],
              "same admission-independent source inputs, hits and calls")
        check(0<v[11]<=wall and 0<v[12]<=cpu and all(0<d<=wall for d in v[11::3])
              and all(0<d<=cpu for d in v[12::3]),"outer and nested clocks")
        mode=mask&3
        expected=calls(h,v[6],v[9]) if mode>=2 else [0]*len(FIELDS)
        check(counts==expected,"all expected operations")
        check(all(c or t==0 for c,t in zip(counts,ns,strict=True)) and sum(ns)<=v[20],
              "disjoint timers within delta")
        out.setdefault(h,{}).setdefault(r,{})[mask]=x
    return out


def references():
    return {(batch,n):groups for batch,n,groups in prior.records(FACTOR/"observations")}


def parse(raw,b,n,baseline):
    obj=json.loads(raw)
    check(prior.CALLER.compact(obj)==raw,"exact JSON")
    prior.replay(obj["replay"],n,b,prior.reference(b))
    return obj,parse_run(obj["factors"],baseline,n)


def fixed():
    return dict(sources={n:digest((HERE/n).read_bytes()) for n in SCRIPTS},
                base_module=setup.FIXTURE,revision=setup.prepare.REV,
                original_reader=setup.INPUT,original_test=setup.prepare.ORIGINAL,
                candidate_test=setup.PATCHED,module=setup.ADDED,test=setup.TEST)


def pack(src,dst):
    refs=references()
    pending={}
    for name,b,n in prior.CASES:
        raw=(src/f"{name}.json").read_bytes()
        obj,_=parse(raw,b,n,refs[b,n])
        pending[name]=(raw,obj)
    dst.mkdir(parents=True,exist_ok=False)
    results=[]
    for name,(raw,obj) in pending.items():
        for suffix,value in (("sample",obj["replay"]["sample"]),("stages",obj["factors"])):
            original=prior.CALLER.compact(value)
            record=prior.encode(original)
            check(prior.decode(record)==original,"lossless output")
            (dst/f"{name}-{suffix}.z64").write_bytes(record)
        results.append([name,len(raw),digest(raw)])
    (dst/"receipt.json").write_bytes(prior.CALLER.compact(dict(**fixed(),outputs=results)))


def read(folder):
    refs=references()
    meta=prior.packed(folder/"receipt.json")
    outputs=meta.pop("outputs")
    check(meta==fixed(),"source identity")
    for (name,b,n),entry in zip(prior.CASES,outputs,strict=True):
        sample,factors=[json.loads(prior.decode((folder/f"{name}-{k}.z64").read_bytes()))
                        for k in ("sample","stages")]
        raw=prior.CALLER.compact({"factors":factors,"replay":{"history":prior.history(n,b),"sample":sample}})
        check(entry==[name,len(raw),digest(raw)],"byte-exact native output")
        yield b,n,parse(raw,b,n,refs[b,n])[1]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--smoke",action="store_true")
    parser.add_argument("--pack",type=Path)
    a=parser.parse_args()
    if a.smoke:
        parse((a.folder/"smoke.json").read_bytes(),64,16,references()[64,16])
        print("smoke verified")
    elif a.pack:
        pack(a.folder,a.pack)
        print("packed",len(list(read(a.pack))))
    else:
        print("verified",len(list(read(a.folder))))
