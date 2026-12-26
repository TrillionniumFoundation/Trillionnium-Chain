"""Price a direct pilot, incremental proxy checks and fallback to clean trials."""
from fractions import Fraction as F
import json
from functools import lru_cache
from randomized_audit import PEERS,VERSIONS,CUT,SCALE,RHO,plan,update,factors,logs,ceil,need

PILOT=128
BLOCK=8192
M=64
ETA=F(1,250)
H=26668
N=199249
UNIT=10**15
GRID=(*range(BLOCK,N,BLOCK),N)
DIRECT=(PILOT,1024,4096,8192,16384,H)
RISK=F(1,10**6)


def exponential(y):
    # The positive terms in the series for exp(-y) give an upper bound on the reciprocal.
    if y>=0:
        return F(1)
    x=-y
    if x>=40:
        return F(1,UNIT)
    term=s=F(1)
    for j in range(1,65):
        term=term*x/j
        s+=term
    return F(ceil(UNIT/s),UNIT)


@lru_cache(maxsize=1)
def settings():
    p=plan(M,ETA)
    clean=plan(1,F())
    need(p["per_peer"]==N and clean["per_peer"]==H)
    need(logs(F(UNIT))[1]<=40)
    return p,clean


def tail(moment,n):
    y=RHO*CUT/SCALE-(PEERS-1)*n*(1-F(moment)-2*RHO/SCALE)
    return exponential(y)


@lru_cache(maxsize=64)
def rejection(n):
    need(n in GRID)
    # Before each draw, the disagreement-audit probability is at most ETA/M.
    failure=RISK/(PEERS*len(GRID))
    return ceil((n*ETA/M-logs(failure)[0])/logs(F(2))[0])


def certify():
    p,clean=settings()
    excess=F(N,M)-(H-PILOT-BLOCK)*logs(F(2))[0]
    need(PEERS*exponential(excess)<=RISK)
    steps=[]
    prev=0
    carry=F(1)
    expected=F()
    for n in GRID:
        expected+=PEERS*(n-prev)*carry
        prev=n
        enable=tail(p["miss_moment"],n)
        close=tail(p["close_moment"],n)
        carry=min(carry,VERSIONS*(enable+close))
        steps.append(dict(stamp=n,needed=rejection(n),still_needed=ceil(UNIT*carry)))
    # Fair case uses the direct pilot only, unless a closing test remains open.
    prices=factors(1,F(1,2),True)
    from paired_control import root
    fair=(root(prices[1])+root(prices[2]))/2
    late=min(F(1),2*VERSIONS*tail(fair,PILOT))
    fallback=carry+2*RISK
    return dict(pilot=PILOT,stages=steps,unit=UNIT,paid_cap=PEERS*H,
                strong_proxies=ceil(expected),
                strong_audits=ceil(PEERS*PILOT+expected/M+fallback*PEERS*H),
                fallback_risk=ceil(UNIT*fallback),fair_late=ceil(UNIT*late),
                fair_audits=ceil(PEERS*(PILOT+late*H)),fair_proxies=ceil(PEERS*late*N),
                production=False,payment=False)


def valid(row,price,n):
    p,a=row
    need(len(p)==4 and len(a)==2 and all(type(x) is int and x>=0 for x in (*p,*a)))
    if price=="proxy":
        need(sum(p)==n and 0<=a[0]-p[0]<=p[1] and 0<=a[1]-p[3]<=p[2])
    else:
        need(price=="direct" and sum(p)==0 and sum(a)==n)


def checkpoint(status,rows):
    p,c=settings()
    result=[]
    for k,prev in enumerate(status):
        sums=[sum(v for i,v in enumerate(col) if i!=k) for col in zip(*rows,strict=True)]
        result.append(update(prev,sums[:4],sums[4:],p,c))
    return result


class Session:
    def __init__(self,direct=False):
        self.rows=[[0]*6 for _ in range(PEERS)]
        self.status=[(0,0)]*VERSIONS
        self.order=("direct",[PILOT]*PEERS)
        self.mode="baseline" if direct else "pilot"
        self.rounds=0

    def advance(self,inputs):
        need(self.order is not None and len(inputs)==PEERS)
        price,counts=self.order
        new=[]
        for prior,row,n in zip(self.rows,inputs,counts,strict=True):
            valid(row,price,n)
            values=(*row[0],*row[1])
            new.append([a+b for a,b in zip(prior,values,strict=True)])
        self.status=checkpoint(self.status,new)
        self.rows=new
        self.rounds+=1
        self.order=None
        paid=[sum(row[4:]) for row in new]
        need(max(paid)<=H)
        if all(x*y for x,y in self.status) or min(paid)==H:
            return
        n=sum(new[0][:4])
        need(all(sum(row[:4])==n for row in new))
        if self.mode in ("pilot","proxy"):
            if n and any(row[0]+row[3]>=rejection(n) for row in new):
                self.mode="disagreement"
            elif n==N:
                self.mode="exhausted"
            elif max(paid)+min(BLOCK,N-n)>H:
                self.mode="capacity"
            else:
                self.mode="proxy"
                self.order=("proxy",[min(BLOCK,N-n)]*PEERS)
                return
        target=next(s for s in DIRECT if s>min(paid))
        self.order=("direct",[max(0,target-count) for count in paid])

    def result(self):
        need(self.order is None)
        return dict(mode=self.mode,rounds=self.rounds,
                    choices=[int(a==1)-int(b==1) for a,b in self.status],
                    proxy=sum(sum(row[:4]) for row in self.rows),
                    audits=sum(sum(row[4:]) for row in self.rows))


if __name__=="__main__":
    print(json.dumps(certify(),sort_keys=True,indent=2))
