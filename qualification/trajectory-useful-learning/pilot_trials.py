"""Paired clean pilot, separate continuations. Synthetic, no service or payment."""
from fractions import Fraction as F
from collections import Counter
from random import Random
import json
import sys
from pilot import Session,PEERS,M,BLOCK,ETA,H,N,PILOT,need
from randomized_audit import A,Q

CASES={"positive":(A,A+ETA,1),"reversed":(1-A,1-A-ETA,-1),
       "inflated":(Q,Q+2*ETA,0),"fair":(F(1,2),F(1,2)+ETA,0),
       "opposite":(A,1-A,1),"constant":(A,F(1),1),
       "shift":(A,A+ETA,1),"untrusted":(Q,A+ETA,0)}
COUNT=256
SHARDS=5


def draw(rng,n,p):
    return rng.binomialvariate(n,float(p)) if n else 0


def block(rng,n,p,w,kind,invalid=False):
    if kind=="direct":
        hits=draw(rng,n,p)
        return ([0]*4,[n-hits,hits])
    need(kind=="proxy")
    sampled=draw(rng,n,1/M)
    ones=draw(rng,n-sampled,w)
    # Nested uniforms. Audit status is independent of both potential outcomes.
    # Generating disjoint groups conditional on the count gives the same law.
    u=w if invalid else p
    truth=draw(rng,sampled,u)
    high=draw(rng,truth,1-w/u) if u>w else 0
    low=draw(rng,sampled-truth,(w-u)/(1-u)) if w>u else 0
    return ([low,n-ones-truth-low,ones+truth-high,high],[sampled-truth,truth])


def follow(initial,p,w,name,rng,direct):
    x=Session(direct)
    x.advance(initial)
    while x.order:
        mode,counts=x.order
        shifted=name=="shift" and sum(x.rows[0][:4])>=4*BLOCK
        rate=1-p if shifted else w
        rows=[block(rng,n,p,rate,mode,name=="untrusted") for n in counts]
        x.advance(rows)
    return x.result()


def trial(seed,shard,name,j):
    p,w,target=CASES[name]
    salt=bytes.fromhex(seed)+bytes([shard,j])+name.encode()
    before=Random(salt+b"/pilot")
    initial=[block(before,PILOT,p,w,"direct") for _ in range(PEERS)]
    return (follow(initial,p,w,name,Random(salt+b"/proxy"),False),
            follow(initial,p,w,name,Random(salt+b"/direct"),True))


def run(seed,shard,count=COUNT):
    need(len(bytes.fromhex(seed))==32 and 0<=shard<SHARDS and 1<=count<=COUNT)
    out={}
    for name,(_,_,target) in CASES.items():
        totals=Counter()
        for j in range(count):
            x,y=trial(seed,shard,name,j)
            need(x["audits"]<=PEERS*H and y["audits"]<=PEERS*H and
                 x["proxy"]<=PEERS*N and y["proxy"]==0)
            totals.update({"n":1,"proxy":x["proxy"],"paid":x["audits"],"baseline":y["audits"],
                           "rounds":x["rounds"],"direct_rounds":y["rounds"],
                           "bad":int(any(a!=target for a in x["choices"])),
                           "bad_direct":int(any(a!=target for a in y["choices"])),
                           "discordant":int(len(set(x["choices"]))>1),
                           "less":int(x["audits"]<y["audits"]),
                           "more":int(x["audits"]>y["audits"]),
                           "mode_"+x["mode"]:1})
        out[name]=dict(totals)
    return dict(shard=shard,version=list(sys.version_info[:3]),data=out)


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1],int(sys.argv[2])),sort_keys=True,separators=(",",":")))
