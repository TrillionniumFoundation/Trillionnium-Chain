"""Preprice synchronized checkpoints, with an unconditional local label cap."""
from fractions import Fraction as F
from functools import lru_cache
from math import isqrt
import json
from pilot import (GRID,BLOCK,N,M,ETA,PILOT,H,RISK,UNIT,Session,checkpoint,valid,
                   rejection,DIRECT,PEERS,VERSIONS,exponential,logs,ceil,settings,need)
from randomized_audit import A,CUT,SCALE,factors

PRICE=F(1,100)
FEES=(0,25,100,250,500,1000,5000,10000)
RES=10**18


def upper(x,k):
    # Upward rounding on the power grid k/16.
    need(type(k) is int and 1<=k<=32 and x>0)
    a,b=x.denominator**k*RES**16,x.numerator**k
    n=a//b
    for _ in range(4):
        n=isqrt(n)
    need(n**16*b<=a<(n+1)**16*b)
    return F(n+1,RES)


def rate(k,close):
    bet=F(1,2*M) if close else F(settings()[0]["bet"])
    l,u,v,r=(upper(x,k) for x in factors(M,bet,close))
    prob=1-A if close else A
    need((u<=v) if close else (u>=v))
    moment=(1-prob)*u+prob*v+ETA*max(0,((M-1)*v+l)/M-u,((M-1)*u+r)/M-v)
    rho=F(k,16)
    return rho*CUT/SCALE,1-moment-2*rho/SCALE


@lru_cache(maxsize=1)
def profile():
    cap=F(N,M)-(H-PILOT)*logs(F(2))[0]
    need(PEERS*exponential(cap)<=RISK)
    # Optimize the analytically certified inequality, not a sampled loss.
    options=[[(*rate(k,c),k) for k in range(1,33)] for c in [False,True]]
    steps=[]
    for n in GRID:
        best=[min((x-(PEERS-1)*n*y,k) for x,y,k in rows if y>0) for rows in options]
        reach=min(F(1),VERSIONS*sum(exponential(x) for x,k in best))
        steps.append((n,reach,best[0][1],best[1][1]))
    need(all(v[1]<=u[1] for u,v in zip(steps,steps[1:])))
    return tuple(steps)


def validate(path):
    need(type(path) is tuple and path and path[0]==BLOCK and path[-1]==N)
    need(all(type(n) is int and n in GRID for n in path))
    need(all(a<b for a,b in zip(path,path[1:])))


def estimate(path,c,d):
    validate(path)
    need(type(c) is F and type(d) is int and min(c,d)>=0)
    reach={n:v for n,v,*_ in profile()}
    reach[0]=F(1)
    edges=list(zip((0,*path[:-1]),path,strict=True))
    proxies=sum(PEERS*(j-i)*reach[i] for i,j in edges)
    fallback=reach[N]+2*RISK
    paid=PEERS*PILOT+proxies/M+fallback*PEERS*H
    rounds=1+sum(reach[i] for i,j in edges)+fallback*(len(DIRECT)-1)
    return paid,proxies,rounds,paid+c*proxies+d*rounds


@lru_cache(maxsize=64)
def schedule(c,d):
    need(type(c) is F and type(d) is int and min(c,d)>=0)
    reach={n:v for n,v,*_ in profile()}
    best={BLOCK:(F(),(BLOCK,))}
    for n in GRID[1:]:
        best[n]=min((s+reach[t]*(PEERS*(n-t)*(c+F(1,M))+d),(*path,n))
                    for t,(s,path) in best.items())
    return best[N][1]


class Capped(Session):
    """An unaudited tail is not bought once the local label limit is reached."""
    def __init__(self,path):
        validate(path)
        super().__init__()
        self.path=path

    def advance(self,inputs):
        need(self.order is not None and len(inputs)==PEERS)
        kind,counts=self.order
        rows=[]
        for prior,row,n in zip(self.rows,inputs,counts,strict=True):
            actual=sum(row[0]) if kind=="proxy" else n
            valid(row,kind,actual)
            total=sum(prior[4:])+sum(row[1])
            need(total<=H and (actual==n or (0<actual<n and total==H)))
            rows.append([x+y for x,y in zip(prior,(*row[0],*row[1]),strict=True)])
        self.status=checkpoint(self.status,rows)
        self.rows=rows
        self.rounds+=1
        self.order=None
        paid=[sum(r[4:]) for r in rows]
        if all(x*y for x,y in self.status) or min(paid)==H:
            return
        if self.mode in ("pilot","proxy"):
            if max(paid)==H:
                self.mode="capacity"
            else:
                n=sum(rows[0][:4])
                need(all(sum(v[:4])==n for v in rows))
                if n and any(v[0]+v[3]>=rejection(n) for v in rows):
                    self.mode="disagreement"
                elif n==N:
                    self.mode="exhausted"
                else:
                    stop=next(s for s in self.path if s>n)
                    self.mode="proxy"
                    self.order=("proxy",[stop-n]*PEERS)
                    return
        target=next(s for s in DIRECT if s>min(paid))
        self.order=("direct",[max(0,target-n) for n in paid])


def rounded(path,d):
    a,b,r,c=estimate(path,PRICE,d)
    return dict(grid=path,labels=ceil(a),proxies=ceil(b),rounds_milli=ceil(1000*r),bill=ceil(c))


def run():
    return dict(proxy_price=str(PRICE),reach_unit=UNIT,
                reach=[(n,ceil(v*UNIT),x,y) for n,v,x,y in profile()],
                choices=[dict(sync=d,uniform=rounded(GRID,d),selected=rounded(schedule(PRICE,d),d))
                         for d in FEES],production=False,payment=False)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
