"""Exact projections of the fixed-airline Shapley set over independent retail intervals."""
from fractions import Fraction as F
from functools import lru_cache
from itertools import combinations
from math import ceil

import public_budget_exact as oracle
from public_group import check

PLAN = "1c5197230e1549d041851dd6902a2f5621ef04a7"
PROTOCOL = "dc15ddd9912e9943aaa93e0ca61655d6433b9ef05c59efb9c64a945950d47fe6"
LEVELS = (0,128,256,384,512,576,640,672,704,736,768,800,816,832,848,864,880,896,912,923)
STANDALONE = (800,896,912,923)
TENTHS = (1,10,100)


def project(x,low,high):
    """Single and pairwise extrema in accuracy ticks. No completion table is required."""
    m = oracle.width(x)
    check(oracle.width(low) == oracle.width(high) == m
          and all(a <= b for a,b in zip(low,high)), "unordered or incomplete bounds")
    scale, weights = oracle.coefficients(2*m)
    by_size = oracle.buckets(x)
    maximum = max(x)
    pairs = list(combinations(range(m),2))

    @lru_cache(maxsize=8192)
    def terms(size,v):
        # min(x,v) - x is zero above the largest left-hand value.
        if v >= maximum:
            return 0,0
        totals = [value-bucket[1][-1] for value,bucket in zip(oracle.sums(v,by_size),by_size)]
        present = sum(weights[k+size-1]*z for k,z in enumerate(totals)) if size else 0
        absent = sum(weights[k+size]*z for k,z in enumerate(totals)) if size<m else 0
        return present,absent

    base_min = base_max = 0
    lo,hi = [0]*m,[0]*m
    pos_min,pos_max = [[0]*m for _ in range(m)],[[0]*m for _ in range(m)]
    for mask,(l,h) in enumerate(zip(low,high)):
        if l >= maximum:
            continue
        size = mask.bit_count()
        a,b = terms(size,l)
        c,d = terms(size,h)
        base_min -= d
        base_max -= b
        outside = [j for j in range(m) if not (mask >> j & 1)]
        for i in range(m):
            if mask >> i & 1:
                lo[i] += a+d
                hi[i] += c+b
                for j in outside:
                    pos_min[i][j] += a+b
                    pos_max[i][j] += c+d
    singles = tuple((F(base_min+l,scale),F(base_max+h,scale)) for l,h in zip(lo,hi))
    differences = tuple((F(pos_min[i][j]-pos_max[j][i],scale),F(pos_max[i][j]-pos_min[j][i],scale))
                        for i,j in pairs)
    check(all(l <= h for l,h in singles) and
          all(singles[i][0]-singles[j][1] <= l <= h <= singles[i][1]-singles[j][0]
              for (i,j),(l,h) in zip(pairs,differences)), "inconsistent projection")
    return singles,differences


def orientation(interval):
    lo,hi = interval
    check(lo <= hi, "invalid interval")
    if lo>0:
        return 1
    if hi<0:
        return -1
    if lo==hi==0:
        return 0
    return None


def magnitude(interval,threshold):
    lo,hi = interval
    check(lo <= hi and threshold >= 0, "invalid magnitude")
    if lo >= -threshold and hi <= threshold:
        return "within"
    if lo > threshold or hi < -threshold:
        return "above"
    return "unknown"


def targets(unit):
    check(type(unit) is int and unit > 0, "inexact scale")
    return {str(k//10) if k%10==0 else "0.1": F(unit*k,10_000_000) for k in TENTHS}


def disjoint(singles):
    return tuple((a-d,b-c) for (a,b),(c,d) in combinations(singles,2))


def count(intervals):
    outcomes = [orientation(v) for v in intervals]
    return dict(strict=outcomes.count(1)+outcomes.count(-1),tie=outcomes.count(0),
                undecided=outcomes.count(None))


def summary(projected,unit):
    singles,pairs = projected
    check(len(singles)>0 and len(pairs)*2 == len(singles)*(len(singles)-1),"invalid projection shape")
    scale = targets(unit)
    bands = {}
    for k,t in scale.items():
        values = [magnitude(v,t) for v in singles]
        bands[k] = dict(within=values.count("within"),above=values.count("above"),
                        undecided=values.count("unknown"))
    signs = count(singles)
    signs.update(positive=sum(l>0 for l,h in singles),negative=sum(h<0 for l,h in singles))
    max_width = max(h-l for l,h in singles)
    return dict(signs=signs,order=count(pairs),subtraction=count(disjoint(singles)),
                magnitude_ppm=bands,max_width_ppm_ceiling=ceil(max_width*10**12/unit)/10**6)


def audit(projected,truth,unit):
    singles,pairs = projected
    bounds = targets(unit)
    for values,target in ((singles,truth),(pairs,tuple(x-y for x,y in combinations(truth,2)))):
        for v,t in zip(values,target,strict=True):
            check(v[0] <= t <= v[1] and orientation(v) in (None,orientation((t,t))), "false order")
    for item,t in zip(singles,truth,strict=True):
        for r in bounds.values():
            check(magnitude(item,r) in ("unknown",magnitude((t,t),r)), "false magnitude")


def nested(before,now):
    check(all(a <= l <= h <= b for prior,current in zip(before,now,strict=True)
              for (a,b),(l,h) in zip(prior,current,strict=True)),"widening bounds")


def first(grid):
    check(tuple(grid) == LEVELS,"wrong prefix schedule")
    def keys(s):
        return {"signs":s["signs"],"order":s["order"],"subtraction":s["subtraction"],
                **s["magnitude_ppm"]}
    starts = {k:None for k in keys(grid[0])}
    starts["complete_residual"] = None
    for q,s in grid.items():
        for k,entry in keys(s).items():
            if entry["undecided"] == 0 and starts[k] is None:
                starts[k] = q
        if not s["remaining"] and starts["complete_residual"] is None:
            starts["complete_residual"] = q
    return starts
