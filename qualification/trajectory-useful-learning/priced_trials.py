"""One common potential stream per panel. No external service or rewards."""
from collections import Counter
from random import Random
import sys
import json

from pilot_trials import CASES,block
from priced_checks import Capped,schedule,PRICE,BLOCK,PILOT,H,N,GRID,PEERS,need

SHARDS=5
COUNT=128
FEE=250


def arms():
    coarse=schedule(PRICE,FEE)
    extra=9*BLOCK
    need(extra not in coarse)
    return {"dense":GRID,"bound":coarse,"middle":tuple(sorted((*coarse,extra)))}


def add(row):
    a=[sum(y) for y in zip(*(v[0] for v in row),strict=True)]
    b=[sum(y) for y in zip(*(v[1] for v in row),strict=True)]
    return a,b


def stream(seed,name):
    p,w,target=CASES[name]
    r=Random(seed+b"/proxy")
    out=[]
    previous=0
    for n in GRID:
        q=1-p if name=="shift" and previous>=4*BLOCK else w
        out.append([block(r,n-previous,p,q,"proxy",name=="untrusted") for _ in range(PEERS)])
        previous=n
    # Never process a stream for which aggregation would hide a within-block local cap.
    # A failure invalidates the complete experiment. No replacement seed.
    for col in zip(*out,strict=True):
        need(sum(add(col)[1])+PILOT<H)
    return out


def follow(initial,blocks,rate,seed,path):
    s=Capped(path)
    s.advance(initial)
    rng=Random(seed+b"/completion")
    reach=0
    while s.order:
        mode,c=s.order
        if mode=="proxy":
            end=GRID.index(sum(s.rows[0][:4])+c[0])+1
            inputs=[add(r) for r in zip(*blocks[reach:end],strict=True)]
            reach=end
        else:
            inputs=[block(rng,n,rate,rate,"direct") for n in c]
        s.advance(inputs)
    result=s.result()
    need(result["audits"]<=PEERS*H and result["proxy"]<=PEERS*N)
    result["price"]=100*(result["audits"]+FEE*result["rounds"])+result["proxy"]
    return result


def panel(salt,name):
    p,w,_=CASES[name]
    initial_rng=Random(salt+b"/pilot")
    initial=[block(initial_rng,PILOT,p,w,"direct") for _ in range(PEERS)]
    seq=stream(salt,name)
    return {kind:follow(initial,seq,p,salt,path) for kind,path in arms().items()}


def run(seed,shard,count=COUNT):
    need(type(seed) is str and len(seed)==64 and len(bytes.fromhex(seed))==32)
    need(type(shard) is int and 0<=shard<SHARDS and type(count) is int and 1<=count<=COUNT)
    data={}
    for name,(_,_,target) in CASES.items():
        totals={k:Counter() for k in arms()}
        for i in range(count):
            salt=bytes.fromhex(seed)+bytes([shard,i])+name.encode()
            sample=panel(salt,name)
            base=sample["dense"]
            for k,s in sample.items():
                totals[k].update({x:s[x] for x in ("price","rounds","audits","proxy")})
                totals[k].update(dict(bad=int(any(x!=target for x in s["choices"])),
                                      change=int(s["choices"]!=base["choices"]),
                                      less=int(s["price"]<base["price"]),
                                      more=int(s["price"]>base["price"]),
                                      disagreement=int(s["mode"]=="disagreement")))
        data[name]=totals
    return dict(version=list(sys.version_info[:3]),shard=shard,count=count,data=data)


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1],int(sys.argv[2])),sort_keys=True,separators=(",",":")))
