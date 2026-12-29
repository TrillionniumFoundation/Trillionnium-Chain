"""Maximise the strict review price ceiling at each worst-case budget.

An answer of 0 is impossible even at price zero. UNLIMITED stands for
infinity, never for an available score. The external service is hypothetical.
"""
from bisect import bisect_left
from functools import cache
import json

from feedback import setup
from payout_floor import BITS,STATES,need
from robust_feedback import BUDGET,MASKS,SCHEMES,replies,select
from sequential_label import members,net,FEES


UNLIMITED = 25
SIGNALS = ("bit","five","exact")
ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def table(f,d,signal):
    cuts = SCHEMES[signal]
    _,pay,total,menu,_ = setup(f)
    goals = []
    for t in range(7):
        need(sum(pay[d][t])==total[d][t])
        goals.append(tuple(o.g for o in menu[d] if o.scores[t]==total[d][t]
                     and all(b==m or net(t,i,m,f)>0
                             for i,(b,m) in enumerate(zip(BITS,o.g,strict=True)))))

    @cache
    def moves(t,g):
        return {(i,m) for w in goals[t]
                if all(a in (b,c) for a,b,c in zip(g,BITS,w,strict=True))
                for i,m in enumerate(w) if g[i]!=m}

    @cache
    def solve(g,clean,spent,budget):
        ids = members(clean|spent)
        book = {}
        if all(g in goals[t] and book.setdefault(total[d][t],pay[d][t])==pay[d][t]
               for t in ids):
            return UNLIMITED,dict(pay=sorted(book.items()))
        best = 0,None
        for i,m in sorted(set.intersection(*(moves(t,g) for t in ids))):
            h = g[:i]+(m,)+g[i+1:]
            truth = [0]*(len(cuts)+1)
            price = UNLIMITED
            for t in ids:
                z = net(t,i,m,f)
                need(0<z<UNLIMITED)
                truth[bisect_left(cuts,z)] |= 1<<t
                price = min(price,z)
            for ask in range(1+int(bool(clean and budget))):
                limit = price if ask else UNLIMITED
                if limit<=best[0]:
                    continue
                children = []
                for s,a,b in replies(clean,spent,truth,"changed",ask):
                    ceiling,tree = solve(h,a,b,budget-ask)
                    limit = min(limit,ceiling)
                    if limit<=best[0]:
                        break
                    children.append((s,tree))
                else:
                    need(children)
                    best = limit,dict(buy=(i,m),verify=ask,branches=children)
                    if limit==UNLIMITED:
                        return best
        return best

    rows = [[solve(BITS,m,0,b) for m in MASKS] for b in BUDGET]
    moves.cache_clear()
    solve.cache_clear()
    return rows


@cache
def optimum(eligible):
    return select(eligible)


def profiles(pair):
    changes = {}
    for fs in FEES:
        name = "".join(map(str,fs))
        arena = []
        for b in BUDGET:
            limits = [min(pair[f][b][m-1] for f in fs) for m in MASKS]
            # The feasible set is constant between consecutive finite ceilings.
            cuts = sorted(set([0]+[a for a in limits if a<UNLIMITED]))
            plan = []
            for point in cuts:
                eligible = frozenset(m for m in MASKS if limits[m-1]>point)
                best = optimum(eligible)
                if not plan or plan[-1][1:]!=best:
                    plan.append([point,*best])
            arena.append(plan)
        changes[name] = arena
    return changes


def summarize(d,signal):
    cap = {f:[[x for x,_ in row] for row in table(f,d,signal)] for f in (1,2)}
    for f,r in cap.items():
        for v in zip(*r,strict=True):
            need(v[0] in (0,UNLIMITED) and list(v)==sorted(v))
    code = {str(f):["".join(ALPHABET[x] for x in row) for row in cap[f]] for f in cap}
    return dict(ceiling=code,changes=profiles(cap))


def labels(changes,p):
    need(p>=0)
    return next(q[1:] for q in reversed(changes) if q[0]<=p)


def required(arena,p,k):
    need(1<=k<=7)
    return next((b for b in BUDGET if labels(arena[b],p)[0]<=k),None)


def run():
    data = {s:[summarize(d,s) for d in STATES] for s in SIGNALS}
    return dict(schema="paid-symbol-1",code=ALPHABET,above_all=UNLIMITED,
                assumptions="fixed credits, strictly positive after fee, one replacement",
                rows=data,settlement=False,external=False)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
