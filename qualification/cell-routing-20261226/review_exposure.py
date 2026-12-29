"""Minimize the set of task types that may ever require one paid review."""
from bisect import bisect_left
from functools import cache
from itertools import product
import json

from feedback import minimal,setup
from payout_floor import BITS,STATES,need
from priced_review import SIGNALS
from robust_feedback import MASKS,SCHEMES,replies
from sequential_label import members,net
from task_label import GROUPS

PRICES = range(5)


def reduce_roots(roots):
    return {mask:roots[mask] for mask in minimal(roots)}


def join(left,right):
    # The two contingencies can choose policies independently. Exposure is
    # the union of all tasks that can pay on either branch, not a sum.
    out = {}
    for a,x in left.items():
        for b,y in right.items():
            out.setdefault(a|b,x+[y])
    return reduce_roots(out)


def trees(f,d,signal,p):
    need(f in (1,2) and d in STATES and signal in SIGNALS and p in PRICES)
    cuts = SCHEMES[signal]
    _,pay,value,menu,_ = setup(f)
    goals = [tuple(o.g for o in menu[d] if o.scores[t]==value[d][t] and
                   all(m==b or net(t,i,m,f)>0
                       for i,(m,b) in enumerate(zip(o.g,BITS,strict=True))))
             for t in range(7)]

    @cache
    def actions(t,g):
        return {(i,m) for w in goals[t] if all(a in (b,c) for a,b,c in zip(g,BITS,w,strict=True))
                for i,m in enumerate(w) if m!=g[i]}

    @cache
    def visit(g,cold,spent,credit):
        active = cold|spent
        ids = members(active)
        decoder = {}
        if all(g in goals[t] and decoder.setdefault(value[d][t],pay[d][t])==pay[d][t]
               for t in ids):
            return {0:dict(pay=sorted(decoder.items()))}
        out = {}
        for i,m in sorted(set.intersection(*(actions(t,g) for t in ids))):
            h = g[:i]+(m,)+g[i+1:]
            truth = [0]*(len(cuts)+1)
            limit = 25
            for t in ids:
                z = net(t,i,m,f)
                need(0<z<=24)
                limit = min(limit,z)
                truth[bisect_left(cuts,z)] |= 1<<t
            # No remaining possible errors means no benefit to charging.
            for ask in range(1+int(bool(cold and credit and p<limit))):
                partial = {active if ask else 0:[]}
                for symbol,a,b in replies(cold,spent,truth,"changed",ask):
                    children = visit(h,a,b,credit-ask)
                    partial = join(partial,{k:(symbol,v) for k,v in children.items()})
                    if not partial:
                        break
                for k,v in partial.items():
                    out.setdefault(k,dict(buy=(i,m),verify=ask,branches=v))
                if 0 in out:
                    return {0:out[0]}
        return reduce_roots(out)

    roots = {m:visit(BITS,m,0,1) for m in MASKS}
    actions.cache_clear()
    visit.cache_clear()
    return roots


def plans(left,right):
    both = {m:join({a:[a] for a in left[m]},{b:b for b in right[m]}) for m in MASKS}
    exact = [{} for _ in range(8)]
    for groups in GROUPS:
        if not all(both[m] for m in groups):
            continue
        for picks in product(*(both[m] for m in groups)):
            mask = sum(picks)
            exact[len(groups)].setdefault(mask,[(g,*both[g][x]) for g,x in zip(groups,picks,strict=True)])
    frontier = {}
    rows = []
    for k in range(1,8):
        for m,path in exact[k].items():
            frontier.setdefault(m,path)
        frontier = reduce_roots(frontier)
        rows.append(frontier.copy())
    return rows


def brief(row):
    if not row:
        return [[],[]]
    key = min(row,key=lambda v:(v.bit_count(),v))
    return [sorted(row),row[key]]


def solve(d,signal,p):
    roots = [trees(f,d,signal,p) for f in (1,2)]
    return roots,plans(*roots)


def run():
    need(len(GROUPS)==877)
    records = {}
    for signal in SIGNALS:
        table = []
        for d in STATES:
            history = []
            for p in PRICES:
                _,front = solve(d,signal,p)
                values = [brief(row) for row in front]
                if not history or history[-1][1]!=values:
                    history.append([p,values])
            table.append(history)
        records[signal] = table
    return dict(schema="review-exposure-1",prices=list(PRICES),signals=SIGNALS,
             data=records,settlement=False,external=False)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
