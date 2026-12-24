"""Synthetic integer timings. No production or external data."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
from random import Random
from time import process_time_ns

import public_drift as model


def vertices(n,method):
    if method=="concentrated":
        for i in range(n):
            yield tuple((n-1 if j==i else -1) for j in range(n))
        return
    for middle in (range(n) if n%2 else (None,)):
        for picked in combinations((j for j in range(n) if j!=middle),n//2):
            yield tuple(0 if j==middle else 1 if j in picked else -1 for j in range(n))


def brute(rows,method,r):
    u,v = r.numerator,r.denominator
    base,ratios,missing = [],[],False
    for direction in vertices(len(rows),method):
        totals = [sum((v+u*d)*x for x,d in zip(values,direction))
                  for values in zip(*rows)]
        a,b = totals
        base.append(a)
        if b:
            ratios.append(F(a,b))
        else:
            missing = True
    return ((F(min(base),v),F(max(base),v)),
            model.Ratio((min(ratios),max(ratios)) if ratios else None,missing))


def fast(rows,method,r):
    return (model.coefficients([a for a,b in rows],method).limits(r),model.ratios(rows,method,r))


def trial(n,method,r):
    rng = Random(17291+n)
    rows = [(rng.randint(-5,5)*d,d) for d in (rng.randrange(8) for _ in range(n))]
    start = process_time_ns()
    interval,ratio = fast(rows,method,r)
    middle = process_time_ns()
    full = None
    if n<=13:
        raw = brute(rows,method,r)
        full = process_time_ns()-middle
        model.require((interval,ratio)==raw,"vertex mismatch")
    return dict(groups=n,model=method,radius=str(r),total=list(map(str,interval)),
                ratios=list(map(str,ratio.defined)) if ratio.defined else None,
                possible_zero=ratio.zero_possible,fast_cpu_ns=middle-start,brute_cpu_ns=full)


def run():
    files = [Path(__file__),Path(model.__file__)]
    return dict(plan=model.PLAN,source={p.name:sha256(p.read_bytes()).hexdigest() for p in files},
                synthetic_only=True,tests=[trial(n,method,r) for n in (12,13,4096,65536)
                                          for method in model.MODELS for r in (F(1,3),F(1))])


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
