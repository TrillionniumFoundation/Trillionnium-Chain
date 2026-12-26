"""Exact failover of a four-owner routing table on already fitted loss tensors.

A donor outage removes outgoing service, not the owner's local prediction.
Reserve <=2 directed connections per owner. A receiver may ignore either.
"""
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
import sys

N=4
OWNER=(1,2,4,8)
ALL=15
CHOICES=tuple(tuple(m for m in range(1,16) if m&o and m.bit_count()<=3) for o in OWNER)


def check(ok):
    if not ok:
        raise ValueError("inconsistent loss or route certificate")


def validate(rows):
    check(len(rows)==N and all(len(r)==ALL for r in rows))
    check(all(type(x) is int and 0<=x<2**128 for r in rows for x in r))


def reserve(masks):
    return sum(m.bit_count()-1 for m in masks)


def project(row,o,offer,offline):
    live=o|(offer&~offline)
    return min((row[m-1],m.bit_count(),m) for m in CHOICES[o.bit_length()-1] if m&live==m)


def table(rows):
    validate(rows)
    base=sum(r[o-1] for r,o in zip(rows,OWNER))
    parts=[{m:[project(r,o,m,f)[0] for f in (0,*OWNER)] for m in options}
           for r,o,options in zip(rows,OWNER,CHOICES)]
    games={}
    for masks in product(*CHOICES):
        loss=[sum(x) for x in zip(*(part[m] for part,m in zip(parts,masks)))]
        gains=tuple(base-x for x in loss)
        check(all(0<=x<=gains[0] for x in gains[1:]))
        games[masks]=gains
    check(len(games)==2401)
    return games


def fixed(games,budget):
    check(type(budget) is int and 0<=budget<=8)
    feasible=[m for m in games if reserve(m)<=budget]
    def best(robust):
        def key(m):
            g=games[m]
            return (-(min(g) if robust else g[0]),-g[0],reserve(m),m)
        chosen=min(feasible,key=key)
        return dict(masks=list(chosen),reserved=reserve(chosen),gain=list(games[chosen]))
    return dict(count=len(feasible),nominal=best(False),robust=best(True))


def price(games,budget,certificate):
    """Verify a global saddle witness with integer numerators and no numeric solver."""
    check(type(budget) is int and 0<=budget<=8)
    entries=certificate["policy"]
    weights={}
    for q in entries:
        m=tuple(q["masks"])
        check(len(m)==4 and all(type(x) is int for x in m))
        check(m in games and reserve(m)<=budget and m not in weights)
        weights[m]=F(q["weight"])
        check(weights[m]>0)
    dual=list(map(F,certificate["donor"]))
    check(len(dual)==4 and sum(dual)==sum(weights.values())==1 and min(dual)>=0)
    primal=[sum(w*games[m][j] for m,w in weights.items()) for j in range(1,5)]
    upper=max(sum(w*x for w,x in zip(dual,g[1:])) for m,g in games.items() if reserve(m)<=budget)
    check(min(primal)==upper==F(certificate["value"]))
    return upper


def analyze(rows):
    games=table(rows)
    return {str(b):fixed(games,b) for b in range(9)}


if __name__=="__main__":
    print(json.dumps(analyze(json.loads(Path(sys.argv[1]).read_bytes())),sort_keys=True,indent=2))
