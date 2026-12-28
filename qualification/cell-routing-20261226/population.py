"""Exact joint allocations on all 15 active sets. No price oracle or settlement hook."""
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import json
import sys

from coalition_data import body,guard
from exit_floor import B,inputs,validate

SETS=tuple(range(1,16))
PAIRS=tuple((s,b) for s in SETS for b in B if s&b)
HERE=Path(__file__).resolve().parent


def necessary(w):
    """Upper-bound every current member by a marginal in a possibly larger set."""
    validate(w)
    best=F(0)
    witness=None
    for s in SETS:
        larger=[t for t in SETS if not s&~t]
        people=[b for b in B if b&s]
        for targets in product(larger,repeat=len(people)):
            steps=sum((t^s).bit_count() for t in targets)
            cash=sum(w[t]-w[t^b] for t,b in zip(targets,people,strict=True))
            if not steps:
                guard(cash>=w[s],"incompatible coalition requirements")
                continue
            loss=F(w[s]-cash,steps)
            if loss>best:
                best=loss
                witness=[s,list(targets)]
    return best,witness


def constraints(w,floor,loss):
    # Each row is a lower bound on a linear form in the 32 active shares.
    for s in SETS:
        active=[b for b in B if b&s]
        yield {(s,b):-1 for b in active},-w[s]
        for side in SETS:
            if not side&~s:
                yield {(s,b):1 for b in active if side&b},w[side]
        for b in active:
            if len(active)>=3:
                yield {(s,b):1},floor
            for entrant in B:
                if not entrant&s:
                    yield {(s|entrant,b):1,(s,b):-1},-loss


def feasible(rows):
    """Feasibility only, rational dual simplex with zero costs and Bland's rule."""
    # basic variable = constant + sum(coeff[nonbasic] * nonbasic)
    tab={}
    for i,(a,rhs) in enumerate(rows,len(PAIRS)):
        tab[i]=(F(-rhs),{PAIRS.index(k):F(v) for k,v in a.items() if v})
    for _ in range(10000):
        leaving=min((i for i,(c,row) in tab.items() if c<0),default=None)
        if leaving is None:
            return {k:tab.get(i,(F(0),{}))[0] for i,k in enumerate(PAIRS)}
        c,row=tab.pop(leaving)
        entering=min((j for j,v in row.items() if v>0),default=None)
        if entering is None:
            raise ValueError("bound unattainable")
        a=row.pop(entering)
        new={j:-v/a for j,v in row.items()}
        new[leaving]=1/a
        val=-c/a
        for i,(constant,old) in tab.items():
            m=old.pop(entering,None)
            if m is not None:
                for j,v in new.items():
                    updated=old.get(j,0)+m*v
                    if updated:
                        old[j]=updated
                    else:
                        old.pop(j,None)
                tab[i]=(constant+m*val,old)
        tab[entering]=(val,new)
    raise ArithmeticError("pivot limit")


def construct(w,floor):
    loss,witness=necessary(w)
    rows=list(constraints(w,floor,loss))
    pay=feasible(rows)
    for a,rhs in rows:
        guard(sum(pay[k]*v for k,v in a.items())>=rhs,"incorrect primal")
    return dict(floor=str(floor),loss=str(loss),obstruction=witness,
                allocation={str(s):[str(pay[s,b]) if s&b else None for b in B] for s in SETS})


def run():
    old=json.loads((HERE/"exit_floor.json").read_bytes())
    panels={}
    for k,row in inputs().items():
        floor=F(old["panels"][k]["conditional_floor"])
        panels[k]=construct(row["worth"],floor)
    return dict(input_sha256=old["input_sha256"],panels=panels)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run())+b"\n")
