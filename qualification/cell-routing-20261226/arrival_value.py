"""Replay the frozen prior-data policy and put exact byte prices on irreversible offers."""
from functools import lru_cache
from fractions import Fraction as F
from hashlib import sha256
from itertools import permutations
from math import factorial
from pathlib import Path
import json
import sys

from replay import check

COMMIT = "818fbf16f3a04b2167163430de28b1090fbd8f6d"
INPUT = {
    "arrival":"984425ad626a46363d7f8a2f8e0910e43cd4359fb47943ebdc93250199512adf",
    "field_wire":"6ead7513070a81339b346ebdc472b24f770593714bf68ab0ec742830526ad1d3",
    "field_receipts":"2714c7f62502160b4d10543aefa3529aa804f288c111f50ba0181abed88f6ff2",
    "field_parts":"691e170f0ec6347f078671fc879aa7734707ae13993ecba7e73563d7c5fa4084"}
ORDERS = list(permutations(range(4)))
RULES = ("expect","guard","greedy","fixed","all","reselect")
METRICS = ("requests","exact","perfect","given","seen","unseen","bytes")


def read(root,k):
    with (root/(k+".json")).open("rb") as f:
        data = f.read(65537)
    check(len(data)<=65536 and sha256(data).hexdigest()==INPUT[k],"public summary")
    return json.loads(data)


def reconcile(a,wire,receipts,parts):
    check(len(receipts)==len(parts["parts"])==4,"roster")
    sizes = []
    for i,(rec,p) in enumerate(zip(receipts,parts["parts"],strict=True)):
        check(p["rank"]==rec["rank"]==i and p["raw"]==rec["source"],"source")
        runs = rec["program"]["runs"]
        check(len(runs)==2 and runs[0]["digest"]==runs[1]["digest"],"repeat")
        for j,r in enumerate(runs):
            check(r["report"][:3]==[p["fields"],p["values"],4036-int(i>=2)] and
                  12*r["report"][3]==r["size"]==sum(c["size"] for c in rec["chunks"][j]),"body")
        sizes.append(runs[0]["size"])
    check(2*sum(sizes)==wire["traffic"]["binary"] and
          sum(z["values"] for z in parts["parts"])==2426347,"wire mass")
    dev = [a["observations"][str(i)] for i in range(16)]
    test = [wire["rows"][str(i)] for i in range(16)]
    for m,(v,z) in enumerate(zip(dev,test,strict=True)):
        check(v["bytes"]==sum(s for i,s in enumerate(sizes) if m>>i&1),"ingress")
        check(all(type(n) is int and n>=0 for n in [v["requests"],v["perfect"],z["exact"],z["perfect"],
                                                   z["given"],z["seen"],z["unseen"]]),"counts")
        check(v["perfect"]<=v["requests"]<=7666 and v["perfect"]<=2482 and
              z["perfect"]<=z["exact"]==z["seen"]+z["unseen"]<=min(z["given"],9214) and
              z["perfect"]<=839 and z["given"]<=13239,"panels")
    order_log = wire["movements"]["orders"]
    check(len(order_log)==24 and wire["movements"]["columns"]==["exact","perfect","invalid"],"orders")
    for item,seq in zip(order_log,ORDERS,strict=True):
        check(tuple(item["order"])==seq and len(item["delta"])==4,"order")
        h = 0
        for i,t in zip(seq,item["delta"],strict=True):
            n = h+2**i
            check([test[n][k]-test[h][k] for k in wire["movements"]["columns"]]==t,"arrival effect")
            h = n
    scores = dict(requests=[r["requests"] for r in dev],bytes=[r["bytes"] for r in dev])
    for k in METRICS[1:-1]:
        scores[k] = [r[k] for r in test]
    return scores


def solve(quality,cost,guard=False,price=F()):
    """Values in per-order fractions. The second coordinate is negative additional bytes."""
    decisions = {}
    @lru_cache(None)
    def value(remaining,owned):
        if not remaining:
            return F(),F()
        vals = []
        for i in range(4):
            bit = 1<<i
            if not bit&remaining:
                continue
            def option(m):
                future,neg = value(remaining-bit,m)
                extra = cost[m]-cost[owned]
                return future+quality[m]-price*extra,neg-extra
            reject,accept = option(owned),option(owned+bit)
            decisions[15-remaining,owned,i] = owned+bit if accept>reject else owned
            vals.append(max(reject,accept))
        if guard:
            return min(vals)
        return tuple(sum(z)/len(z) for z in zip(*vals))
    top = value(15,0)
    values = {}
    for s in range(16):
        scale = 1 if guard else factorial(4-s.bit_count())
        for m in range(16):
            if m&s==m:
                values[s,m] = tuple(z*scale for z in value(15-s,m))
    check(len(values)==81 and len(decisions)==108,"states")
    return top,decisions,values


