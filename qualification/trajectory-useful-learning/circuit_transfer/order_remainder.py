"""Exact residual utility for audited teacher continuations, for a small fixed panel."""
from fractions import Fraction as F
from itertools import product,accumulate
from math import prod,comb
from pathlib import Path
import json
import sys

import order_sample as a

check = a.check


def floor_value(grouped,q):
    # grouped contains the unaudited lengths and their multiplicities in increasing order.
    total = sum(n for _,n in grouped)
    check(0<=q<=total)
    result = -2*total
    for length,n in grouped:
        use = min(n,q)
        result += (length+2)*use
        q -= use
        if not q:
            break
    return result


def residual(lengths,k,h):
    check(all(type(l) is int and l>0 for l in lengths))
    q = a.lower(len(lengths)+k,k,h)-h
    return sum(sorted(lengths)[:q])-2*(len(lengths)-q)


def known(n,positive_lengths):
    """Worst case after independent, distinct, same-endpoint positive receipts on retained tasks."""
    check(type(n) is int and 0<=len(positive_lengths)<=n)
    check(all(type(v) is int and v>0 for v in positive_lengths))
    return -2*n+sum(x+2 for x in positive_lengths)


def needed(n,lengths):
    def first(reverse):
        order = sorted(lengths,reverse=reverse)
        for i,z in enumerate(accumulate(x+2 for x in order),1):
            if z>2*n:
                check(known(n,order[:i])>0>=known(n,order[:i-1]))
                return i
        return None
    return [first(True),first(False)]


def witness_for_actual_lengths(lengths):
    # Among all label assignments, not just the observed outcomes, maximize the
    # residual lower bound at each (k,h) by leaving the longest submissions.
    ordered = sorted(lengths)
    n = len(ordered)
    for h in range(n+1):
        for k in range(h,n):
            val = residual(ordered[k:],k,h)
            if val>0:
                return dict(checked=k,observed_hits=h,lower=val,remaining_failure=-2*(n-k))


def evaluate(rows):
    base = a.evaluate(rows)
    size,wins,errors,paid,net = base["counts"]
    total = tuple((n,g+b) for n,g,b in rows)
    positives = [l for l,_,b in rows for _ in range(b)]
    options = [tuple((x+y,y,y*l,comb(b,x)*comb(h,y))
                     for x in range(b+1) for y in range(h+1)) for l,b,h in rows]
    hist = [[0]*11 for _ in range(size+1)]
    patterns = 0
    witness = None
    for counts in product(*options):
        patterns += 1
        ns,hs,amounts,ways = zip(*counts,strict=True) if counts else ((),(),(),())
        group = tuple((row[0],n) for row,n in zip(rows,ns,strict=True))
        n,r = sum(ns),sum(hs)
        k,h = size-n,wins-r
        weight = prod(ways)
        actual = sum(amounts)-2*(n-r)
        q = a.lower(size,k,h)-h
        before = floor_value(total,q)+2*k
        limit = floor_value(group,q)
        check(limit>=before)
        observed = limit>0
        if observed and (witness is None or h<witness[0]):
            witness = [h,k,[l-c[0] for (_,l),c in zip(total,counts,strict=True)]]
        col = hist[k]
        for j,x in enumerate((1,before>0,observed,observed and actual<=0,actual<limit,
                              actual if observed else 0,actual,limit>before,limit-before,
                              actual<before,before>0 and actual<=0)):
            col[j] += weight*x
    for k,col in enumerate(hist):
        check(col[0]==comb(size,k) and col[1]<=col[2] and col[3]<=col[4] and col[9]<=col[4])
        check(col[4]*20<=col[0])
    rates = {}
    for d in a.DENOMS:
        denom = d**size
        z = [F(sum(row[j]*(d-1)**(size-k) for k,row in enumerate(hist)),denom) for j in range(11)]
        p,gain,false,miss,ev,old = map(F,base["rates"][str(d)])
        check((z[0],z[1],z[6],z[9],z[10])==(1,p,ev,miss,false))
        rates[str(d)] = {key:str(v) if v is not None else None for key,v in dict(
                   pass_rate=z[2],prior=p,false_pass=z[3],noncoverage=z[4],positive_actual=gain,
                   conditional_failure=z[3]/z[2] if z[2] else None,admitted_value=z[5],
                   conditional_value=z[5]/z[2] if z[2] else None,
                   previous_value=old,strict=z[7],expected_bound_gain=z[8]).items()}
    return dict(patterns=patterns,population=2**size,rates=rates,counts=base["counts"],
                direct_limits=needed(size,positives),smallest_seen_h=witness)


def report(folder):
    tables,base = a.source(folder)
    fixed = tables["0123"]["shared"]
    result = evaluate(fixed)
    check(result["counts"]==base["0123"]["stop"]["shared"]["all"][2:7])
    prior = json.loads(Path(__file__).with_name("order_sample.json").read_bytes())["primary"]
    check(a.evaluate(fixed)==prior)
    result["hypothetical"] = witness_for_actual_lengths([l for l,b,h in fixed for _ in range(b+h)])
    result.update(target_met=F(result["rates"]["4"]["pass_rate"])>=F(4,5),actual_sampling=False,settlement=False)
    return result


if __name__=="__main__":
    print(json.dumps(report(sys.argv[1]),sort_keys=True,separators=(",",":")))
