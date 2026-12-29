"""Pathwise funding lower bounds. No actual service, external credit or payment."""
from functools import cache
from itertools import combinations
import json

from feedback import setup
from robust_feedback import MASKS,select
from sequential_label import FEES,PANELS,members,net
from sunk_market import BITS,STATES,need,rights


@cache
def private_rights(f):
    return [rights(p,f-1) for p in PANELS]


def instance(d,f,strict):
    _,_,z,menus,_ = setup(f)
    w = private_rights(f)
    tight = 0
    goals = []
    for j in range(7):
        v = z[d][j]
        need(v==w[j][d][15] and 0<=max(w[j][d][:15])<=v)
        if v==max(w[j][d][1:15]):
            tight |= 1<<j
        goals.append([o.g for o in menus[d] if o.scores[j]==v and
                      all(b==m or net(j,i,m,f)>=int(strict)
                          for i,(b,m) in enumerate(zip(BITS,o.g,strict=True)))])
        need(goals[-1])
    return tight,goals


def relaxation(d,f,strict):
    """Give away exact reports for free on states without a tight type.

    Allow the planner to learn the true task at settlement and impose no
    constraints at settlement beyond the necessary ban on costly review.
    """
    tight,goals = instance(d,f,strict)

    @cache
    def allowed(j,g):
        return {(i,m) for w in goals[j] if all(x in (b,y)
                for b,x,y in zip(BITS,g,w,strict=True))
                for i,m in enumerate(w) if m!=g[i]}

    @cache
    def can(g,unused,used):
        ids = members(unused|used)
        if all(g in goals[j] for j in ids):
            return True
        for i,m in sorted(set.intersection(*(allowed(j,g) for j in ids))):
            h = g[:i]+(m,)+g[i+1:]
            truth = {}
            for j in ids:
                v = net(j,i,m,f)
                truth[v] = truth.get(v,0)|(1<<j)
            if (used|unused)&tight:
                # Unattested observation. A legal error can also return
                # a symbol outside this state's predicted support.
                children = {(unused&mask,(used&mask)|(unused&~mask))
                            for mask in truth.values()}
                if unused:
                    children.add((0,unused))
            else:
                # Perfect information on this purchase is an upper relaxation.
                children = {(unused&mask,used&mask) for mask in truth.values()}
            if all(can(h,a,b) for a,b in sorted(children)):
                return True
        return False

    yes = frozenset(mask for mask in MASKS if can(BITS,mask,0))
    can.cache_clear()
    allowed.cache_clear()
    return tight,yes


def lower(d,strict):
    a,u = relaxation(d,1,strict)
    b,v = relaxation(d,2,strict)
    return dict(tight=[a,b],eligible=[sorted(u),sorted(v)],
                minima=[select(x) for x in (u,v,u&v)])


def obstruction():
    d,f = 3,2
    tight,goals = instance(d,f,True)
    need(tight==127)
    facts = []
    for j,ws in enumerate(goals):
        t = private_rights(f)[j][d]
        facts.append(dict(task=j,value=t[15],
                          coalition=next(s for s in range(1,15) if t[s]==t[15]),
                          winners=sorted(ws)))
    for i,j in combinations(range(7),2):
        need(not set(goals[i]).intersection(goals[j]))
    return facts


def two_suppliers(f):
    d = 5
    tight,goals = instance(d,f,False)
    facts = []
    moves = []
    for j,ws in enumerate(goals):
        row = private_rights(f)[j][d]
        facts.append(dict(task=j,value=row[15],proper=max(row[1:15]),
                     coalition=next(s for s in range(1,15) if row[s]==max(row[1:15])),
                     winners=sorted(ws)))
        moves.append({(i,m) for g in ws for i,m in enumerate(g) if m!=BITS[i]})
    edges = []
    for i,j in combinations(range(7),2):
        need(not set(goals[i]).intersection(goals[j]))
        same = moves[i]&moves[j]
        if same:
            need(tight&((1<<i)|(1<<j)))
            edges.append([i,j,sorted(same)])
    return dict(fee=f,mask=5,tight=tight,tasks=facts,possible_first=edges)


def run():
    rows = [[lower(d,strict) for d in STATES] for strict in (False,True)]
    bounds = [[max(r["minima"][i][0] for r in phase) for i in range(len(FEES))]
              for phase in rows]
    need(bounds[1][2]==bounds[1][1]==7)
    return dict(schema="internal-review-relaxation-v1",strict_order=[False,True],
                fee_order=FEES,obstruction=obstruction(),universal=[two_suppliers(f) for f in (1,2)],rows=rows,lower=bounds,
                external_less_than_one_review=True,external_verified=False,settlement=False)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