def traces(quality,cost,prior=None):
    tables = {}
    for name in ("expect","guard"):
        top,t,v = solve(quality,cost,name=="guard")
        tables[name] = t
        if prior:
            saved = prior["dp"][name]
            check([[*key,*v[key]] for key in sorted(v)]==saved["values"] and
                  [[*key,t[key]] for key in sorted(t)]==saved["choices"] and
                  list(v[0,0])==saved["initial"],"decision states")
    def best(s):
        return max((m for m in range(16) if m&s==m),key=lambda m:(quality[m],-cost[m],-m))
    fixed = best(15)
    if prior:
        check(prior["fixed"]==fixed,"fixed")
    paths = {}
    for name in RULES:
        cases = []
        for seq in ORDERS:
            s,m = 0,0
            steps = []
            for i in seq:
                new = s|1<<i
                add = m|1<<i
                m = {"expect":lambda:tables["expect"][s,m,i],
                     "guard":lambda:tables["guard"][s,m,i],
                     "fixed":lambda:new&fixed,
                     "greedy":lambda:add if quality[add]>quality[m] else m,
                     "reselect":lambda:best(new),"all":lambda:new}[name]()
                steps.append(m)
                s = new
            cases.append(steps)
        paths[name] = cases
    if prior:
        check(paths==prior["visits"],"upstream policy")
    return paths


def frontier(points):
    """Keep the upper concave hull of positive-price winners. Each point is (bytes, requests)."""
    top = {}
    for b,r in points:
        top[b] = max(top.get(b,r),r)
    out = []
    for b,r in sorted(top.items()):
        if out and r<=out[-1][1]:
            continue
        while len(out)>1:
            x,y = out[-2]
            u,v = out[-1]
            if (v-y)*(b-u)>(r-v)*(u-x):
                break
            out.pop()
        out.append((b,r))
    return out


def capacity(quality,cost):
    @lru_cache(None)
    def points(s,m):
        if s==15:
            return [(0,0)]
        alts = [(0,0)]
        n = factorial(3-s.bit_count())
        for i in range(4):
            bit = 1<<i
            if bit&s:
                continue
            offer = frontier((b+n*(cost[k]-cost[m]),r+n*quality[k]) for k in (m,m+bit)
                             for b,r in points(s+bit,k))
            alts = frontier((b+t,r+q) for b,r in alts for t,q in offer)
        return alts
    return points(0,0)


def intervals(score,cost):
    points = capacity(score,cost)
    cuts = [F(y-v,x-u) for (u,v),(x,y) in zip(points,points[1:])]
    check(all(a>b>0 for a,b in zip(cuts,cuts[1:])),"strict frontier")
    result = []
    for i,(x,y) in enumerate(points):
        lo = cuts[i] if i<len(cuts) else F()
        hi = cuts[i-1] if i else None
        sample = lo+1 if not i else (lo+hi)/2
        for q in (lo,sample):
            vals = solve(score,cost,price=q)[0]
            check((vals[0]*24,vals[1]*24)==(y-q*x,-x),"recursive hull check")
        result.append(dict(bytes24=x,requests24=y,low=str(lo),high=None if hi is None else str(hi)))
    return result


def assess(seq,observed):
    # "reselect" can use any prefix member. Account for the entire received roster in that arm.
    out = {}
    for rule,paths in seq.items():
        data = {}
        for k,v in observed.items():
            def price(p):
                if k=="bytes":
                    return v[15] if rule=="reselect" else v[p[-1]]
                return sum(v[m] for m in p)
            z = [price(p) for p in paths]
            data[k] = dict(total=sum(z),minimum=min(z),maximum=max(z),mean=str(F(sum(z),len(z))),orders=z)
        out[rule] = data
    return out


def report(root):
    prior,wire,receipts,parts = (read(root,k) for k in INPUT)
    scores = reconcile(prior,wire,receipts,parts)
    cost = scores["bytes"]
    frozen = traces(scores["requests"],cost,prior)
    outcomes = assess(frozen,scores)
    ref = outcomes["expect"]
    differences = {}
    for name in RULES:
        delta = {}
        for k in METRICS:
            z = [a-b for a,b in zip(ref[k]["orders"],outcomes[name][k]["orders"],strict=True)]
            delta[k] = dict(total=sum(z),negative=sum(x<0 for x in z),zero=z.count(0),positive=sum(x>0 for x in z))
        differences[name] = delta
    oracle = {}
    for k in ("exact","perfect","given"):
        paths = traces(scores[k],cost)
        t = assess(paths,scores)
        oracle[k] = {m:t[m][k]["total"] for m in ("expect","guard","reselect")}
        oracle[k]["loss24"] = t["expect"][k]["total"]-ref[k]["total"]
        check(oracle[k]["loss24"]>=0 and t["reselect"][k]["total"]>=t["expect"][k]["total"],"ceiling")
    return dict(commit=COMMIT,pins=INPUT,outcomes=outcomes,expect_minus=differences,oracle=oracle,
                price={k:intervals(scores[k],cost) for k in ("requests","exact","perfect")})


if __name__=="__main__":
    print(json.dumps(report(Path(sys.argv[1])),separators=(",",":"),sort_keys=True))
