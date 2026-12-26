"""Exact expected lower tail after shuffling fixed within-group quotas."""
from bisect import bisect_right
from collections import Counter
from functools import lru_cache
from fractions import Fraction as F
from math import comb,prod
import json
import sys

from quota_dual import cases,need


def arrangements(q):
    n = sum(q)
    total = 1
    for c in q:
        total *= comb(n,c)
        n -= c
    return total


def binary(q,h):
    # Sample q[0] slots for the first label. A-only adds one, B-only takes one away.
    a,b,both = h[1],h[2],h[3]
    u = both+h[0]
    prob = Counter()
    for i in range(min(q[0],a)+1):
        for j in range(max(0,q[0]-i-u),min(q[0]-i,b)+1):
            prob[b+both+i-j] += comb(a,i)*comb(b,j)*comb(u,q[0]-i-j)
    return prob


def ternary(q,h):
    need(len(q)==3,"at most three positive cells per split")
    ways = {(0,0,0):1}
    seen = 0
    for mask,n in enumerate(h):
        for _ in range(n):
            new = Counter()
            for (a,b,v),w in ways.items():
                if a<q[0]:
                    new[a+1,b,v+(mask&1)] += w
                if b<q[1]:
                    new[a,b+1,v+((mask>>1)&1)] += w
                if seen-a-b<q[2]:
                    new[a,b,v+(mask>>2)] += w
            ways = new
            seen += 1
    return Counter({v:w for (a,b,v),w in ways.items()})


@lru_cache(maxsize=2048)
def distribution(q,h):
    need(len(h)==1<<len(q) and sum(h)==sum(q) and min(q)>0 and min(h)>=0,"support")
    result = binary(q,h) if len(q)==2 else ternary(q,h)
    need(sum(result.values())==arrangements(q),"denominator")
    expectation = sum(sum(q[j] for j in range(len(q)) if mask>>j&1)*c for mask,c in enumerate(h))
    need(sum(k*n for k,n in result.items())*sum(q)==expectation*sum(result.values()),"marginal count")
    return result


def law(splits,fn):
    dist = Counter({0:1})
    for q,rows in splits:
        h = [0]*(1<<len(q))
        for row in rows:
            h[sum(int(fn(r))<<j for j,r in enumerate(row))] += 1
        p = distribution(q,tuple(h))
        next_dist = Counter()
        for u,n in dist.items():
            for v,m in p.items():
                next_dist[u+v] += n*m
        dist = next_dist
    return dist


def blocks(view,plan):
    base,splits = [],[]
    for group,part in zip(view.values(),plan["flow"],strict=True):
        part = sorted(part,key=lambda e:(e[1],e[0]))
        q = tuple(v for j,v in part)
        need(len(group)==sum(q),"quota")
        rows = [tuple(row[j] for j,_ in part) for row in group]
        if len(q)==1:
            base.extend(x[0] for x in rows)
        else:
            splits.append((q,rows))
    take = lambda fn:[(q,[tuple(fn(*x) for x in t) for t in rows]) for q,rows in splits]
    return (sum(x[0] for x in base),take(lambda y,c:y),
            sorted(200*y-c for y,c in base),take(lambda y,c:200*y-c))


def tails(base,splits):
    f = len(base)+sum(sum(q) for q,_ in splits)
    den = prod(arrangements(q) for q,_ in splits)
    values = sorted(set(base).union(z for q,rows in splits for row in rows for z in row))
    ex = marginal = values[-1]*den*f
    changes = 0
    for r,s in zip(values,values[1:]):
        fixed = bisect_right(base,r)
        d = law(splits,lambda t:t<=r)
        need(sum(d.values())==den,"mass")
        mean = sum((z+fixed)*n for z,n in d.items())
        cut = sum(min(20*(z+fixed),f)*n for z,n in d.items())
        upper = min(20*mean,f*den)
        need(cut<=upper,"truncation")
        changes += int(upper>cut)
        ex -= (s-r)*cut
        marginal -= (s-r)*upper
    return F(ex,200*f*den),F(marginal,200*f*den),changes,den


def analyze(view,plan,metrics):
    w,win,base,splits = blocks(view,plan)
    d = law(win,bool)
    tail,marginal,changed,den = tails(base,splits)
    need(den==sum(d.values()) and F(metrics["worst"])==marginal,"tail identity")
    need(F(sum(k*n for k,n in d.items()),den)+w==F(metrics["wins"]),"rescue expectation")
    step = (tail-marginal)/4
    return dict(tables=den,split_sizes=[q for q,_ in splits],tail=tail,marginal=marginal,
                changed_gaps=changed,increase=step,expected_J=F(metrics["J"])+step,
                rescue_range=[w+min(d),w+max(d)],rescue_pmf=sorted((w+z,n) for z,n in d.items()))


def run(*args):
    out = {}
    for k,_,view,plans,_,grade in cases(*args):
        result = {arm:analyze(view,p,grade["scores"][arm]) for arm,p in plans.items()}
        passed = {a:result["risk"]["expected_J"]>result[a]["expected_J"] for a in grade["passed"]}
        out[k] = dict(recommend=passed,same=passed==grade["passed"],arms=result)
    return out


if __name__=="__main__":
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=2,default=str))
