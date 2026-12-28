"""Minimum reserve for the best expected dispatch, and cost at the minimum reserve."""
from fractions import Fraction as F
import json
import sys

from information_offer import ROOT, original, verify, prepare
from noisy_signal import need, solve
from query_price import vectors, costs, peak, FEES
from signal_budget import EPS


def evaluate(tables, cap, initial, cache):
    menu = [{g: row for g,row in state.items() if max(row)<=cap} for state in tables]
    need(all(menu))
    # One adverse supply suffices to eliminate a classifier. Try its previous
    # bottleneck first. Reuse a solve only if every available graph is unchanged.
    keys = [tuple(m) for m in menu]
    best = None
    cuts = {}
    order = [initial["mask"], *(m for m in range(1,127,2) if m!=initial["mask"])]
    for mask in order:
        witness = initial["cuts"][(mask-1)//2][1]
        values = [None]*16
        worst = None
        for d in (witness, *(z for z in range(16) if z != witness)):
            key = (mask,d,keys[d])
            if key not in cache:
                cache[key] = solve(menu[d],EPS,mask)
            x = cache[key]
            values[d] = x
            v = F(x["value"])
            if worst is None or v>worst[0]:
                worst = v,d,x["dual"]
            if best is not None and worst[0]>=best[0]:
                break
        u,b,cert = worst
        cuts[mask] = [mask,b,str(u),cert]
        if best is None or best[0]>u:
            need(None not in values)
            best = u,mask,values
    return dict(mask=best[1],value=str(best[0]),records=best[2],
                cuts=[cuts[m] for m in sorted(cuts)])


def boundary(tables, initial):
    minimum = peak(tables)
    goal = F(initial["value"])
    limit = max(s["peak"] for s in initial["records"])
    levels = sorted({max(r) for state in tables for r in state.values()
                     if minimum<=max(r)<=limit})
    need(levels[0]==minimum and levels[-1]==limit)
    results,cache = {},{}
    def result(i):
        if i not in results:
            results[i] = evaluate(tables,levels[i],initial,cache)
            need(F(results[i]["value"])>=goal)
        return results[i]
    lo,hi = -1,len(levels)-1
    while hi-lo>1:
        mid = (lo+hi)//2
        if F(result(mid)["value"])==goal:
            hi = mid
        else:
            lo = mid
    # The last winning certificate uses the original unconstrained lower bound.
    win = result(hi)
    need(F(win["value"])==goal)
    first = result(0)
    out = dict(minimum=minimum,least=first,threshold=levels[hi],
               mask=win["mask"],plans=[r["plan"] for r in win["records"]])
    if lo>=0:
        lost = result(lo)
        need(F(lost["value"])>goal)
        out["strict"] = lost["cuts"]
    return out


def run(e):
    need(type(e) is int and e in (0,1))
    data = original()
    prior = json.loads((ROOT/"available_offer.json").read_bytes())
    verify(prior,data)
    gap,flag = vectors(*prepare(data,prior,e))
    book = json.loads((ROOT/f"query_price_{e}.json").read_bytes())
    records = []
    for item,t in zip(book["cases"][1:], FEES, strict=True):
        need(item["fee"]==t)
        r = boundary(costs(gap,flag,t),item["optimum"])
        print(e,t,r["minimum"],r["least"]["value"],r["threshold"],
              item["optimum"]["value"],file=sys.stderr,flush=True)
        records.append(dict(fee=t,**r))
    return dict(cost=e,cases=records)


if __name__=="__main__":
    print(json.dumps(run(int(sys.argv[1])),separators=(",",":"),sort_keys=True))
