"""Finite population diagnostics for repeated public archive routing."""
from collections import Counter
from fractions import Fraction as F
from public_native_fit import require
from public_fit_dispatch import ROLES


def ahead(order,previous):
    """Stable promotion within the supplied *current* order."""
    if tuple(sorted(order))!=ROLES or previous not in (None,*ROLES):
        raise ValueError("invalid priority list")
    return list(order) if previous is None else [previous]+[x for x in order if x!=previous]


def adjacent(values):
    n = len(values)
    require(n>=2,"insufficient length")
    return dict(matches=sum(a==b for a,b in zip(values,values[1:])),pairs=n-1,
                expectation=str(F(sum(c*(c-1) for c in Counter(values).values()),n)))


def history_mean(orders,labels):
    """For item j, predecessor is absent or one of the other n-1 items, each with probability 1/n."""
    cnt = Counter(labels)
    cost = hits = 0
    for order,y in zip(orders,labels,strict=True):
        for prev,m in [(None,1)]+[(r,cnt[r]-int(r==y)) for r in ROLES]:
            pos = ahead(order,prev).index(y)
            cost += (pos+1)*m
            hits += (pos==0)*m
    return dict(lookups=str(F(cost,len(labels))),first=str(F(hits,len(labels))))


def moments(hist,counts,fn):
    """Compress identical rows and columns before double centering."""
    n = sum(counts.values())
    require(n>1 and n==sum(hist.values()),"unbalanced sample")
    rows = {a:sum(m*fn(a,b) for b,m in counts.items()) for a in hist}
    cols = {b:sum(k*fn(a,b) for a,k in hist.items()) for b in counts}
    mass = sum(rows[a]*k for a,k in hist.items())
    norm = sum(k*m*(n*n*fn(a,b)-n*(rows[a]+cols[b])+mass)**2
               for a,k in hist.items() for b,m in counts.items())
    return F(mass,n),F(norm,(n-1)*n**4)


def bound(observed,mean,var,lower):
    gap = mean-observed if lower else observed-mean
    if gap<=0:
        return F(1)
    return var/(var+gap**2)


def pairing(orders,labels):
    n = len(labels)
    data = Counter(map(tuple,orders))
    counts = Counter(labels)
    for a in data:
        require(tuple(sorted(a))==ROLES,"order")
    require(set(counts)<=set(ROLES),"labels")
    out = {}
    for name,fn in (("first",lambda a,b:int(a[0]==b)),("lookups",lambda a,b:1+a.index(b))):
        mean,var = moments(data,counts,fn)
        shifts = [sum(fn(orders[(i+k)%n],y) for i,y in enumerate(labels)) for k in range(n)]
        require(sum(shifts)==n*mean,"rotation mean")
        x = shifts[0]
        low = name=="lookups"
        prob = bound(x,mean,var,low)
        out[name] = dict(mean=str(mean),variance=str(var),observed=x,shift=shifts[1],
                         cantelli=str(prob),below_005=prob<F(1,20),
                         at_least_as_favorable=sum((v<=x if low else v>=x) for v in shifts),
                         cyclic={str(k):v for k,v in Counter(shifts).items()})
    return out
