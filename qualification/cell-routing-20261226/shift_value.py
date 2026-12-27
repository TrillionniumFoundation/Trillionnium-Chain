"""Exact value, possible regressions and tight distribution shift radii on public actions."""
from fractions import Fraction as F
from math import factorial,gcd
from collections import defaultdict
import json
from pathlib import Path
import sys

from paired_review import need

EPOCHS = ("early","full","without_q")
METHODS = ("wide_0","random31_8","p31_8","unit31_8","p63_8","unit63_8","p103_8","unit103_8")
LEVELS = ("family","length","goal","request")
PERIODS = (*EPOCHS,"all")
ROOT = Path(__file__).resolve().parent


def radius(weights,gains):
    """Exact least total variation needed to reduce the mean gain to zero."""
    need(len(weights)==len(gains)>0 and all(type(w) is int and w>0 for w in weights),"support")
    total = sum(weights)
    hist = defaultdict(int)
    for w,d in zip(weights,gains,strict=True):
        hist[F(d)] += w
    bottom = min(hist)
    surplus = sum(x*w for x,w in hist.items())
    start = surplus/total
    moved = F(0)
    trace = []
    if surplus>0 and bottom>0:
        return dict(mean=str(start),bottom=str(bottom),distance=None,moves=[])
    for high in sorted(hist,reverse=True):
        if surplus<=0:
            break
        need(high>bottom,"finite mass")
        take = min(F(hist[high]),surplus/(high-bottom))
        moved += take
        trace.append([str(high),str(take/total)])
        surplus -= take*(high-bottom)
    need(surplus==min(0,start*total) and moved<=total-hist[bottom],"transfer")
    return dict(mean=str(start),bottom=str(bottom),distance=str(moved/total),moves=trace)


def gains(truth,actions):
    need(len(truth)==512 and all(type(y) is int and 0<y<16 for y in truth),"goals")
    weights = [24//factorial(y.bit_count()) for y in truth]
    need(sum(weights)==2880,"mass")
    data = {}
    for epoch in EPOCHS:
        table = []
        for i,y in enumerate(truth):
            money = []
            for key in METHODS:
                a = actions[key+"_"+epoch][i]
                need(type(a) is int and 0<=a<16,"tool number")
                money.append(100*int(a==y)-a.bit_count())
            table.append(tuple(d-money[0] for d in money))
        data[epoch] = table
    return truth,weights,data


def partition(dataset,epoch,level):
    y,w,rows = dataset
    need(level in LEVELS and epoch in EPOCHS,"strata")
    ledger = defaultdict(lambda:[0]*len(METHODS))
    for i,(target,a,row) in enumerate(zip(y,w,rows[epoch],strict=True)):
        family = i//64
        key = (family,dict(family=0,length=target.bit_count(),goal=target,request=i)[level])
        for j,d in enumerate(row):
            ledger[key][j] += d*a
    need(len(ledger)==dict(family=8,length=32,goal=120,request=512)[level],"groups")
    return [tuple(ledger[k]) for k in sorted(ledger)]


def problem(dataset,period,level):
    need(period in PERIODS,"period")
    epochs = EPOCHS if period=="all" else (period,)
    rows = [r for epoch in epochs for r in partition(dataset,epoch,level)]
    objective = tuple(map(sum,zip(*rows,strict=True)))
    # Exact normalization reduces the sensitivity of probe generation to duplicates.
    constraints = sorted(set(tuple(v//g for v in r) for r in rows if (g:=gcd(*r))))
    return objective,constraints,len(rows),2880*len(epochs)


def drift(dataset):
    _,weights,tables = dataset
    out = {}
    for epoch in EPOCHS:
        blocks = partition(dataset,epoch,"family")
        for j,name in enumerate(METHODS):
            d = [r[j] for r in tables[epoch]]
            h = [F(r[j],360) for r in blocks]
            micro = radius(weights,d)
            macro = radius([1]*8,h)
            need(micro["mean"]==macro["mean"],"equivalent center")
            if macro["distance"] is not None:
                need(micro["distance"] is not None and F(micro["distance"])<=F(macro["distance"]),
                     "finer shifts")
            out[name+"_"+epoch] = dict(request=micro,family=macro,
                negatives=[sum(x<0 for x in seq) for seq in (d,h)])
    return out


def dot(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True))


def validate(problem,spec):
    """Any feasible mixture and nonnegative multipliers give an interval. Equality proves optimality."""
    obj,rows,n,total = problem
    p = [F(s) for s in spec["prob"]]
    pairs = spec["dual"]
    need(len(p)==len(obj) and min(p)>=0 and sum(p)==1,"probability")
    need(all(dot(p,r)>=0 for r in rows),"regression")
    need(all(type(i) is int and 0<=i<len(rows) and F(v)>0 for i,v in pairs)
         and len(set(i for i,v in pairs))==len(pairs),"dual")
    hi = max(v+sum(F(t)*rows[i][j] for i,t in pairs) for j,v in enumerate(obj))
    lo = dot(p,obj)
    best = max(d for j,d in enumerate(obj) if all(row[j]>=0 for row in rows))
    need(hi>=lo>=0 and hi>=best,"bound")
    return dict(low=str(F(lo,total)),high=str(F(hi,total)),exact=lo==hi,pure=str(F(best,total)),
                original=n,distinct=len(rows),support=[METHODS[j] for j,v in enumerate(p) if v])


def review(dataset,proof):
    output = {}
    for epoch in PERIODS:
        limits = []
        for level in LEVELS:
            key = epoch+"_"+level
            status = validate(problem(dataset,epoch,level),proof[key])
            limits.append(status)
            output[key] = status
        for parent,child in zip(limits,limits[1:]):
            need(F(parent["high"])>=F(child["low"]) and F(parent["pure"])>=F(child["pure"]),
                 "refinement")
    need(set(proof)==set(output),"coverage")
    return dict(mixtures=output,shift=drift(dataset))


if __name__=="__main__":
    from shift_inputs import verified
    proof = json.loads((ROOT/"shift_proof.json").read_bytes())
    print(json.dumps(review(verified(sys.argv[1]),proof),sort_keys=True,separators=(",",":")))
