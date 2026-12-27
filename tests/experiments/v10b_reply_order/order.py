"""Separate order effects from measured receiver service requirements."""
from fractions import Fraction
from pathlib import Path
import argparse
import json
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_receiver_path"))
import receiver as h
from receiver import c,S,check


def order(tape):
    return sorted(tape,key=lambda z:(z[0],z[1],z[-1][0]))


def constrained(seg,tape,saves,budget,single):
    # For one job the reverse bound is necessary for every possible order.
    # Intersect singleton constraints in block coordinates.
    limits,initial=h.constraints(seg,[],budget)
    for items in ([[q]for q in tape] if single else [tape]):
        row,fail=h.constraints(seg,items,budget)
        if fail:
            return None,fail
        for i,z in enumerate(row):
            if z[0]<limits[i][0]:
                limits[i]=z
    return h.minimum(seg,saves,limits)


def earliest(seg,tape,saves,rate):
    # A causal non-delay alternative. Check all jobs ready at the decision.
    f,_=h.replay(seg,saves,[],rate)
    jobs=[]
    last=0
    for target,period,transfer,tip,begin,end,reply in tape:
        i=reply[1]-seg[0]["h"]
        release=max(seg[i]["ready"],f[i-1]if i else 0)+transfer-seg[i]["base"]
        jobs.append((max(target,release),target,period,reply[0],end-begin))
    times=[]
    seq=[]
    while jobs:
        last=max(last,min(v[0]for v in jobs))
        key=min((j[1],j[2],j[3],k)for k,j in enumerate(jobs)if j[0]<=last)
        r,d,p,i,service=jobs.pop(key[-1])
        seq.append((i,p))
        last+=service
        times.append(last-d)
    return seq,times


def solve(seg,tape,budget):
    saves=h.reductions(seg,"change")
    base,_=h.minimum(seg,saves,h.constraints(seg,[],budget)[0])
    fixed,_=constrained(seg,tape,saves,budget,False)
    loose,why=constrained(seg,tape,saves,budget,True)
    sorted_tape=order(tape)
    ordered,restriction=constrained(seg,sorted_tape,saves,budget,False)
    for x in (fixed,ordered):
        if x is not None:
            check(loose is not None and x>=loose,"necessary")
    test=loose if loose is not None else Fraction(1)
    seq,times=earliest(seg,tape,saves,test)
    fin,policy=h.replay(seg,saves,sorted_tape,test)
    worst=max(v-a["due"]for v,a in zip(fin,seg,strict=True))
    valid=worst<=6*S and max(times)<=budget
    before=[(z[-1][0],z[1])for z in tape]
    n=sum(a!=b for a,b in zip(seq,before,strict=True))
    if valid:
        check(loose is not None,"lower attained")
    return dict(budget=budget,block_only=h.describe(base),recorded=h.describe(fixed),
                sorted_by_demand=h.describe(ordered),lower=h.describe(loose),
                lower_reason=why,strict_order_reason=restriction,earliest_at=h.describe(test),
                work_conserving_max=h.describe(max(times)),strict_max=h.describe(max(policy)),
                different_positions=n,attained=valid,impossible=loose is None,
                sorted_attained=loose is not None and ordered==loose)


def one(row):
    name,k,ms,y,x,d=row
    seg=h.split(x)
    tape=x["tail"]["requests"]
    inv=sum(a[0]>b[0]for i,a in enumerate(tape)for b in tape[i+1:])
    return dict(name=name,period_ms=ms,blocks=len(seg),inversions=inv,
                max_reversal=max([0]+[a[0]-b[0]for i,a in enumerate(tape)for b in tape[i+1:]]),
                original_binding_failures=sum(t["parts"]["binding"]>S for t in seg),
                decisions=[solve(seg,tape,b)for b in (S//4,S)])


def report(rows):
    return dict(conditional=True,trials=[one(row)for row in rows],
                qualification="HOLD_NO_GO",production=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--folder",type=Path,default=c.HERE/"observations")
    print(json.dumps(report(c.collect(p.parse_args().folder)),sort_keys=True,separators=(",",":")))
