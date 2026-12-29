"""Post-hoc diagnostic: pre-fund one task set before seeing the supply mask."""
from functools import reduce
from itertools import combinations
from operator import and_
import json

from payout_check import ALL,get,need
from review_exposure_check import FULL,expand


def smallest(family):
    return sorted({m for m in family if not any(a!=m and a&m==a for a in family)})


def count(b):
    return min((m.bit_count() for m in range(128) if b>>m&1),default=None)


def profile(supplies,p,k):
    # Cross all independent supply choices by union. Independently, intersect
    # lists of acceptable pre-funded populations as 128-bit truth tables.
    options = [next(v[k-1][0] for lower,v in reversed(hist) if lower<=p) for hist in supplies]
    common = [0]
    truth = []
    for row in options:
        common = smallest({a|b for a in common for b in row})
        truth.append(expand(row))
    accept = reduce(and_,truth,FULL)
    need(accept==expand(common))
    cost = count(accept)
    if cost==0:
        return dict(n=0,choices=[0],minimum=[0],mandatory=0,witness=[])
    sub = next(s for size in range(1,17) for s in combinations(ALL,size)
               if count(reduce(and_,(truth[i] for i in s),FULL))==cost)
    return dict(n=cost,choices=common,minimum=[m for m in common if m.bit_count()==cost],
            mandatory=reduce(and_,common,127) if common else None,witness=sub)


def run():
    data = get("review_exposure.json")["data"]
    results = {s:[[profile(v,p,k) for k in (5,6)] for p in range(5)] for s,v in data.items()}
    return dict(schema="review-exposure-common-1",prices=list(range(5)),limits=[5,6],
        results=results,settlement=False,external=False,post_hoc=True)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
