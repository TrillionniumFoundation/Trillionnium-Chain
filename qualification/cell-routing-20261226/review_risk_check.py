"""Rebuild proposal risks by enumeration of count laws and wrong-answer assignments."""
from fractions import Fraction as F
from functools import cache
from itertools import combinations, combinations_with_replacement, product
from math import comb, lcm
import json
from pathlib import Path

from available_check import ROOT,integer,original,verify
from information_check import table
from signal_check import search,q
from sunk_check import need,graph


def solve(rows):
    a = [list(map(F,r)) for r in rows]
    for col in range(len(a)):
        j = next((r for r in range(col,len(a)) if a[r][col]),None)
        if j is None:
            return
        a[col],a[j] = a[j],a[col]
        pivot = a[col][col]
        a[col] = [x/pivot for x in a[col]]
        for i in range(len(a)):
            if i==col:
                continue
            v = a[i][col]
            a[i] = [x-v*z for x,z in zip(a[i],a[col],strict=True)]
    return tuple(r[-1] for r in a)


@cache
def laws(n,model):
    # A law of K errors is a vertex if enough moment constraints
    # are tight on its positive support. Each is realized by uniform subsets.
    if model=="product":
        return (tuple(F(comb(n,k)*9**(n-k),10**n) for k in range(n+1)),)
    need(model in ("marginal","pair"))
    constraints = [([k for k in range(n+1)],F(n,10))]
    if model=="pair":
        constraints.append(([comb(k,2) for k in range(n+1)],F(comb(n,2),100)))
    result = set()
    for rank in range(1,len(constraints)+2):
        for support in combinations(range(n+1),rank):
            for active in combinations(constraints,rank-1):
                matrix = [[1]*(rank+1)]
                for coefficients,rhs in active:
                    matrix.append([coefficients[k] for k in support]+[rhs])
                p = solve(matrix)
                if not p or min(p)<=0:
                    continue
                v = [F(0)]*(n+1)
                for j,a in zip(support,p,strict=True):
                    v[j] = a
                if all(sum(a*b for a,b in zip(v,row,strict=True))<=rhs for row,rhs in constraints):
                    need(sum(v)==1)
                    result.add(tuple(v))
    need(result)
    return tuple(sorted(result))


@cache
def possibilities(n,t,m,k):
    events = set()
    for votes in combinations_with_replacement(range(1,m),k):
        counts = [n-k]+[votes.count(i) for i in range(1,m)]
        winners = [j for j,c in enumerate(counts) if c>=t]
        need(len(winners)<=1)
        events.add("hold" if not winners else "correct" if winners==[0] else "wrong")
    return events


@cache
def bounds(n,t,m,model):
    events = [possibilities(n,t,m,k) for k in range(n+1)]
    return tuple(max(sum((p for p,z in zip(v,events,strict=True) if z&goal),F())
                     for v in laws(n,model)) for goal in
                 ({"wrong"},{"hold"},{"hold","wrong"}))


def best(m,model,limit):
    if m==1:
        return (F(),F(),F(),0,0,F())
    candidates = [(F(32),F(0),F(1),0,0,F(1))]
    for n in (1,3,5,7,9):
        for t in range(n//2+1,n+1):
            wrong,hold,failed = bounds(n,t,m,model)
            if wrong<=limit:
                candidates.append((n+32*hold,wrong,failed,n,t,hold))
    return min(candidates)


def outcomes(legal):
    price_rows = [{} for _ in range(16)]
    missing = {}
    for (d,g),(scores,deficit,pay) in legal.items():
        same = [[k for k,s in enumerate(scores) if s==z] for z in scores]
        distinct = [len({pay[j] for j in ids}) for ids in same]
        if max(distinct)>4:
            continue
        price_rows[d][g] = tuple(zip(deficit,distinct,strict=True))
        # Positive part expressed using absolute and signed differences.
        def lost(x,y):
            return (sum(abs(a-b) for a,b in zip(x,y,strict=True))+sum(x)-sum(y))//2
        missing[d,g] = max((lost(pay[i],pay[j]),i,pay[j]) for i,ids in enumerate(same) for j in ids)
    need(all(price_rows))
    return price_rows,missing


def inspect(report,legal,cost,panel_order):
    need(integer(report["cost"]) and report["cost"]==cost and report["order"]==panel_order)
    menu,losses = outcomes(legal)
    seen = set()
    for d,g,v,j,other in report["losses"]:
        key = d,graph(g)
        need(all(integer(x) for x in (d,v,j,*other)) and key in losses and key not in seen)
        need((v,j,tuple(other))==losses[key])
        seen.add(key)
    need(seen==set(losses))
    entries = {}
    indices = {}
    labels = ("marginal","pair","product")
    risks = ("0","1/100","1/50","1/20","1/10")
    for r,(model,cap) in zip(report["cases"],product(labels,risks),strict=True):
        need((r["model"],r["limit"])==(model,cap))
        options = []
        for m,opt in enumerate(r["options"],1):
            need(integer(opt["n"]) and integer(opt["t"]))
            actual = (q(opt["fee"]),q(opt["wrong"]),q(opt["no_correct_vote"]),
                      opt["n"],opt["t"],q(opt["escalate"]))
            need(actual==best(m,model,q(cap)))
            options.append(actual[0])
        need(len(options)==4 and integer(r["game"]))
        idx = r["game"]
        need(indices.setdefault(tuple(options),idx)==idx)
        need(entries.setdefault(idx,tuple(options))==tuple(options))
    need(set(entries)==set(range(len(report["games"]))))
    reference = json.loads((ROOT/f"query_price_{cost}.json").read_bytes())
    exact = next(row["optimum"]["value"] for row in reference["cases"] if row["fee"]==32)
    results = []
    for j,condition in enumerate(report["games"]):
        fees = entries[j]
        factor = lcm(*(f.denominator for f in fees))
        need(integer(condition["scale"]) and condition["scale"]==factor)
        need(fees==tuple(map(q,condition["prices"])))
        tables = [{g:tuple(int((gap+fees[m-1])*factor) for gap,m in rows)
                   for g,rows in state.items()} for state in menu]
        proof = condition["proof"]
        need(len(proof["records"])==16 and len(proof["cuts"])==63)
        got = search(tables,proof)/factor
        need(got==q(condition["target"]))
        if fees==(0,32,32,32):
            need(got==q(exact))
        results.append(str(got))
    damage = max(v[0] for v in losses.values())
    return dict(cost=cost,graphs=len(losses),nonzero=sum(u[0]>0 for u in losses.values()),
                largest=damage,targets=results,states=len(entries)*16,cuts=len(entries)*63)


def main():
    root = Path(__file__).resolve().parent
    data = original()
    prior = json.loads((ROOT/"available_offer.json").read_bytes())
    deviations = verify(prior,data)
    totals = []
    for e in (0,1):
        path = root/f"review_risk_{e}.json"
        totals.append(inspect(json.loads(path.read_bytes()),table(data,prior,e),e,list(data)))
    return dict(results=totals,deviations=sum(deviations),bounds=bounds.cache_info().currsize,
                release=False)


if __name__=="__main__":
    print(json.dumps(main(),sort_keys=True,separators=(",",":")))
