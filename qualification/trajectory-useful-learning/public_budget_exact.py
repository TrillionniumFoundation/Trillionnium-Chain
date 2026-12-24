"""Finite exact games on two disjoint sets of local owners, in integer accuracy ticks."""
from bisect import bisect_right
from fractions import Fraction as F
from itertools import accumulate, permutations
from math import comb, lcm

import public_budget_native as bench
from public_group import check, design, shares, compare


def width(values):
    size = len(values).bit_length()-1
    check(1 <= size <= bench.SIZE and 1 << size == len(values)
          and all(type(x) is int for x in values), "invalid finite game")
    return size


def coefficients(n):
    div = [n*comb(n-1,k) for k in range(n)]
    scale = lcm(*div)
    return scale, [scale//d for d in div]


def local(values):
    n = width(values)
    denominator, weights = coefficients(n)
    result = []
    for i in range(n):
        bit = 1 << i
        numerator = sum(weights[m.bit_count()]*(values[m | bit]-values[m])
                        for m in range(len(values)) if not m & bit)
        result.append(F(numerator,denominator))
    check(sum(result) == values[-1]-values[0], "local signed conservation")
    return tuple(result)


def buckets(values):
    groups = [[] for _ in range(width(values)+1)]
    for mask, v in enumerate(values):
        groups[mask.bit_count()].append(v)
    for g in groups:
        g.sort()
    return [(g, tuple(accumulate(g, initial=0))) for g in groups]


def sums(x, groups):
    for ordered, prefix in groups:
        cut = bisect_right(ordered, x)
        yield prefix[cut]+(len(ordered)-cut)*x


def restricted(left, right):
    """Signed shares for left-side owners in min(left[mask], right[mask])."""
    p, q = width(left), width(right)
    denominator, weights = coefficients(p+q)
    groups = buckets(right)
    numerators = [0]*p
    for m, score in enumerate(left):
        k = m.bit_count()
        totals = list(sums(score, groups))
        # An included owner sees this coalition after joining. Others see it before joining.
        included = sum(weights[k-1+j]*t for j,t in enumerate(totals)) if k else 0
        absent = sum(weights[k+j]*t for j,t in enumerate(totals)) if k < p else 0
        for i in range(p):
            numerators[i] += included if m >> i & 1 else -absent
    return tuple(F(v, denominator) for v in numerators)


def minimum(left, right):
    result = restricted(left, right)+restricted(right, left)
    check(sum(result) == min(left[-1],right[-1])-min(left[0],right[0]), "global signed conservation")
    return result


def paths(order):
    mask = 0
    for i in order:
        mask |= 1 << i
        yield mask


def permutation_moments(values, signed):
    n = width(values)
    check(n <= 6 and len(signed) == n, "bounded enumeration")
    samples = {}
    for order in permutations(range(n)):
        last = values[0]
        step = [0]*n
        for i,m in zip(order, paths(order), strict=True):
            step[i] = values[m]-last
            last = values[m]
        check(sum(step) == values[-1]-values[0], "path efficiency")
        samples[order] = step
    count = len(samples)
    check(all(F(sum(v[i] for v in samples.values()), count) == s
              for i,s in enumerate(signed)), "order truth")
    # V is the average variance across owners. At the same number of path evaluations,
    # pairing has MSE multiplied by 2*Var(pair)/V, which need not be below 1.
    second = sum(x*x for row in samples.values() for x in row)
    paired = sum((x+y)**2 for k, row in samples.items()
                 for x,y in zip(row, samples[k[::-1]], strict=True))
    norm = sum(x*x for x in signed)/n
    var = F(second, count*n)-norm
    rev = F(paired, 4*count*n)-norm
    check(0 <= rev <= var, "paired variance")
    return var, rev


def predecessor_mask(mask):
    """Previous physical ordering alternated the two subgroups of each coarse owner."""
    return sum(1 << (i//2+6*(i%2)) for i in range(12) if mask >> i & 1)


def rebuild_previous(score, unit, old):
    tables = [dict() for _ in old]
    for mask in design():
        m = predecessor_mask(mask)
        for target, value in zip(tables, score(m,m), strict=True):
            target[mask] = F(value,unit)
    check(all(compare(v) == known for v, known in zip(tables,old,strict=True)), "448-game mismatch")


def truths(regional, controls, score, unit, old):
    """Return signed rational tick values for the coarsened and disjoint games."""
    rebuild_previous(score, unit, old)
    coarse = list(zip(*(score(m+(m<<6),m+(m<<6)) for m in range(64)), strict=True))
    six = [shares(v)["signed"] for v in coarse]
    variance = [permutation_moments(v,s) for v,s in zip(coarse, six, strict=True)]
    large = []
    zeros = (F(),)*bench.SIZE
    for j in range(2):
        a,b = [[row[j] for row in layer] for layer in regional]
        joint = minimum([x-controls[0] for x in a], [y-controls[1] for y in b])
        air = local(a)+zeros
        retail = zeros+local(b)
        # A constant dominating opposite domain makes min reduce to the active local game.
        check(air == minimum(a,[unit]*len(b)) and retail == minimum([unit]*len(a),b),
              "dummy-player consistency")
        large.extend((joint, air, retail))
    start, end = score(0,0), score(4095,4095)
    for signed in (six,large):
        for i,v in enumerate(signed):
            check(sum(v) == end[i]-start[i], "efficiency or control mismatch")
    return {6:six, 24:large}, variance
