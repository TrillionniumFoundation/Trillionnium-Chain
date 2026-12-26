"""Verify and pack complete raw outcomes from the isolated ignored test. No Node execution."""
import argparse
import json
from pathlib import Path

import prepare
from prepare import HERE, SCALE, check, digest
from archive import encode, decode
from verify import (CALLER, OLD, FIELDS, counters, packed, pool_progress, populated, verified)

ORDER=(0,7,1,6,2,5,3,4)
CASES=(("smoke",64,16),("full-64",64,128),("full-256",256,128))
NAMES=("prepare.py","factor.rs.in")
COUNT_FIELDS=[name for name in FIELDS if not name.endswith("_wall_ns")]
CAP=4*1024*1024
HISTORY=SCALE/"observations"


def schedule(n):
    heights=(16,) if n==16 else (16,48,64,128)
    for rnd in range(1 if n==16 else 8):
        for j in range(len(heights)):
            h=heights[(rnd+j)%len(heights)]
            for slot,k in enumerate(ORDER):
                yield h,rnd,slot,(k+rnd)%8


def history(n,b):
    p=HISTORY if n==128 else OLD.REPLAY/"observations"
    return packed(p/f"history-{b}.json")


def expected(h,b):
    # Both the warm-up and the timed invocation traverse tip to genesis.
    # Each packet occurs once. The record for an interior parent occurs twice.
    # The genesis record is also checked after reconstruction.
    entries=charge=packet_bytes=delta=retained_delta=0
    overhead=json.loads((SCALE/"summary.json").read_bytes())["loads"][str(b)]["predictions"]["entry_overhead"]
    for j in range(h,0,-1):
        size=49508+201*b*populated(j)
        packet_bytes+=size
        if entries<64 and charge+size+overhead<=CAP:
            entries+=1
            charge+=size+overhead
        width=(6 if populated(j) else 2)+2*(j>20)
        delta+=width
        if h-j<64:
            retained_delta+=width
    n=min(64,h+1)
    return dict(pool=[n,entries,n],packet_charge=charge,packet_bytes=packet_bytes,
                delta_rows=delta,warm=[(2*h+2 if h<64 else 127),entries,retained_delta],
                cold=[(h+1 if h<64 else 63),0,0])


def reference(b):
    originals,_=verified(HISTORY)
    return next(r for batch,r in originals if batch==b)


