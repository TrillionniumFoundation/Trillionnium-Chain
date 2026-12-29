"""Exact minimal sets of common ordered cut points. No actual transfers."""
from functools import cache
import json
from sequential_label import FEES, members, net
from payout_floor import BITS, STATES, prepare, need
from task_label import GROUPS

UNIT = (0,)
EMPTY = ()
INF = 8


def minimal(items):
    """Antichain of minimal sufficient masks for a monotone predicate."""
    out = []
    for m in sorted(set(items),key=lambda b:(b.bit_count(),b)):
        if not any(a&m==a for a in out):
            out.append(m)
    return tuple(out)


def both(a,b):
    if a==UNIT or a==b:
        return b
    if b==UNIT:
        return a
    return minimal(x|y for x in a for y in b)


def either(a,b):
    return minimal(a+b)


def all_of(families):
    out = UNIT
    for choices in sorted(families,key=len):
        out = both(out,choices)
        if not out:
            break
    return out


@cache
def setup(f):
    return prepare(f-1)


def frontier(f,d):
    _,x,z,menus,_ = setup(f)
    winners = [tuple(o.g for o in menus[d] if o.scores[t]==z[d][t] and
                     all(m==BITS[i] or net(t,i,m,f)>0 for i,m in enumerate(o.g)))
               for t in range(7)]

    @cache
    def next_moves(t,g):
        return {(i,m) for w in winners[t]
                if all(a==b or a==c for a,b,c in zip(g,BITS,w,strict=True))
                for i,m in enumerate(w) if m!=g[i]}

    @cache
    def search(tasks,g):
        ids = members(tasks)
        final = {}
        if all(g in winners[t] and final.setdefault(z[d][t],x[d][t])==x[d][t] for t in ids):
            return UNIT,1
        choices = set.intersection(*(next_moves(t,g) for t in ids))
        answer,count = EMPTY,INF
        for i,m in sorted(choices):
            classes = {}
            for t in ids:
                a = net(t,i,m,f)
                need(a>0)
                classes[a] = classes.get(a,0)|(1<<t)
            row = sorted(classes)
            n = len(row)
            child = g[:i]+(m,)+g[i+1:]
            # Enumerate coarsenings of consecutive score classes; any finer
            # signal can emulate the chosen rule by ignoring distinctions.
            for scheme in range(1<<(n-1)):
                req = []
                peak = 1+scheme.bit_count()
                mask = 0
                okay = True
                for j,a in enumerate(row):
                    mask |= classes[a]
                    if j==n-1 or scheme>>j&1:
                        sub,arity = search(mask,child)
                        if not sub:
                            okay = False
                            break
                        peak = max(arity,peak)
                        req.append(sub)
                        mask = 0
                        if j!=n-1:
                            req.append(tuple(1<<(k-1) for k in range(a,row[j+1])))
                if okay:
                    answer = either(answer,all_of(req))
                    count = min(count,peak)
                    if answer==UNIT:
                        need(count==1)
                        break
            if answer==UNIT:
                break
        return answer,count

    out = {m:search(m,BITS) for m in range(1,128)}
    next_moves.cache_clear()
    search.cache_clear()
    return out


@cache
def raw(f):
    return [frontier(f,d) for d in STATES]


def joint(atoms):
    return all_of([a for a,b in atoms]),max(b for a,b in atoms)


def combine(fees,d):
    return {m:joint([raw(f)[d][m] for f in fees]) for m in range(1,128)}


def fold(groups):
    return minimal(v for cuts,_ in groups for v in cuts),min(y for _,y in groups)


def partition(menu,limit):
    groups = [joint([menu[g] for g in row]) for row in GROUPS
              if len(row)<=limit and all(menu[g][0] for g in row)]
    need(groups)
    return fold(groups)


def cuts(c):
    return [i+1 for i in range(c.bit_length()) if c>>i&1]


def pack(item):
    choices,n = item
    need(choices and 1<=n<=7)
    best = choices[0].bit_count()
    chosen = [x for x in choices if x.bit_count()==best]
    return dict(minimal=len(choices),optimal=len(chosen),thresholds=cuts(chosen[0]),
                levels=best+1,bits=best.bit_length(),dynamic=n,dynamic_bits=(n-1).bit_length(),
                optimal_masks=chosen,minimal_masks=choices)


def report(fees):
    rows = [combine(fees,d) for d in STATES]
    p = [next(len(row) for row in GROUPS if all(table[g][0] for g in row)) for table in rows]
    by = [partition(t,n) for t,n in zip(rows,p,strict=True)]
    cap = [partition(t,max(p)) for t in rows]
    full = [z for t in rows for z in t.values() if z[0]]
    return dict(fees=fees,labels=p,valid_per_state=[sum(bool(v[0]) for v in t.values()) for t in rows],
                all_masks=pack(joint(full)),per_supply=pack(joint(by)),worst=pack(joint(cap)),
                full=pack(by[15]))


def run():
    return dict(version=1,active=False,settlement=False,results=[report(f) for f in FEES])


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
