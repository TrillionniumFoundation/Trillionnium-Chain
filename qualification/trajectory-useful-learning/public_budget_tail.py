"""Post-plan diagnostic. Chance of never observing a strict retail bottleneck on sampled paths."""
from bisect import bisect_left
from fractions import Fraction as F
from math import factorial

from public_budget_sample import LENGTHS, METHODS, REPEATS, orders
from public_group import check


def hits(n, rare):
    """Count permutations by their first rare prefix. No overlapping events are double counted."""
    check(1 <= n <= 24 and len(rare) <= 8192 and all(type(t) is int and 0 <= t < 1<<n for t in rare),
          "invalid rare set")
    fact = [factorial(k) for k in range(n+1)]
    reached = [[] for _ in range(n+1)]
    count = 0
    for m in sorted(set(rare),key=int.bit_count):
        k = m.bit_count()
        first = fact[k]-sum(fact[k-j]*sum(v for t,v in reached[j] if t & m == t) for j in range(k))
        check(first >= 0, "negative first count")
        if first:
            reached[k].append((m,first))
            count += first*fact[n-k]
    check(count <= fact[n], "overlapping permutations")
    return F(count,fact[n])


def zero_signal(tables,controls,truth,unit):
    # A component of the fixed 24-owner sensitivity study. Keep all per-mask data local.
    out = []
    for j in range(2):
        a,b = [[v[j]-c for v in t] for t,c in zip(tables,controls,strict=True)]
        right = sorted((y,m) for m,y in enumerate(b))
        rare = {i+(m<<12) for i,x in enumerate(a) for y,m in right[:bisect_left(right,(x,))]}
        check(len(rare) <= 4096, "not sparse")
        inverse = rare | {(1<<24)-1-m for m in rare}
        results = {}
        for method, events, step in zip(METHODS,(rare,inverse),(1,2),strict=True):
            hit = hits(24,events)
            missed = {str(k):0 for k in LENGTHS}
            for r in range(REPEATS):
                any_hit = False
                for index,order in enumerate(orders(24,r),1):
                    mask = 0
                    any_hit |= mask in events
                    for owner in order:
                        mask |= 1<<owner
                        any_hit |= mask in events
                    if index*step in LENGTHS and not any_hit:
                        missed[str(index*step)] += 1
                    if any_hit or index*step == LENGTHS[-1]:
                        break
            results[method] = dict(unit_hit_probability=float(hit),
                no_hit_probability={str(k):float((1-hit)**(k//step)) for k in LENGTHS},
                empirical_no_hit_repeats=missed)
        retail = truth[3*j][12:]
        out.append(dict(rare_coalitions=len(rare),nonzero_retail_signs=sum(x != 0 for x in retail),
                        mean_absolute_retail_ppm=round(float(sum(map(abs,retail))/(12*unit))*1e6,6),
                        **results))
    return out
