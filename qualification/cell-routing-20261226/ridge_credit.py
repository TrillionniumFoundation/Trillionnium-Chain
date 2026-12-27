"""Evaluate marginal utility exactly over a finite game, without issuing credit."""
from fractions import Fraction as F
from itertools import permutations
from math import comb,factorial
from pathlib import Path
import sys

from ridge_catalog import PANELS,check,digest,encode
from ridge_worlds import PLAYERS,build

PROFILES = (*PANELS,"balanced","micro","net")
EVERY = 63
MEMBERS = tuple(range(6))


def number(v):
    q = F(v)
    return [q.numerator,q.denominator]


def scores(row):
    panels = row[3:]
    hit = [F(a[7],a[6]) for a in panels]
    average = sum(hit)/3
    cost = sum(F(a[8],a[6]) for a in panels)/3
    by_case = F(sum(a[1] for a in panels),sum(a[0] for a in panels))
    return (*hit,average,by_case,100*average-cost),cost


def path_mean(values):
    credit = [F()]*6
    for order in permutations(MEMBERS):
        m = 0
        for i in order:
            nxt = m|(1<<i)
            credit[i] += values[nxt]-values[m]
            m = nxt
    return [c/factorial(6) for c in credit]


def summarize(values):
    check(len(values)==64 and values[0]==0,"empty")
    means = path_mean(values)
    exit_loss = [values[EVERY]-values[EVERY^(1<<i)] for i in MEMBERS]
    edges = []
    for i in MEMBERS:
        changes = [(values[m|(1<<i)]-values[m],m) for m in range(64) if not (m>>i&1)]
        actual = sum(d/(6*comb(5,m.bit_count())) for d,m in changes)
        check(len(changes)==32 and actual==means[i],"path weighting")
        lo,l = min(changes)
        hi,h = max(changes)
        edges.append(dict(negative=sum(d<0 for d,m in changes),positive=sum(d>0 for d,m in changes),
                          minimum=[l,number(lo)],maximum=[h,number(hi)]))
    check(sum(means)==values[EVERY]-values[0],"efficiency")
    return dict(full=number(values[EVERY]),removal=list(map(number,exit_loss)),
                removal_sum=number(sum(exit_loss)),shapley=list(map(number,means)),
                changes=edges,top=[m for m,v in enumerate(values) if v==max(values)],
                best=number(max(values)))


def weak_max(matrix,m):
    return all(all(matrix[m][k]>=matrix[t][k] for k in range(3))
               for t in range(64) if t!=m and t&m==t)


def crossover(matrix,cost,i):
    m = EVERY^(1<<i)
    inc = matrix[EVERY][3]-matrix[m][3]
    extra = cost[EVERY]-cost[m]
    positive = inc/extra if extra and inc/extra>=0 else None
    return dict(gain=number(inc),extra=number(extra),nonnegative_tie=number(positive) if positive is not None else None,
                slope=number(-extra),always_tied=inc==extra==0)


def investigate(data):
    matrix,cost = zip(*(scores(r) for r in data["rows"]),strict=True)
    result = {k:summarize(v) for k,v in zip(PROFILES,zip(*matrix,strict=True),strict=True)}
    stable = [m for m in range(1,64) if weak_max(matrix,m)]
    active = [m for m in stable if matrix[m][3]>0]
    discounted = [crossover(matrix,cost,i) for i in MEMBERS]
    steps = []
    for i in MEMBERS:
        hit = plus = minus = 0
        for m in range(64):
            if m>>i&1:
                continue
            before = matrix[m]
            after = matrix[m|(1<<i)]
            lost = any(after[k]<before[k] for k in range(3))
            won = any(after[k]>before[k] for k in range(3))
            hit += int(lost)
            plus += int(lost and won)
            minus += int(lost and after[3]>before[3])
        steps.append([hit,plus,minus])
    return dict(worlds=digest(data),players=PLAYERS,results=result,slopes=discounted,stable=stable,
                stable_positive=active,loss_mixed_better=steps,authority=False,payment=False)


if __name__=="__main__":
    print(encode(investigate(build(Path(sys.argv[1])))).decode())
