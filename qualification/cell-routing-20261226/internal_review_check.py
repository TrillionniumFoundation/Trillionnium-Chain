"""Rebuild review impossibility and zero-review attainability on buyer menus."""
from functools import cache
from itertools import combinations
import json

from label_check import buyers,catalog
from payout_check import ALL,BITS,PANELS,get,need
from robust_feedback_check import optimal
from sequential_check import price


def graphs(f,d,strict):
    menus,w,_,tables = catalog(f-1)
    ok = {}
    moves = {}
    for g,(values,_,_) in menus[d].items():
        ok[g] = frozenset(j for j in PANELS if values[j]==w[d][j][15] and
                          all(v>=int(strict) for v in buyers(f-1,j,g)))
        options = []
        for h in menus[d]:
            changed = [i for i in range(4) if h[i]!=g[i]]
            if len(changed)!=1:
                continue
            i, = changed
            if g[i]!=BITS[i]:
                continue
            options.append((h,tuple(price(table,i,h[i],f) for table in tables)))
        moves[g] = options
    tight = {j for j in PANELS if w[d][j][15] in w[d][j][1:15]}
    return ok,moves,tight


def test_mask(f,d,strict):
    ok,moves,tight = graphs(f,d,strict)
    @cache
    def strategy(g,population):
        if all(j in ok[g] for j,left in population):
            return True
        for h,z in moves[g]:
            if any(z[j]<int(strict) for j,left in population):
                continue
            need(all(z[j]<=24 for j,left in population))
            unreliable = any(j in tight for j,left in population)
            reports = {}
            for j,left in population:
                reports.setdefault(z[j],set()).add((j,left))
                if unreliable and left:
                    for k in range(25):
                        if k!=z[j]:
                            reports.setdefault(k,set()).add((j,False))
            children = {tuple(sorted(v)) for v in reports.values()}
            if all(strategy(h,a) for a in sorted(children,key=lambda x:-len(x))):
                return True
        return False
    feasible = [m for m in range(1,128)
                if strategy(BITS,tuple((j,True) for j in PANELS if m>>j&1))]
    strategy.cache_clear()
    return sum(1<<j for j in tight),feasible


def certificate(f,d,strict):
    _,w,x,_ = catalog(f-1)
    ok,_,tight = graphs(f,d,strict)
    facts = []
    first = []
    for j in PANELS:
        wins = sorted([list(g) for g,s in ok.items() if j in s])
        row = w[d][j]
        need(wins and sum(x[d][j])==row[15])
        best = max(row[1:15])
        a = dict(task=j,value=row[15],winners=wins,coalition=row.index(best,1,15))
        if d==5:
            a["proper"] = best
        else:
            need(j in tight)
        facts.append(a)
        first.append({(i,m) for g in wins for i,m in enumerate(g) if m!=BITS[i]})
    common = []
    for i,j in combinations(PANELS,2):
        need(all(i not in s or j not in s for s in ok.values()))
        matches = sorted(first[i]&first[j])
        if matches:
            need(i in tight or j in tight)
            common.append([i,j,[list(x) for x in matches]])
    if d==3:
        return facts
    return dict(fee=f,mask=d,tight=sum(1<<j for j in tight),tasks=facts,possible_first=common)


def verify(r):
    need(r["settlement"] is False and r["external_verified"] is False and
         r["external_less_than_one_review"] is True and
         r["schema"]=="internal-review-relaxation-v1" and
         r["strict_order"]==[False,True] and r["fee_order"]==[[1],[2],[1,2]])
    need(r["obstruction"]==certificate(2,3,True))
    need(r["universal"]==[certificate(f,5,False) for f in (1,2)])
    need(len(r["rows"])==2 and r["lower"]==[[7]*3]*2)
    decisions = minima = attainable = 0
    for phase,strict in zip(r["rows"],[False,True],strict=True):
        need(len(phase)==16)
        for d,v in enumerate(phase):
            results = [test_mask(f,d,strict) for f in (1,2)]
            need([x[0] for x in results]==v["tight"] and
                 [x[1] for x in results]==v["eligible"])
            decisions += 254
            a,b = (frozenset(x[1]) for x in results)
            need([optimal(x) for x in (a,b,a&b)]==v["minima"])
            minima += 3
            if d==5:
                need(a==b==frozenset(1<<j for j in PANELS))
            if strict:
                for f in (1,2):
                    ok,_,_ = graphs(f,d,True)
                    for j in PANELS:
                        # With seven labels, fix one strict optimum before
                        # observing any report. Pay the catalogued credits.
                        need(any(j in s for s in ok.values()))
                        attainable += 1
    return dict(decisions=decisions,minima=minima,partitions_per_minimum=877,
                two_supplier_pairs=42,strict_upper_states=attainable,
                rights=2*16*7*15,withdrawals=2*2583,external_verified=False,settlement=False)


if __name__=="__main__":
    print(json.dumps(verify(get("internal_review.json")),sort_keys=True,separators=(",",":")))
