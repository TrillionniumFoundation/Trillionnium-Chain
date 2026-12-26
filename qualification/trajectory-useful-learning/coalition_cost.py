"""Exact accounting on small, fully observed count tables. Never authorize payment."""
from fractions import Fraction
from math import factorial


def check(vals):
    n=len(vals).bit_length()-1
    if not (1<=n<=12 and len(vals)==1<<n and all(type(v) is int for v in vals)):
        raise ValueError("incomplete, nonintegral or unsupported count table")
    return n


def transform(vals,sign=-1):
    n=check(vals)
    out=list(vals)
    if sign not in (-1,1):
        raise ValueError("sign")
    for k in range(n):
        bit=1<<k
        for s in range(1<<n):
            if s&bit:
                out[s]+=sign*out[s^bit]
    return out


def account(vals):
    n=check(vals)
    all_mask=(1<<n)-1
    h=transform(vals)
    u=vals[-1]-vals[0]
    leave=[vals[-1]-vals[all_mask^(1<<i)] for i in range(n)]
    orders=[sum(h[s] for s in range(1,len(vals)) if s.bit_count()==k) for k in range(1,n+1)]
    shares=[]
    for k in range(n):
        bit=1<<k
        fair=sum(Fraction(h[s],s.bit_count()) for s in range(len(h)) if s&bit)
        total=sum((vals[s|bit]-vals[s])*factorial(s.bit_count())*
                  factorial(n-1-s.bit_count()) for s in range(len(h)) if not s&bit)
        if fair!=Fraction(total,factorial(n)):
            raise ArithmeticError("order mismatch")
        shares.append(fair)
    if not (sum(shares)==sum(orders)==u and sum(leave)==sum(k*v for k,v in enumerate(orders,1))):
        raise ArithmeticError("conservation mismatch")
    return dict(net=u,leave=leave,orders=orders,order_mean=list(map(str,shares)),
                excess=sum(leave)-u,minimum_external=max(0,sum(max(0,t) for t in leave)-u),
                payment=False)


def paths(tables):
    """Optimal worst loss relative to the empty coalition. Include the empty start."""
    if not tables:
        raise ValueError("no consumers")
    n=check(tables[0])
    if any(check(v)!=n for v in tables):
        raise ValueError("different masks")
    def gains(s):
        return tuple(v[s]-v[0] for v in tables)
    size=1<<n
    best=[(0,())]
    unrestricted=[s for s in range(size) if min(gains(s))>=0]
    monotone={0:()}
    for t in range(1,size):
        pred=[(t^(1<<i),i) for i in range(n) if t&(1<<i)]
        loss=max(0,-min(gains(t)))
        best.append(min((max(loss,best[p][0]),best[p][1]+(i,)) for p,i in pred))
        for p,i in pred:
            if p in monotone and all(v[t]>=v[p] for v in tables):
                monotone[t]=monotone[p]+(i,)
                break
    def row(masks):
        z=max(masks,key=lambda s:(sum(gains(s)),-s.bit_count(),-s))
        return dict(count=len(masks),mask=z,net=sum(gains(z)),by_consumer=list(gains(z)))
    reached=[s for s in range(size) if best[s][0]==0]
    return dict(final_gains=list(gains(size-1)),minimum_loss=best[-1][0],
                witness=list(best[-1][1]),endpoint=row(unrestricted),no_prefix_loss=row(reached),
                monotone=row(monotone),monotone_full=size-1 in monotone,payment=False)