def replay(data,n,b,baseline):
    check(data["history"]==history(n,b),"complete packet, state and response identity")
    s=data["sample"]
    check((s["arm"],s["producer"],s["workers"],s["batch"],s["confirmed"])==
          (1,"legacy",8,b,b*(n//16)*10),"original fixture")
    check(len(s["rows"])==len(s["probes"])==n,"complete replay")
    prev=None
    stamp=0
    for row,p,ref in zip(s["rows"],s["probes"],baseline[:n],strict=True):
        h=ref["h"]
        check(len(row)==13 and min(row[:8])>0 and p[0]==0 and p[1]>0 and
              sum(row[:-1])+p[1]<=row[-1]-stamp,"ordinary timer fields")
        stamp=row[-1]
        for pos,lag in ((8,5),(10,6)):
            check(all((x>0)==populated(h-lag) for x in row[pos:pos+2]),"confirmation windows")
        prev=pool_progress(prev,p[4])
        check(p[4]==ref["pools"],"same retained pools")
        for k,phase in enumerate(("admit","activate")):
            measured=counters(p[2+k],k,row[5+k])
            check(all(measured[key]==ref[phase][key] for key in COUNT_FIELDS),"same non-time fields")
    check(s["authenticated_bindings"]==[n,0,n,0,0],"parent bindings")


def outcome(data,n,b):
    check((data["blocks"],data["rounds"])==(n,1 if n==16 else 8),"dimensions")
    cases={}
    fixed={}
    models={}
    for row,point in zip(data["rows"],schedule(n),strict=True):
        h,rnd,slot,mask,wall,cpu,cuts,warm,start,end,v=row
        check((h,rnd,slot,mask)==point,"ordered treatment")
        check(len(v)==22 and all(type(t) is int and 0<=t<2**64-1 for t in [*row[:7],*warm,*start,*end,*v]),
              "unsigned measurements")
        check(len(warm)==len(start)==len(end)==6 and warm==end and
              max(warm[0::2])<=64 and max(warm[1::2])<=CAP,"original pool limits")
        check(all(start[i]==(0 if mask & (1<<(i//2)) else warm[i]) for i in range(6)),"only requested reset")
        check(0<v[11]<=wall and 0<v[12]<=cpu and cuts>0 and v[10::3]==[1,2*h+2,h+2,h+2],
              "one verified walk and stage calls")
        check(all(0<t<=wall for t in v[11::3]) and all(0<t<=cpu for t in v[12::3]),"timers")
        wid=(cuts,warm,v[0],v[3],v[6],v[7])
        check(wid==fixed.setdefault(h,wid),"unchanged progress, charged material and input volume")
        if h not in models:
            models[h]=expected(h,b)
        model=models[h]
        check(warm[::2]==model["pool"] and warm[3]==model["packet_charge"],"warm capacities")
        check(v[3]==model["packet_bytes"] and v[6]==model["delta_rows"],"all exact inputs")
        hits=[v[1],v[4],v[8]]
        fresh=[v[2],v[5],v[9]]
        check([a+c for a,c in zip(hits,fresh)]==[2*h+2,h,v[6]],"input count conservation")
        check(hits==[model["cold" if mask&bit else "warm"][j] for j,bit in enumerate((1,2,4))],
              "per-pool exact hit prediction")
        cases.setdefault(h,{}).setdefault(rnd,{})[mask]=row
    return cases


def parse(raw,b,n):
    x=json.loads(raw)
    check(CALLER.compact(x)==raw,"exact original JSON")
    replay(x["replay"],n,b,reference(b))
    outcome(x["factors"],n,b)
    return x


def pack(src,dst):
    check(not dst.exists(),"fresh output")
    pending={}
    sources={p:digest((HERE/p).read_bytes()) for p in NAMES}
    for label,b,n in CASES:
        raw=(src/f"{label}.json").read_bytes()
        result=parse(raw,b,n)
        pending[label]=(raw,result)
    dst.mkdir(parents=True)
    rows=[]
    for label,(raw,result) in pending.items():
        for key,obj in [("sample",result["replay"]["sample"]),("factors",result["factors"])]:
            piece=CALLER.compact(obj)
            record=encode(piece)
            check(decode(record)==piece,"lossless storage")
            (dst/f"{label}-{key}.z64").write_bytes(record)
        rows.append(dict(case=label,sha256=digest(raw),bytes=len(raw)))
    out=dict(sources=sources,revision=prepare.REV,previous_file=prepare.ORIGINAL,
             test_file=prepare.PATCHED,module=digest(prepare.module()),test=prepare.TEST,
             records=rows)
    (dst/"receipt.json").write_bytes(CALLER.compact(out))


def records(dst):
    receipt=packed(dst/"receipt.json")
    check(receipt["module"]==digest(prepare.module()) and receipt["revision"]==prepare.REV and
          receipt["test"]==prepare.TEST and receipt["previous_file"]==prepare.ORIGINAL and
          receipt["test_file"]==prepare.PATCHED and
          receipt["sources"]=={p:digest((HERE/p).read_bytes()) for p in NAMES},"exact caller and test")
    for info,(label,b,n) in zip(receipt["records"],CASES,strict=True):
        sample,factors=[json.loads(decode((dst/f"{label}-{k}.z64").read_bytes())) for k in ("sample","factors")]
        data={"factors":factors,"replay":{"history":history(n,b),"sample":sample}}
        raw=CALLER.compact(data)
        check(info==dict(case=label,sha256=digest(raw),bytes=len(raw)),"reconstructed raw output")
        parse(raw,b,n)
        yield b,n,outcome(factors,n,b)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--smoke",action="store_true")
    parser.add_argument("--pack",type=Path)
    a=parser.parse_args()
    if a.smoke:
        parse((a.folder/"smoke.json").read_bytes(),64,16)
        print("verified one 16-block fixture, all eight settings")
    elif a.pack:
        pack(a.folder,a.pack)
        print("verified and packed",len(list(records(a.pack))))
    else:
        print("verified",len(list(records(a.folder))))
