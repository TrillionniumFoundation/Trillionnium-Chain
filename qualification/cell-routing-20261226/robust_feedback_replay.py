"""Replay all feasible single-fee roots, including every joint witness.

Only the simulator sees true net values. The reader uses a preselected label
tree, available supply, previous reports and (at the leaf) the exact total.
"""
from collections import Counter
from itertools import product
import json

from label_check import catalog
from payout_check import ALL, BITS, PANELS, get, need
from robust_feedback import table
from robust_feedback_check import MODES, POINTS
from sequential_check import price


def request(tree,d,heard,final=None):
    need(type(d) is int and d in ALL)
    cursor = iter(heard)
    missing = object()
    taken = 0
    while "buy" in tree:
        i,m = tree["buy"]
        need(type(i) is int and i in range(4) and type(m) is int and m & BITS[i])
        need(type(tree["verify"]) is int and tree["verify"] in (0,1))
        need(not taken & BITS[i])
        sold = m ^ BITS[i]
        need(0<sold.bit_count()<=2 and not sold & ~d)
        reply = next(cursor,missing)
        if reply is missing:
            need(final is None)
            return i,m,tree["verify"]
        taken |= BITS[i]
        d ^= sold
        select = [child for k,child in tree["branches"] if k==reply]
        need(type(reply) is int and len(select)==1)
        tree = select[0]
    need(next(cursor,missing) is missing)
    if final is None:
        return None
    match = [p for k,p in tree["pay"] if k==final]
    need(type(final) is int and len(match)==1 and sum(match[0])==final)
    return tuple(match[0])


def replay(tree,d,t,f,mode,cuts,budget):
    graphs,w,pay,tables = catalog(f-1)
    count = Counter()
    peak = 0

    def walk(heard,g,used,total,error):
        nonlocal peak
        step = request(tree,d,heard)
        if step is None:
            need(total==graphs[d][g][0][t]==w[d][t][15])
            need(request(tree,d,heard,total)==pay[d][t] and used<=budget)
            count["fault" if error else "clean"] += 1
            count["purchases"] += len(heard)
            count["verified"] += used
            peak = max(peak,used)
            return
        i,m,a = step
        value = price(tables[t],i,m,f)
        h = g[:i]+(m,)+g[i+1:]
        need(1<=value<=24 and h in graphs[d] and len(heard)<4 and used+a<=budget)
        truth = sum(value>edge for edge in cuts)
        walk(heard+(truth,),h,used+a,total+value,error)
        if error or a or mode=="reliable":
            return
        for bad in [-1] if mode=="erased" else range(len(cuts)+1):
            if bad!=truth:
                walk(heard+(bad,),h,used,total+value,True)
    walk((),BITS,0,0,False)
    need(count["clean"]==1)
    return count,peak


def audit(data):
    totals = Counter()
    by_scheme = {}
    for (scheme,cuts),mode in product(POINTS.items(),MODES):
        counts = Counter()
        for d in ALL:
            spec = data["rows"][scheme][mode][d]
            for f in (1,2):
                menu = table(f,d,scheme,mode)
                for mask,(cost,tree) in menu.items():
                    need(cost==int(spec[str(f)]["cost"][mask-1]))
                    if tree is None:
                        need(cost==5)
                        continue
                    counts["roots"] += 1
                    peak = 0
                    for t in PANELS:
                        if mask>>t & 1:
                            row,s = replay(tree,d,t,f,mode,cuts,cost)
                            peak = max(s,peak)
                            counts.update(row)
                    need(peak==cost)
                for fees in (str(f),"12"):
                    for b,(_,_,labels) in enumerate(spec[fees]["labels"]):
                        need(sum(labels)==127 and all(sum(g>>j&1 for g in labels)==1 for j in PANELS))
                        need(all(menu[m][0]<=b for m in labels))
                        counts["plans"] += 1
        by_scheme[scheme+"."+mode] = dict(counts)
        totals.update(counts)
    return dict(totals=dict(totals),details=by_scheme,settlement=False,external=False)


if __name__=="__main__":
    print(json.dumps(audit(get("robust_feedback.json")),sort_keys=True,separators=(",",":")))
