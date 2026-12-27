"""Exact synthetic probabilities for a balanced null and all short weighted paths."""
from fractions import Fraction as F
from itertools import product
from math import comb
import json

from paired_review import BARRIER,DEN,ONE,Pair,need,sign,update

LIMIT = ONE*len(DEN)*BARRIER


def balanced(half):
    """Count entire binary order classes. Every order has probability 1/binom(2m,m)."""
    pair = Pair(1,2,1)
    lo,hi = pair.bounds()
    need(pair.see(1)==hi==-lo==2400 and pair.see(2)==lo,"binary endpoint")
    # Divide all scores by 4800. Remaining upper budget is exactly the number of ones left.
    found = {}
    total = skipped = nodes = 0

    def visit(ones,zeros,capital):
        nonlocal total,skipped,nodes
        nodes += 1
        remain = ones+zeros
        count = comb(remain,ones)
        if not zeros:
            # Exact non-improvement takes priority at this point.
            total += count
            return
        if sum(capital)>=LIMIT:
            when = 2*half-remain
            found[when] = found.get(when,0)+count
            total += count
            return
        # At a given number of prior wins, intervening losses only raise the upper mean.
        # Each loss factor is at most one. Moving every win to the front bounds all future prefixes.
        best = capital
        for j in range(ones,0,-1):
            best = update(best,j,j+zeros,1,1)
        if sum(best)<LIMIT:
            total += count
            skipped += count
            return
        if ones:
            visit(ones-1,zeros,update(capital,ones,remain,1,1))
        visit(ones,zeros-1,update(capital,ones,remain,0,1))

    visit(half,half,(ONE,)*len(DEN))
    need(total==comb(2*half,half),"partition")
    bad = sum(found.values())
    need(BARRIER*bad<=total,"risk")
    return dict(half=half,orders=total,branches=nodes,pruned=skipped,early=sorted(found.items()),false=bad)


def heterogeneous():
    """Reveal each of six unequal widths by every possible sequential draw."""
    pairs = [Pair(1,2,1),Pair(3,2,2),Pair(7,6,3),Pair(2,3,1),Pair(3,5,2),Pair(7,11,3)]
    bounds = [p.bounds() for p in pairs]
    widths = [b-a for a,b in bounds]
    need(all(widths),"nondegenerate")
    cases = nodes = 0
    peak = F(0)
    for bits in product((0,1),repeat=len(pairs)):
        actual = [pair[end] for pair,end in zip(bounds,bits,strict=True)]
        if sum(actual)>0:
            continue
        cases += 1

        def walk(left,capital,low):
            nonlocal nodes
            nodes += 1
            span = sum(widths[i] for i in left)
            stop = sign(low,span)
            if stop:
                need(stop==-1,"sign")
                return F(0)
            if sum(capital)>=LIMIT:
                return F(1)
            # Check the actual conditional expectation using integer numerators.
            payments = [0]*len(DEN)
            failure = F(0)
            for i in left:
                c = widths[i]
                x = actual[i]-bounds[i][0]
                next_value = update(capital,-low,span,x,c)
                payments = [v+c*z for v,z in zip(payments,next_value,strict=True)]
                failure += F(c,span)*walk(tuple(t for t in left if t!=i),next_value,low+x)
            need(all(v<=span*old for v,old in zip(payments,capital,strict=True)),"conditional")
            return failure

        p = walk(tuple(range(len(pairs))),(ONE,)*len(DEN),sum(a for a,b in bounds))
        need(0<=p<=F(1,BARRIER),"probability")
        peak = max(p,peak)
    return dict(bounds=bounds,nulls=cases,states=nodes,peak=[peak.numerator,peak.denominator])


def paths():
    return dict(weighted=heterogeneous(),balanced=[balanced(t) for t in (13,14,16,20)])


if __name__=="__main__":
    print(json.dumps(paths(),sort_keys=True,separators=(",",":")))
