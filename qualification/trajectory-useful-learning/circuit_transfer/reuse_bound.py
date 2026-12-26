"""Common nonnegative CPU price, strict buyer value and integer numbers of adaptations."""
from fractions import Fraction as Q
from itertools import product
from pathlib import Path
import sys

from reuse_fee import check,BUY,OUT,SIZES,WORST,moved,load,wire

BILLION = 10**9


def vertices(tv):
    check(tv in WORST)
    return [w for w in product(range(5),repeat=4)
            if sum(w)==4 and sum(abs(z-1) for z in w)==2*tv]


def base(groups,tv):
    # Reuse scores and raw paired costs for every hypothetical amortization count.
    bounds,blocks = [],[]
    for gi,g in enumerate(groups):
        methods = []
        for k in BUY:
            one = []
            for alt in OUT:
                delta = [a-b for a,b in zip(g["p"][k],g["p"][alt],strict=True)]
                v,w = moved(delta,tv)
                one.append((v,w,[(r[alt]-r[k],r["parent"]) for r in g["time"]]))
            methods.append(one)
        bounds.append(methods)
        for w in vertices(tv):
            score = {k:sum(a*b for a,b in zip(g["p"][k],w,strict=True))/4 for k in BUY+OUT}
            for alt in OUT:
                gap = [score[k]-score[alt] for k in BUY]
                for j,r in enumerate(g["time"]):
                    blocks.append(([gi,list(w),alt,j],gap,[r[alt]-r[k] for k in BUY],r["parent"]))
    return bounds,blocks


def edge(method,n):
    return [(v,Q(min(d*n-p for d,p in pairs),n*BILLION)) for v,_,pairs in method]


def allowed(lines):
    a,b = Q(0),None
    for v,m in lines:
        if m>0:
            a = max(a,-v/m)
        elif m<0:
            x = -v/m
            b = x if b is None else min(x,b)
        elif v<=0:
            return
    if a<b:
        return a,b


def fee(item,x):
    return min(v+x*m for v,m in item)


def pure(bounds,n):
    all_lines = [[edge(method,n) for method in row] for row in bounds]
    segments = [[allowed(lines) for lines in group] for group in all_lines]
    stops = sorted({p for group in segments for iv in group if iv for p in iv})
    for a,b in zip(stops,stops[1:]):
        x = (a+b)/2
        if all(any(w and w[0]<x<w[1] for w in group) for group in segments):
            profiles = [[fee(lines,x) for lines in row] for row in all_lines]
            choices = [BUY[r.index(max(r))] for r in profiles]
            value = min(max(r) for r in profiles)
            check(value>0)
            return dict(n=n,rate=str(x),methods=choices,fee=str(value))
    return None


def barrier(record,n):
    label,gap,ds,p = record
    lo,hi = Q(0),None
    for v,d in zip(gap,ds,strict=True):
        m = d*n-p
        if m>0:
            if v>0:
                return
            x = (-v*(n*BILLION))/m
            hi = x if hi is None else min(hi,x)
        elif m<0:
            if v>0:
                lo = max(lo,(-v*(n*BILLION))/m)
        elif v>0:
            return
    if hi is None or lo<=hi:
        return lo,hi,label


def cover(intervals):
    # Supply an explicit ordered subcover of [0,+infinity).
    pending = sorted((w for w in intervals if w),key=lambda r:r[0])
    pos = Q(0)
    result = []
    for lo,hi,info in pending:
        if lo>pos:
            break
        if hi is None or hi>pos:
            while result and lo<=(Q(result[-2][1]) if len(result)>=2 else 0):
                result.pop()
            result.append([str(lo),str(hi) if hi is not None else None,info])
            if hi is None:
                return result
            pos = hi
    return None


def excluded(blocks,n):
    return cover(barrier(b,n) for b in blocks)


def least(predicate,hi=None):
    low = 0
    if hi is None:
        hi = 1
        while not predicate(hi):
            low,hi = hi,2*hi
            check(hi<2**40)
    while low+1<hi:
        mid = (low+hi)//2
        if predicate(mid):
            hi = mid
        else:
            low = mid
    return hi


def bounds_at(groups,tv):
    bounds,blocks = base(groups,tv)
    best = least(lambda k:pure(bounds,k) is not None)
    low = least(lambda k:not excluded(blocks,k),best)
    candidate = pure(bounds,best)
    check(best==1 or not pure(bounds,best-1))
    certificate = excluded(blocks,low-1) if low>1 else []
    check(best>=low and (low==1 or certificate) and not excluded(blocks,low))
    return dict(upper=candidate,lower=low,exclusion=certificate)


def run(folder):
    data = load(folder)
    cases = {f"{size}/{tv}":bounds_at(data[size],tv)
             for size in SIZES for tv in WORST}
    return dict(cases=cases,order=[g["name"] for g in data[128]],production=False,payment=False)


if __name__=="__main__":
    print(wire(run(Path(sys.argv[1]))))
