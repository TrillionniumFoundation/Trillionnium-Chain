"""Independent bounded-depth feasibility check from buyer-generated graphs.

Each hypothesis is a (task, remaining faults) pair. Test each integer budget
by boolean search, independent of the solver's min-max recursion and winners.
"""
from functools import cache
from itertools import product
import json

from label_check import catalog, PARTITIONS
from payout_check import ALL, BITS, PANELS, get, need
from sequential_check import price

MASKS = range(1,128)
POINTS = {"none":[], "bit":[7], "five":[3,5,7,13], "exact":list(range(1,24))}
MODES = ("reliable","erased","changed")


@cache
def graph(f,d):
    menus,w,x,tables = catalog(f-1)
    graphs = menus[d]
    steps = {}
    ends = {}
    reach = {}
    # A graph is a node, an extension fills exactly one unused buyer.
    for g in sorted(graphs,key=lambda y:-sum(m!=b for b,m in zip(BITS,y,strict=True))):
        z = graphs[g][0]
        ends[g] = {t:(v,x[d][t]) for t,v in enumerate(z) if v==w[d][t][15]}
        live = set(ends[g])
        steps[g] = []
        for i,b in enumerate(BITS):
            if b!=g[i]:
                continue
            for m in range(1,15):
                h = g[:i]+(m,)+g[i+1:]
                if h==g or h not in graphs:
                    continue
                vals = {t:price(tables[t],i,m,f) for t in reach[h]}
                ok = {t:v for t,v in vals.items() if v>0}
                live.update(ok)
                if ok:
                    steps[g].append((h,ok))
        reach[g] = live
    return steps,ends


def limit(f,d,cuts,mode):
    steps,ends = graph(f,d)
    signals = {z:sum(z>c for c in cuts) for z in range(1,25)}
    symbols = range(len(cuts)+1)

    @cache
    def yes(g,pop,credit):
        book = {}
        end = ends[g]
        for t,left in pop:
            if t not in end:
                break
            v,x = end[t]
            if book.setdefault(v,x)!=x:
                break
        else:
            return True
        for child,val in steps[g]:
            if any(t not in val for t,left in pop):
                continue
            for cost in range(1+int(credit>0)):
                reports = {}
                for t,left in pop:
                    right = signals[val[t]]
                    reports.setdefault(right,set()).add((t,left))
                    if not cost and left:
                        if mode=="erased":
                            reports.setdefault(-1,set()).add((t,0))
                        elif mode=="changed":
                            for bad in symbols:
                                if bad!=right:
                                    reports.setdefault(bad,set()).add((t,0))
                # Identical posterior sets need only one decision.
                sets = {tuple(sorted(p)) for p in reports.values()}
                if all(yes(child,p,credit-cost) for p in sorted(sets,key=lambda q:-len(q))):
                    return True
        return False

    result = {}
    for m in MASKS:
        pop = tuple((t,int(mode!="reliable")) for t in PANELS if m>>t&1)
        bits = [yes(BITS,pop,b) for b in range(5)]
        need(bits==sorted(bits))
        result[m] = bits.count(False)
    yes.cache_clear()
    return result


@cache
def optimal(allowed):
    rows = [g for g in PARTITIONS if all(v in allowed for v in g)]
    n = min(map(len,rows))
    best = [g for g in rows if len(g)==n]
    return [n,len(best),list(min(best))]


def verify(data):
    need(data["schema"]=="ordered-signal-fault-1" and data["cuts"]==POINTS)
    need(data["cost_impossible"]==5 and not data["settlement"] and not data["external_evidence"])
    need(data["rows"].keys()==POINTS.keys())
    cases = checks = plans = 0
    for key,cuts in POINTS.items():
        ref = data["rows"][key]
        need(set(ref)==set(MODES))
        for mode in MODES:
            need(len(ref[mode])==16)
            for d in ALL:
                costs = {str(f):limit(f,d,cuts,mode) for f in [1,2]}
                cases += 2*5*127
                costs["12"] = {m:max(costs["1"][m],costs["2"][m]) for m in MASKS}
                need(ref[mode][d].keys()==costs.keys())
                for fees,v in costs.items():
                    record = ref[mode][d][fees]
                    need(record["cost"]=="".join(str(v[m]) for m in MASKS))
                    checks += len(v)
                    need(len(record["labels"])==5)
                    for b in range(5):
                        actual = optimal(frozenset(m for m in MASKS if v[m]<=b))
                        need(record["labels"][b]==actual)
                        plans += 1
    return dict(budget_decisions=cases,mask_costs=checks,partitions_per_case=877,
                partition_results=plans,matched=True,external=False)


if __name__=="__main__":
    print(json.dumps(verify(get("robust_feedback.json")),sort_keys=True,separators=(",",":")))
