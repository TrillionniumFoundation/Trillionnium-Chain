"""Verify integer reserves and score optimality, including all coalition deviations."""
from fractions import Fraction
from math import ceil
import json

from payout_check import ALL,BITS,PANELS,bounds,get,need,subtotal,validate

RULES = ("sum_nonnegative","sum_positive","buyer_nonnegative","buyer_positive","idle")
GROUPS = range(1,16)
# Unordered, disjoint, nonempty partitions of each group into two pieces.
SPLITS = {s:[(a,s^a) for a in GROUPS if (a&s)==a and a<(s^a)] for s in GROUPS}


def filter_graphs(data,e,rule):
    need(rule in RULES)
    raw = list(get("sunk_offer.json")["gross"].values())
    good = {BITS}
    for graph,(scores,_,_) in data[0][15].items():
        if graph==BITS:
            need(scores==(0,)*7)
            continue
        buyers = [i for i,k in enumerate(graph) if k!=BITS[i]]
        worst = []
        for z,table in zip(scores,raw,strict=True):
            net = [table[i][str(graph[i])]-(1+e)*(graph[i]^BITS[i]).bit_count()
                   for i in buyers]
            need(sum(net)==z)
            worst.append(min(net))
        if {"sum_nonnegative":min(scores)>=0,"sum_positive":min(scores)>0,
            "buyer_nonnegative":min(worst)>=0,"buyer_positive":min(worst)>0,
            "idle":False}[rule]:
            good.add(graph)
    return [{g:v for g,v in row.items() if g in good} for row in data[0]]


def propagate(menus,w,rate,reserve,pins=None):
    """Relax graph compatibility, keep guaranteed lower bounds on group payments.

    Each smaller availability set has already been processed. Every bound used
    below must hold under every feasible completion of the current pins.
    """
    pins = {} if pins is None else pins
    lower = []
    survivors = []
    minima = []
    for d,menu in enumerate(menus):
        candidates = {}
        for graph,(values,floors,_) in menu.items():
            if d in pins and pins[d]!=graph:
                continue
            rows = []
            for j in PANELS:
                row = [subtotal(floors[j],s) for s in ALL]
                for b in BITS:
                    if d&b:
                        q = d^b
                        gain = ceil(rate*(w[d][j][15]-w[q][j][15]))
                        for s in GROUPS:
                            if s&b:
                                row[s] = max(row[s],lower[q][j][s]+gain)
                rows.append(row)
            # A single public observation has one payment vector. Its coalition
            # bounds may use different latent panels and disjoint subgroups.
            for z in sorted(set(values)):
                same = [j for j in PANELS if values[j]==z]
                group = [max(rows[j][s] for j in same) for s in ALL]
                for s in GROUPS:
                    for a,b in SPLITS[s]:
                        group[s] = max(group[s],group[a]+group[b])
                for j in same:
                    rows[j] = group
            cost = max(rows[j][15]-values[j] for j in PANELS)
            candidates[graph] = cost,rows
        need(candidates)
        minima.append(min(c for c,_ in candidates.values()))
        kept = {g:r for g,(c,r) in candidates.items() if c<=reserve}
        if not kept:
            return dict(empty=d,minimum=minima)
        lower.append([[min(row[j][s] for row in kept.values()) for s in ALL] for j in PANELS])
        survivors.append(sorted([(sum(menu[g][0]),g) for g in kept],reverse=True))
    return dict(empty=None,minimum=minima,survivors=survivors)


def better(survivors,target):
    """Exhaust exactly the products scoring above the claimed optimum."""
    def visit(d,available,taken):
        if available<=target:
            return
        if d==16:
            yield taken
            return
        best = survivors[d][0][0]
        for score,graph in survivors[d]:
            if available-best+score<=target:
                break
            yield from visit(d+1,available-best+score,{**taken,d:graph})
    yield from visit(0,sum(v[0][0] for v in survivors),{})


def certify(data,e,rule,x):
    need(type(x["cost"]) is int and x["cost"]==e and x["rule"]==rule)
    rate = Fraction(1,2) if e else Fraction(3,5)
    ledger = validate(data,x,rate,True)
    need(ledger["violations"]==0 and ledger["net_signs"][0]==0)
    menus = filter_graphs(data,e,rule)
    w = data[1]
    budget = ledger["peak"]
    for d,g in enumerate(x["graphs"]):
        need(tuple(g) in menus[d])
    reject = propagate(menus,w,rate,budget-1)
    need(reject["empty"] is not None)
    keep = propagate(menus,w,rate,budget)["survivors"]
    exclusions = []
    for forced in better(keep,ledger["net_sum"]):
        block = propagate(menus,w,rate,budget,forced)
        need(block["empty"] is not None)
        exclusions.append([block["empty"],block["minimum"][-1]])
    stats = dict(rule=rule,cost=e,ledger=ledger,exclude_one_less=reject,
                 eligible_by_state=list(map(len,menus)),no_trade_only=sum(len(m)==1 for m in menus),
                 options_at_budget=list(map(len,keep)),higher_scores_rejected=exclusions,
                 maximum_before_recheck=sum(v[0][0] for v in keep),
                 maximum_before_payment=sum(max(sum(s) for s,_,_ in m.values()) for m in menus),
                 max_positive_before_payment=sum(max(sum(z>0 for z in s) for s,_,_ in m.values())
                                                 for m in menus),
                 peak_gap_to_oracle=max(min(max(w[d][j][15]-z for j,z in enumerate(v[0]))
                                              for v in m.values()) for d,m in enumerate(menus)),
                 active_sets=sum(tuple(v)!=BITS for v in x["graphs"]),
                 all_available=x["graphs"][-1],
                 transfer_gap=ledger["booked"]-ledger["net_sum"])
    need((stats["active_sets"]==0)==(stats["no_trade_only"]==16))
    need(stats["maximum_before_payment"]<ledger["original"] and stats["peak_gap_to_oracle"]>0)
    return stats


def main():
    items = get("safe_witnesses.json")
    need(len(items)==10)
    out = []
    for e in (0,1):
        data = bounds(e)
        for i,rule in enumerate(RULES):
            out.append(certify(data,e,rule,items[e*5+i]))
    return out


if __name__=="__main__":
    print(json.dumps(main(),sort_keys=True,separators=(",",":")))
