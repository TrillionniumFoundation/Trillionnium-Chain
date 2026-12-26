"""Finite certification with a possibly miscalibrated binary proxy and randomized outcome audits."""
from fractions import Fraction as F
from functools import lru_cache
import json
from paired_control import Q,A,SCALE,RHO,ceil,logs,root,ticks,need

PEERS=5
VERSIONS=PEERS+1
T=4000*VERSIONS
CUT=ceil(logs(F(T))[1]*SCALE)
FALSE=F(4*VERSIONS,T)
EARLY=F(2*VERSIONS,T)
MISS=(F(1,20)-FALSE-EARLY)/VERSIONS
LATE=F(1,2000)
OVER=F(1,10**6)


def support(m):
    need(type(m) is int and 1<=m<=128)
    return (1-m,0,1,m)


def factors(m,bet,stop=False):
    vals=support(m)
    result=[1+bet*(A-y if stop else y-Q) for y in vals]
    need(min(result)>0)
    return result


def bound(m,error,fs,stop=False):
    # Each direction's conditional audit score has four possible values.
    left,zero,one,right=map(root,fs)
    # W=1 while X=0, or W=0 while X=1.
    bad0=((m-1)*one+left)/m-zero
    bad1=((m-1)*zero+right)/m-one
    p=1-A if stop else A
    need((zero<=one) if stop else (zero>=one))
    return (1-p)*zero+p*one+error*max(0,bad0,bad1)


def required(moment,tail):
    decay=1-moment-2*RHO/SCALE
    need(decay>0)
    target=logs(tail)[0]
    needed=ceil((RHO*CUT/SCALE-target)/decay)
    need(RHO*CUT/SCALE-needed*decay<=target)
    return needed


@lru_cache(maxsize=8)
def grid(m):
    rows=[]
    for j in range(1,501):
        bet=F(j,10000)
        if bet*(Q+m-1)>=1:
            break
        fs=factors(m,bet)
        base=bound(m,F(),fs)
        slope=bound(m,F(1),fs)-base
        rows.append((base,slope,bet))
    return rows


@lru_cache(maxsize=64)
def plan(m,error):
    need(type(error) is F and 0<=error<=1)
    moment,bet=min((x+error*y,b) for x,y,b in grid(m))
    enable=factors(m,bet)
    stop=factors(m,F(1,2*m),True)
    close=bound(m,error,stop,True)
    need(moment==bound(m,error,enable))
    n=required(moment,MISS if m==1 else LATE/(2*VERSIONS))
    k=required(close,LATE/(2*VERSIONS))
    stamp=ceil(F(max(n,k),PEERS-1))
    return dict(m=m,error=str(error),bet=str(bet),enable=list(map(ticks,enable)),
                stop=list(map(ticks,stop)),miss_moment=str(moment),close_moment=str(close),
                required=n,other_close=k,per_peer=stamp)


def study(m,error):
    fast=plan(m,error)
    clean=plan(1,F())
    h=clean["per_peer"]
    n=fast["per_peer"]
    # P(a member reaches h audits by n) <= (1+1/m)^n * 2^-h.
    ceiling=n*logs(1+F(1,m))[1]-h*logs(F(2))[0]
    budget=PEERS*h
    enough=ceiling<=logs(OVER/PEERS)[0]
    price=ceil(F(PEERS*n,m)+(OVER+LATE)*budget) if enough else budget
    return dict(index=m,allowed_error=str(error),per_peer=n,proxy_limit=PEERS*n,
                overflow_certified=enough,expected_audits=min(price,budget),cap=budget,
                factor=fast)


def run():
    clean=plan(1,F())
    rows=[study(m,F(eta,1000)) for eta in (0,1,4,10,20,50) for m in (4,8,16,32,64)]
    return dict(q=str(Q),a=str(A),scale=SCALE,threshold=T,cut=CUT,peers=PEERS,
                false=str(FALSE),early=str(EARLY),miss=str(MISS),
                min_power=str(1-FALSE-EARLY-VERSIONS*MISS),proxy_tail=str(LATE),
                clean=clean,rows=rows,production=False,payment=False)


def update(prior,proxy,audit,config,cert):
    """An aggregate for one fixed roster. Four proxy bins, then two clean bins."""
    need(len(prior)==2 and all(type(x) is int and x in (-1,0,1) for x in prior))
    need(len(proxy)==4 and len(audit)==2 and all(type(x) is int and x>=0 for x in (*proxy,*audit)))
    out=[]
    for old,w,u in ((prior[0],proxy,audit),(prior[1],proxy[::-1],audit[::-1])):
        def crossed(key):
            return (sum(x*y for x,y in zip(w,config[key],strict=True))>=CUT or
                    sum(x*y for x,y in zip(u,cert[key][1:3],strict=True))>=CUT)
        out.append(old or (1 if crossed("enable") else -1 if crossed("stop") else 0))
    return tuple(out)


def fast_row(proxy,audit,n,h):
    # Audited disagreements occupy the two outside bins.
    need(len(proxy)==4 and len(audit)==2 and all(type(x) is int and x>=0 for x in (*proxy,*audit)))
    need(sum(proxy)<=n and sum(audit)<=h and (sum(proxy)==n or sum(audit)==h))
    x,y,z,w=proxy
    need(0<=audit[0]-x<=y and 0<=audit[1]-w<=z)


def panel(rows,m=64,error=F(1,250),extra=None):
    """Rows at the first checkpoint, optional fresh blind direct labels for the second."""
    config=plan(m,error)
    cert=plan(1,F())
    n,h=config["per_peer"],cert["per_peer"]
    need(m>1 and len(rows)==PEERS)
    for p,a in rows:
        fast_row(p,a,n,h)
    def scan(status,fill):
        result=[]
        for k,prior in enumerate(status):
            members=[i for i in range(PEERS) if k!=i]
            u=[sum(rows[i][0][j] for i in members) for j in range(4)]
            v=[sum(rows[i][1][j]+fill[i][j] for i in members) for j in range(2)]
            result.append(update(prior,u,v,config,cert))
        return result
    first=scan([(0,0)]*VERSIONS,[(0,0)]*PEERS)
    pending=any(0 in pair for pair in first)
    topup=[h-sum(a) for p,a in rows] if pending else [0]*PEERS
    need(extra is None or pending)
    if extra is not None:
        need(len(extra)==PEERS)
        for goal,added in zip(topup,extra,strict=True):
            need(len(added)==2 and all(type(x) is int and x>=0 for x in added) and sum(added)==goal)
    final=(scan(first,extra) if extra is not None else first)
    ready=not pending or extra is not None or not any(topup)
    return dict(first=first,topup=topup,final=final,
                choices=[int(x==1)-int(y==1) for x,y in final] if ready else None)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
