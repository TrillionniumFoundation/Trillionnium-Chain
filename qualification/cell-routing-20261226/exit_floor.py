"""Conditional retention payments with reconfiguration and one departure. Offline only."""
from fractions import Fraction as F
from functools import cache
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

from coalition_data import body, guard
from local_market import B, solve

HERE = Path(__file__).resolve().parent
FILES = {
    "local_price.json": "57778dd60914fdc53ccaeba564b3c1a4b7393da70ffaac38a30427e91f5d253b",
    "arrival_fourth.json": "ee94c2dbe9730d95a71490f5ff53099b326be608f6886344d85dc35a9c8c5d33",
}
SCOPE = (15, 14, 13, 11, 7)


def masks(t):
    return [s for s in range(1, 16) if s & ~t == 0]


def dot(v, w):
    return sum(a*b for a,b in zip(v, w, strict=True))


@cache
def bases(t):
    # A row for each coalition. Only nonsingular basic balanced covers matter.
    guard(type(t) is int and 0 < t <= 15, "state")
    members = [b for b in B if b&t]
    n = len(members)
    answer = []
    for keys in combinations(masks(t), n):
        a = [[int(bool(b&m)) for b in members] for m in keys]
        z = solve(list(zip(*a)), [1]*n)
        if z is not None and min(z)>=0:
            guard(all(sum(q for m,q in zip(keys,z,strict=True) if m&b)==1 for b in members),
                  "unbalanced dual")
            answer.append((keys, a, z))
    return answer


def validate(w):
    guard(type(w) is list and len(w)==16 and w[0]==0 and all(w[i]==0 for i in B),
          "outside option")
    guard(all(type(x) is int and x>=0 for x in w), "bad value")
    guard(all(w[m] <= w[m|b] for m in range(16) for b in B), "free disposal")


def lines(w,t):
    # De-duplicate the same slope, keeping only its strongest necessary budget.
    envelope = {}
    for keys,_,z in bases(t):
        slope = sum((q for m,q in zip(keys,z,strict=True) if m in B), F(0))
        intercept = dot([w[m] for m in keys],z)
        if slope not in envelope or envelope[slope][0]<intercept:
            cover = [[m,str(q)] for m,q in zip(keys,z,strict=True) if q]
            envelope[slope] = (intercept, cover)
    return sorted((a,*val) for a,val in envelope.items())


def solution(w,t,floor,minimum):
    members = [b for b in B if b&t]
    rhs = {m:(floor if m in B else w[m]) for m in masks(t)}
    for keys, a, z in bases(t):
        h = [rhs[m] for m in keys]
        if dot(z,h) != minimum:
            continue
        x = solve(a,h)
        if all(sum(x[j] for j,b in enumerate(members) if b&m)>=v for m,v in rhs.items()):
            guard(sum(x)==minimum and min(x)>=floor, "primal")
            return [str(x[members.index(b)]) if b in members else None for b in B]
    raise ArithmeticError("no matching primal")


def examine(w,t):
    validate(w)
    pieces = lines(w,t)
    budget = F(w[t])
    def result(floor):
        minimum, cover = max(((a*floor+b, witness) for a,b,witness in pieces),key=lambda v:v[0])
        return dict(floor=str(floor), budget=str(minimum), gap=str(minimum-budget), dual=cover,
                    retained=solution(w,t,floor,minimum))
    zero = result(F(0))
    one = result(F(1))
    maximum = None
    if F(zero["gap"])==0:
        floor = min((budget-b)/a for a,b,_ in pieces if a)
        guard(floor>=0, "negative feasible guarantee")
        maximum = result(floor)
        guard(F(maximum["budget"])==budget, "budget saturation")
        maximum["obstruction"] = next(witness for a,b,witness in pieces if a>0 and a*floor+b==budget)
    return dict(value=w[t], at_zero=zero, at_one=one, maximum=maximum)


def panel(w):
    rows = {str(t):examine(w,t) for t in SCOPE}
    limits = [r["maximum"] for r in rows.values()]
    robust = None if None in limits else str(min(F(x["floor"]) for x in limits))
    return dict(states=rows, conditional_floor=robust,
                worst_zero=max((r["at_zero"]["gap"] for r in rows.values()),key=F),
                worst_one=max((r["at_one"]["gap"] for r in rows.values()),key=F))


def inputs():
    raw = {}
    for name,pin in FILES.items():
        data = (HERE/name).read_bytes()
        guard(sha256(data).hexdigest()==pin,"frozen panel")
        raw[name] = json.loads(data)
    market = raw["local_price.json"]["prices"]
    data = {"dev":market["development"]}
    for part,rows in dict(**market["tests"], fourth=raw["arrival_fourth.json"]["fixed"]).items():
        for view,row in rows.items():
            data[part+"_"+view] = row
    return data


def run():
    results = {}
    for name,row in inputs().items():
        w = row["worth"]
        guard(row["optimum"]==w[15], "grand optimum")
        out = panel(w)
        selected = row.get("cases",row.get("best"))
        guard(len(selected)==6 and all(sum(r["owners"])==r["net"] for r in selected),
              "development menus")
        out["fixed_graphs"] = [r["net"] for r in selected]
        out["deficit_at_zero"] = [str(F(out["states"]["15"]["at_zero"]["budget"])-r["net"])
                                  for r in selected]
        results[name] = out
    return dict(input_sha256=FILES, panels=results)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run())+b"\n")
