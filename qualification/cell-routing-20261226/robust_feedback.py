"""Minimax count of trusted observations under one possible bad symbol.

Every payoff and transfer is from an existing offline table. Nothing is paid.
"""
from bisect import bisect_left
from functools import cache
import json

from feedback import setup
from payout_floor import BITS, STATES, need
from sequential_label import members, net, FEES
from task_label import GROUPS


SCHEMES = {"none":(), "bit":(7,), "five":(3,5,7,13), "exact":tuple(range(1,24))}
MODES = ("reliable", "erased", "changed")
INF = 5
BUDGET = range(INF)
MASKS = range(1,128)


def replies(cold,spent,truth,mode,verify):
    """Yield every reachable report, incl. symbols not predicted by any task."""
    need(mode in MODES and not (cold & spent) and (cold | spent)>0)
    if mode=="erased" and cold and not verify:
        yield -1,0,cold
    for symbol,mask in enumerate(truth):
        a,b = cold & mask,spent & mask
        if mode=="changed" and not verify:
            b |= cold & ~mask
        if a|b:
            yield symbol,a,b


def table(f,d,scheme,mode):
    cuts = SCHEMES[scheme]
    _,pay,total,menu,_ = setup(f)
    targets = [tuple(o.g for o in menu[d] if o.scores[j]==total[d][j]
                     and all(b==m or net(j,i,m,f)>0
                             for i,(b,m) in enumerate(zip(BITS,o.g,strict=True))))
               for j in range(7)]

    @cache
    def moves(t,g):
        return {(i,m) for w in targets[t]
                if all(a in (b,c) for a,b,c in zip(g,BITS,w,strict=True))
                for i,m in enumerate(w) if g[i]!=m}

    @cache
    def choose(cold,spent,g):
        ids = members(cold|spent)
        final = {}
        if all(g in targets[t] and final.setdefault(total[d][t],pay[d][t])==pay[d][t]
               for t in ids):
            return 0,dict(pay=sorted(final.items()))
        best = INF,None
        options = set.intersection(*(moves(t,g) for t in ids))
        for i,m in sorted(options):
            updated = g[:i]+(m,)+g[i+1:]
            truth = [0]*(len(cuts)+1)
            for t in ids:
                a = net(t,i,m,f)
                need(0<a<=24)
                truth[bisect_left(cuts,a)] |= 1<<t
            for ask in range(1+int(bool(cold) and mode!="reliable")):
                if ask>=best[0]:
                    continue
                children,peak = [],0
                for s,a,b in replies(cold,spent,truth,mode,ask):
                    cost,node = choose(a,b,updated)
                    peak = max(peak,cost)
                    if ask+peak>=best[0]:
                        break
                    children.append((s,node))
                else:
                    need(children)
                    best = ask+peak,dict(buy=(i,m),verify=ask,branches=children)
                    if not best[0]:
                        return best
        return best

    output = {m:choose(m,0,BITS) for m in MASKS}
    choose.cache_clear()
    moves.cache_clear()
    return output


def select(allowed):
    first,count = None,0
    for row in GROUPS:
        if first and len(row)>len(first):
            break
        if all(g in allowed for g in row):
            if not first:
                first = row
            count += 1
    need(first and count>0)
    return [len(first),count,list(first)]


def evaluate(d,scheme,mode):
    cost = {f:{m:v[0] for m,v in table(f,d,scheme,mode).items()} for f in (1,2)}
    out = {}
    for fees in FEES:
        needmax = [max(cost[f][m] for f in fees) for m in MASKS]
        prior = {}
        for b in BUDGET:
            eligible = frozenset(m for m in MASKS if needmax[m-1]<=b)
            if eligible not in prior:
                prior[eligible] = select(eligible)
        results = [prior[frozenset(m for m in MASKS if needmax[m-1]<=b)] for b in BUDGET]
        out["".join(map(str,fees))] = dict(cost="".join(map(str,needmax)),labels=results)
    return out


def run():
    data = {s:{mode:[evaluate(d,s,mode) for d in STATES] for mode in MODES}
            for s in SCHEMES}
    for s,record in data.items():
        for d in STATES:
            for fees,ref in record["reliable"][d].items():
                for mode in MODES:
                    target = record[mode][d][fees]["labels"]
                    need(target[-1]==ref["labels"][0])
                    if s=="none":
                        need(target==ref["labels"])
    return dict(schema="ordered-signal-fault-1",cuts=SCHEMES,rows=data,
                cost_impossible=INF,settlement=False,external_evidence=False)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
