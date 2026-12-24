"""Exact conditional expectations given projected local orders. All returned values are signed ticks."""
from bisect import bisect_right
from fractions import Fraction as F
from functools import lru_cache
from itertools import accumulate,combinations
from math import comb
from random import Random

from public_group import check


METHODS = ("plain","interleaved","crossed")
K = 24*2*3*2


def orders(m,repeat,L=128):
    check(type(m) is int and 1 <= m <= 12 and type(repeat) is int and 0 <= repeat < 256
          and type(L) is int and 1 <= L <= 128,"invalid design")
    rng = Random(241227000+2000*m+repeat)
    for _ in range(L):
        items = list(range(2*m))
        rng.shuffle(items)
        yield tuple(items)


def projections(m,draws):
    check(1 <= m <= 12 and 1 <= len(draws) <= 128,"unsupported dimensions")
    out = []
    for order in draws:
        check(sorted(order) == list(range(2*m)) and all(type(i) is int for i in order), "path")
        local = ([],[])
        masks = ([0],[0])
        for i in order:
            d,j = divmod(i,m)
            local[d].append(j)
            masks[d].append(masks[d][-1] | (1 << j))
        out.append((order,local,masks))
    return out


@lru_cache(maxsize=12)
def weights(m):
    check(type(m) is int and 1 <= m <= 12,"bad interleaving size")
    w = tuple(tuple(comb(k+l,k)*comb(2*m-1-k-l,m-1-k) for l in range(m+1)) for k in range(m))
    check(all(sum(row)==comb(2*m,m) for row in w),"shuffle count")
    return w


def mean_sums(grid):
    """One order-statistics table for each opposite-side prefix length."""
    result = []
    for column in zip(*grid,strict=True):
        sorted_values = sorted(column)
        result.append((sorted_values,tuple(accumulate(sorted_values,initial=0))))
    return result


def opposite(t, index):
    values, sums = index
    cut = bisect_right(values,t)
    return sums[cut]+(len(values)-cut)*t


def estimates(m,paths,layers):
    L = len(paths)
    check(1 <= L <= 128 and len(layers)==2, "sample coverage")
    lists = [[],[]]
    direct, inter, cross = [[0]*(2*m) for _ in range(3)]
    for order,_,masks in paths:
        for d in (0,1):
            lists[d].append([layers[d][k] for k in masks[d]])
        x,y = lists[0][-1],lists[1][-1]
        old = min(x[0],y[0])
        a = b = 0
        for i in order:
            if i < m:
                a += 1
            else:
                b += 1
            new = min(x[a],y[b])
            direct[i] += new-old
            old = new
    w = weights(m)
    for d in (0,1):
        other = mean_sums(lists[1-d])
        # Cache a block only when the complete local score t agrees.
        blocks = {t:tuple(opposite(t,index) for index in other) for row in lists[d] for t in row}
        for route,x,y in zip(paths,lists[d],lists[1-d],strict=True):
            for k,i in enumerate(route[1][d]):
                old,new = x[k],x[k+1]
                if new == old:
                    continue
                before,after = blocks[old],blocks[new]
                inter[d*m+i] += sum(wt*(min(new,v)-min(old,v))
                                    for wt,v in zip(w[k],y,strict=True))
                cross[d*m+i] += sum(wt*(hi-lo) for wt,hi,lo in zip(w[k],after,before,strict=True))
    total = L*comb(2*m,m)
    value = min(v[(1<<m)-1] for v in layers)-min(v[0] for v in layers)
    results = {}
    for key,raw,scale in zip(METHODS,(direct,inter,cross),(L,total,L*total),strict=True):
        check(sum(raw)==value*scale,"conditional signed conservation")
        results[key] = tuple(F(x,scale) for x in raw)
    return results


def support(m,paths):
    direct,inter = set(),set()
    sets = [set(),set()]
    for order,_,masks in paths:
        pos = [0,0]
        direct.add((0,0))
        for i in order:
            pos[i//m] += 1
            direct.add((masks[0][pos[0]],masks[1][pos[1]]))
        inter.update((a,b) for a in masks[0] for b in masks[1])
        for d in (0,1):
            sets[d].update(masks[d])
    check(direct <= inter,"incomplete path support")
    return direct,inter,sets


def rare_support(paths_seen,layers):
    direct,inter,(a,b) = paths_seen
    x,y = layers
    pairs = {(i,j) for i in a for j in b if x[i] > y[j]}
    return pairs,[len(pairs & direct),len(pairs & inter),len(pairs)]


def sparse(m,pairs,layers,known_count,H,p):
    """Attribute only the nonzero part of D=max(air-retail,0), and enclose all other terms."""
    check(type(known_count) is int and 0 <= len(pairs) <= known_count
          and 0 <= p <= 1 and H >= 0, "inconsistent event count")
    n = 2*m
    missing = known_count-len(pairs)
    estimate = [F()]*n
    for left,right in pairs:
        mask = left | (right << m)
        value = layers[0][left]-layers[1][right]
        check(0 < value <= H,"bad rare gap")
        k = mask.bit_count()
        for i in range(n):
            included = mask >> i & 1
            estimate[i] += F(value*(-1 if included else 1), n*comb(n-1,k-included))
    # A missing event of size k would itself be hit with probability 1/C(n,k).
    weights_left = [F(1,n*comb(n-1,k-j)) for k in range(n+1) for j in (0,1)
                    if 0 <= k-j < n and F(1,comb(n,k)) <= p]
    check(not missing or weights_left, "unreachable event")
    radius = H*min(p,missing*max(weights_left,default=F()))
    bound = H*p
    interval = tuple((max(-bound,v-radius),min(bound,v+radius)) for v in estimate)
    check(all(lo<=hi for lo,hi in interval),"inconsistent gap or probability")
    return interval


def certification(intervals,unit):
    return dict(strict_signs=sum(lo>0 or hi<0 for lo,hi in intervals),
                exact_zeros=sum(lo==hi==0 for lo,hi in intervals),
                strict_pairs=sum(a>d or c>b for (a,b),(c,d) in combinations(intervals,2)),
                mean_width_ppm=round(float(sum(b-a for a,b in intervals)/(unit*len(intervals)))*1e6,6))


def simultaneous(signed,m,length,unit,H):
    # ln(40*K)<10. K counts both prefixes, both games and all three methods.
    # Hoeffding's bound with absolute ranges 1 (left) and min(1,H/unit) (right).
    scale = [unit]*m+[min(unit,H)]*m
    marked = sum(x*x*length > 20*r*r for x,r in zip(signed,scale,strict=True))
    pairs = sum((signed[i]-signed[j])**2*length > 20*(scale[i]+scale[j])**2
                for i,j in combinations(range(2*m),2))
    return dict(strict_signs=marked,strict_pairs=pairs)
