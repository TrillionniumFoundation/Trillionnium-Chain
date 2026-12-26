"""Independent all-weight verifier. Exact affine envelopes, no solver and no pair search."""
from fractions import Fraction as Q

from market_data import require
from risk_raw import CUTS, METHODS

PARTS = {"route":88,"service":6,"day":5}
NAMES = sorted(METHODS|{"all","step"})


def check_rows(records, n):
    require(all(type(row) is list and len(row)==12 and all(
            type(x) is int and 0<=x<=n for x in row) and sum(row)==n and row[-1]==0
            for row in records), "paired group counts")


def payoff(hist, t):
    # Scale: sum over the group, 200 units per objective unit. t is a loss tick.
    value = 0
    for j in range(1,7):
        right, wrong = hist[j-1],hist[j+5]
        value += 200*right - (22*j+2+5*t)*(right+wrong)
        value -= 100*(max(0,j-10-t)*right+max(0,j-t)*wrong)
    return value


def grid(records):
    return [[payoff(hist,t) for hist in records] for t in CUTS]


def inner(a,b):
    # Largest height under all lines f_i(x) = a_i*(1-x)+b_i*x on [0,1].
    # A binding nonincreasing left line or nondecreasing right line suffices.
    left, right = min(a), min(b)
    if any(x == left and y <= x for x,y in zip(a,b)):
        return left, Q(0)
    if any(y == right and x <= y for x,y in zip(a,b)):
        return right, Q(1)
    lines = {}
    for x,y in zip(a,b):
        lines[y-x] = min(x,lines.get(y-x,x))
    hull = []
    for slope, offset in sorted(lines.items(),reverse=True):
        while hull:
            d,r,start = hull[-1]
            cross = Q(offset-r,d-slope)
            if start is None or cross > start:
                break
            hull.pop()
        hull.append((slope,offset,cross if hull else None))
    for slope,offset,cross in hull:
        if slope <= 0:
            require(cross is not None and 0 < cross < 1,"internal maximum")
            return slope*cross+offset, cross
    raise ValueError("no boundary")


def shape(old,new):
    require(len(old) == len(new) == len(CUTS) and len(old[0]) > 0
            and all(len(row)==len(old[0]) and all(type(x) is int for x in row)
                    for m in (old,new) for row in m), "support shape")


def dual(old, new):
    shape(old,new)
    # For each OLD tick choose a single NEW threshold simultaneously for all groups.
    values = []
    certificate = []
    for fixed in old:
        curves = [[v-u for v,u in zip(row,fixed)] for row in new]
        best = None
        for i,(a,b) in enumerate(zip(curves,curves[1:])):
            value, weight = inner(a,b)
            if best is None or value > best:
                best, threshold = value, CUTS[i]+weight*(CUTS[i+1]-CUTS[i])
        values.append(best)
        certificate.append(threshold)
    return min(values), certificate


def lower(old, new, cert, claimed):
    # Verify an arbitrary certificate by interpolation. Thresholds may be between ticks.
    shape(old,new)
    require(len(cert)==len(CUTS), "certificate length")
    for fixed, t in zip(old,cert):
        require(type(t) in (int,Q) and CUTS[0]<=t<=CUTS[-1], "threshold")
        a = next(i for i in range(len(CUTS)-1) if t<=CUTS[i+1])
        b = a+1
        w = Q(t-CUTS[a],CUTS[b]-CUTS[a])
        d,m = w.denominator,w.numerator
        require(all((d-m)*x + m*y - d*z >= d*claimed for x,y,z in zip(new[a],new[b],fixed)),
                "lower bound")


def upper(old,new,witness):
    shape(old,new)
    require(type(witness) is list and 1<=len(witness)<=2 and
            all(type(item) is list and len(item)==2 and type(item[0]) is int
                and 0<=item[0]<len(old[0]) and type(item[1]) is int and item[1]>0 for item in witness)
            and len(set(i for i,v in witness))==len(witness), "witness")
    def actual(matrix):
        return max(sum(row[i]*w for i,w in witness) for row in matrix)
    return Q(actual(new)-actual(old),sum(w for i,w in witness))


def verify(old,new,n,report):
    scale = 200*n
    best, proof = dual(old,new)
    lower(old,new,proof,best)
    primal = upper(old,new,report["witness"])
    require(primal == best and best == scale*Q(report["worst"]), "duality gap")
    single = [v-u for u,v in zip(map(max,zip(*old)),map(max,zip(*new)))]
    require(min(single)==scale*Q(report["endpoint"]) and
            (single.count(0),sum(x<0 for x in single),sum(x>0 for x in single))==
            (report["ties"],report["losses"],report["wins"]), "endpoints")
    aggregate = max(map(sum,new))-max(map(sum,old))
    require(aggregate==scale*len(single)*Q(report["pooled"]), "empirical mixture")
    grid_bound = min(max(min(y-x for x,y in zip(h,t)) for t in new) for h in old)
    require(grid_bound <= best, "discrete certificate")
    return dict(discrete=str(Q(grid_bound,scale)),gap=str(Q(best-grid_bound,scale)),
                cert=list(map(str,proof)), fractional=sum(t.denominator>1 for t in proof),
                strict=best<min(single), positive=best>=0 and aggregate>0,
                bound=str(Q(best,scale)), rows=len(single)*len(proof))
