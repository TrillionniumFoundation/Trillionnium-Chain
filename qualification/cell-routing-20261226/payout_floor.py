"""Componentwise protection of the existing public, integer useful-work credits."""
from collections import deque
from fractions import Fraction as F
from hashlib import sha256
from math import ceil
from pathlib import Path
from typing import NamedTuple
import json

from sunk_market import BITS,STATES,networks,suppliers,rights,realized,need

ROOT = Path(__file__).resolve().parent
PINS = {"available_offer.json":"f986099e70da814cd80cb8e420f2a77bf1750ceed34df7175ea1ebb973935ede",
        "sunk_offer.json":"6a0ca997d6ddf40f2107d0c9f82791d71c47b7705225dd3cccf8f5170061d881"}


class Option(NamedTuple):
    g: tuple
    scores: tuple
    floors: tuple
    cost: int


def pinned(name):
    raw = (ROOT/name).read_bytes()
    need(sha256(raw).hexdigest()==PINS[name])
    return json.loads(raw)


def minimum(raw,score):
    classes = {}
    for amounts,z in zip(raw,score,strict=True):
        previous = classes.get(z, (0,)*4)
        classes[z] = tuple(map(max,previous,amounts))
    return tuple(classes[z] for z in score)


def prepare(e):
    need(type(e) is int and e in (0,1))
    data = pinned("sunk_offer.json")["gross"]
    prior = pinned("available_offer.json")
    need(len(data)==7 and list(data)==prior["order"])
    row, = [p for p in prior["records"] if p["mode"]=="useful" and
            p["denominator"]==1 and p["cost"]==e]
    r = F(row["rate"])
    need(r==(F(1,2) if e else F(3,5)) and row["minimum"]==1)
    table = {(d,k):tuple(x) for d,k,x in row["pay"]}
    w = [rights(p,e) for p in data.values()]
    target = [tuple(table[d,k] for k in data) for d in STATES]
    total = [tuple(sum(x) for x in q) for q in target]
    options = []
    for d in STATES:
        need(total[d]==tuple(t[d][15] for t in w))
        menu = []
        for g in networks():
            if suppliers(g)&~d:
                continue
            scores = tuple(realized(p,g,d,e) for p in data.values())
            floors = minimum(target[d],scores)
            cost = max(sum(v)-z for v,z in zip(floors,scores,strict=True))
            menu.append(Option(g,scores,floors,cost))
        options.append(menu)
    need(sum(map(len,options))==605)
    return list(data),target,total,options,r


def edges():
    for d in STATES:
        for i,b in enumerate(BITS):
            if b&d:
                yield d,d^b,i


def worst(x,y,i):
    # Least difference over every coalition containing withdrawing member i.
    return sum(u-v for j,(u,v) in enumerate(zip(x,y,strict=True)) if j==i or u<v)


def compatible(large,small,index,limits):
    return all(worst(x,y,index)>=limit for x,y,limit in
               zip(large,small,limits,strict=True))


def relation(menus,total,alpha):
    # Identical floors behave identically on every edge. Keep the cheapest.
    reduced = []
    for row in menus:
        options = {}
        for a in sorted(row,key=lambda s:(s.cost,s.g)):
            options.setdefault(a.floors,a)
        reduced.append(list(options.values()))
    allowed = {}
    for d,c,i in edges():
        demand = [ceil(alpha*(u-v)) for u,v in zip(total[d],total[c],strict=True)]
        support = [0]*len(reduced[d])
        reverse = [0]*len(reduced[c])
        for j,a in enumerate(reduced[d]):
            for k,b in enumerate(reduced[c]):
                if compatible(a.floors,b.floors,i,demand):
                    support[j] |= 1<<k
                    reverse[k] |= 1<<j
        allowed[d,c],allowed[c,d] = support,reverse
    return reduced,allowed


def bits(v):
    while v:
        b = v&-v
        yield b.bit_length()-1
        v -= b


def solve(reduced,allowed,limit):
    initial = [sum(1<<j for j,a in enumerate(row) if a.cost<=limit) for row in reduced]
    stats = [0,0]
    def visit(state):
        stats[0] += 1
        q = deque(allowed)
        while q:
            d,t = q.popleft()
            keep = sum(1<<j for j in bits(state[d]) if allowed[d,t][j]&state[t])
            if not keep:
                return None
            if keep!=state[d]:
                stats[1] += (state[d]^keep).bit_count()
                state[d] = keep
                q.extend((d^b,d) for b in BITS if d^b!=t)
        free = [(v.bit_count(),d) for d,v in enumerate(state) if v.bit_count()>1]
        if not free:
            return [reduced[d][v.bit_length()-1] for d,v in enumerate(state)]
        _,d = min(free)
        for j in bits(state[d]):
            branch = state.copy()
            branch[d] = 1<<j
            result = visit(branch)
            if result:
                return result
        return None
    return visit(initial),stats


def search(menus,total,alpha):
    m,a = relation(menus,total,alpha)
    values = sorted({v.cost for row in m for v in row})
    lo,hi = -1,len(values)
    probes = []
    candidate = None
    while hi-lo>1:
        mid = (lo+hi)//2
        result,stats = solve(m,a,values[mid])
        probes.append([values[mid],result is not None,*stats])
        if result:
            candidate = result
            hi = mid
        else:
            lo = mid
    return dict(rate=str(alpha),reduced=list(map(len,m)),probes=probes,
                feasible=candidate is not None,
                reserve=None if not candidate else max(v.cost for v in candidate),
                graphs=None if not candidate else [v.g for v in candidate])


def assess(e):
    names,raw,total,menus,rate = prepare(e)
    lower = [min(v.cost for v in row) for row in menus]
    return dict(cost=e,order=names,lower=lower,
                unconstrained=[min(row,key=lambda v:(v.cost,v.g)).g for row in menus],
                weak=search(menus,total,F()),full=search(menus,total,rate))


if __name__=="__main__":
    print(json.dumps([assess(e) for e in (0,1)],sort_keys=True,separators=(",",":")))
