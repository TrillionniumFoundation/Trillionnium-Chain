"""Exact four-member coalition LP. Verify with integer incidence and rational arithmetic."""
from fractions import Fraction as Q
from functools import lru_cache
from itertools import combinations,permutations
import json
from pathlib import Path
import sys

from coalition_data import SIDES,SEGMENTS,guard,body

GROUPS = tuple(range(1,16))
FULL = GROUPS[-1]
COST = {s:s.bit_count()*(s.bit_count()-1) for s in GROUPS}


def dot(s,payout):
    return sum(x for p,x in zip(SIDES,payout,strict=True) if p&s)


def incidence(s):
    return [int(p&s!=0) for p in SIDES]


def inverse(rows):
    a = [[Q(v) for v in incidence(s)]+[Q(i==j) for j in range(4)] for i,s in enumerate(rows)]
    for i in range(4):
        k = next((j for j in range(i,4) if a[j][i]),None)
        if k is None:
            return None
        a[i],a[k] = a[k],a[i]
        a[i] = [v/a[i][i] for v in a[i]]
        for j in range(4):
            if j!=i and a[j][i]:
                a[j] = [u-a[j][i]*v for u,v in zip(a[j],a[i],strict=True)]
    return tuple(tuple(r[4:]) for r in a)


@lru_cache(maxsize=1)
def bases():
    out = []
    for rows in combinations(GROUPS,4):
        inv = inverse(rows)
        if inv is None:
            continue
        weights = [sum(col) for col in zip(*inv,strict=True)]
        if min(weights)<0:
            continue
        dual = tuple((s,w) for s,w in zip(rows,weights,strict=True) if w)
        guard(all(sum(w for s,w in dual if s&p)==1 for p in SIDES),"balance")
        out.append((dual,rows,inv))
    return tuple(out)


def witness(v):
    guard(set(v)==set(GROUPS),"complete game")
    for dual,rows,inv in bases():
        x = [sum(v[s]*w for s,w in zip(rows,r,strict=True)) for r in inv]
        if all(dot(s,x)>=v[s] for s in GROUPS):
            guard(sum(x)==sum(v[s]*w for s,w in dual),"dual gap")
            return x,dual
    raise ValueError("missing LP solution")


def exact(v):
    x,d = witness(v)
    return dict(pay=list(map(str,x)),minimum=str(sum(x)),subsidy=str(sum(x)-v[FULL]),
                dual=[[s,str(w)] for s,w in d])


def frontier(v):
    # The weighted cost of a balanced family is at most 12. Only the full group pays 12.
    all_d = sorted({r[0] for r in bases()})
    bounds = []
    for d in all_d:
        den = COST[FULL]-sum(COST[s]*w for s,w in d)
        guard(den>0 or d==((FULL,Q(1)),),"cost slope")
        if den>0:
            b = (v[FULL]-sum(v[s]*w for s,w in d))/den
            bounds.append((b,d))
    limit,dual = min(bounds)
    trial = max(Q(0),limit)
    net = {s:v[s]-trial*COST[s] for s in GROUPS}
    check = exact(net)
    gap = sum(net[s]*w for s,w in dual)-net[FULL]
    guard((limit<0 and gap>0 and Q(check["subsidy"])>0) or
          (limit>=0 and gap==0 and Q(check["subsidy"])==0),"frontier")
    return dict(count=len(all_d),cap=str(limit) if limit>=0 else None,
                bound=str(limit),family=[[s,str(w)] for s,w in dual],at_trial=check,
                trial=str(trial),violation=str(gap))


def shapley(v):
    acc = [0]*4
    for order in permutations(range(4)):
        prior = 0
        for k in order:
            next_ = prior|SIDES[k]
            acc[k]+=v[next_]-v.get(prior,0)
            prior = next_
    guard(sum(acc)==24*v[FULL],"marginal conservation")
    return [Q(u,24) for u in acc]


def objections(v,x):
    losses = [v[s]-dot(s,x) for s in GROUPS]
    worst = max(losses)
    guard(sum(x)==v[FULL] and worst>=0,"payments")
    return dict(all=[s for s,t in zip(GROUPS,losses,strict=True) if t>0],
                amount=str(worst),argmax=losses.index(worst)+1 if worst else None,
                missed=min(x)>=0 and worst>0)


def collect(profiles,kind):
    guard(kind in SEGMENTS,"pool")
    take = [0,1] if kind=="all" else [SEGMENTS.index(kind)]
    values = {s:[sum(profiles[str(s)]["hits"][g][i] for g in take) for i in range(4)] for s in GROUPS}
    base = [values[p][j] for j,p in enumerate(SIDES)]
    v = {s:dot(s,values[s])-dot(s,base) for s in GROUPS}
    guard(all(v[p]==0 for p in SIDES),"reservation")
    original = [k-j for k,j in zip(values[FULL],base,strict=True)]
    marginal = shapley(v)
    capped = v.copy()
    for p,floor in zip(SIDES,original,strict=True):
        capped[p] = max(0,floor)
    return dict(base=base,combined=values[FULL],original=original,worth=[v[s] for s in GROUPS],
                average=list(map(str,marginal)),departures=objections(v,original),
                blocking=objections(v,marginal),minimum=exact(v),no_losses=exact(capped),
                transport=frontier(v))


def study(path):
    profiles = json.loads(Path(path).read_bytes())["profiles"]
    return {k:collect(profiles,k) for k in SEGMENTS}


if __name__=="__main__":
    out = {Path(p).stem:study(p) for p in sys.argv[1:]}
    sys.stdout.buffer.write(body(out)+b"\n")
