"""Synthetic controls with no training data or stored mask scores."""
from collections import Counter
from itertools import combinations,product
import json

import public_allocate as a
from public_group import check


def trial(x,values,method,cap,reverse=False):
    m = a.rules.oracle.width(x)
    height = len(values[0])
    cut = max(x)
    s = a.Prefix.initial(m,[1]*height,0)
    def read(ids,l,h):
        return [sum(values[i][l:h]) for i in ids]
    for j in range(0,a.pivot(height),a.CHUNK):
        ids = a.pending(s,cut)
        if ids:
            s.add(ids,j,j+a.CHUNK,read(ids,j,j+a.CHUNK))
    budget = s.rows+cap
    order = a.ordering(s,x,method,reverse)
    a.advance(s,read,cut,order,method,budget)
    projection,info = a.measure(s,x,height)
    truth = a.rules.oracle.minimum(x,list(map(sum,values)))[m:]
    a.rules.audit(projection,truth,height)
    return projection,info


def binary():
    counts = Counter()
    for x in product((0,1),repeat=4):
        if max(x)==0:
            continue
        shares = a.weights(x,(0,)*4,(1,)*4)
        for y in product((0,1),repeat=4):
            panel = [[v] for v in y]
            for k in (1,2,3):
                left,right,rev = [trial(x,panel,method,k,reverse)
                                  for method,reverse in (("rounds",False),("width",False),("width",True))]
                best = min(sum(shares)-sum(shares[i] for i in subset)
                           for subset in combinations(range(4),k))
                check(best == a.width(right[0]) == a.width(rev[0]),"equal-tail optimality")
                counts.update(total=1)
                for label,value in (("smaller_width",a.width(left[0])-a.width(right[0])),
                                    ("strict_signs",right[1]["signs"]["strict"]-left[1]["signs"]["strict"]),
                                    ("strict_orders",right[1]["order"]["strict"]-left[1]["order"]["strict"])):
                    counts[label+("_win" if value>0 else "_loss" if value<0 else "_tie")] += 1
                for field in ("signs","order"):
                    counts["reverse_changed_"+field] += right[1][field] != rev[1][field]
    return dict(counts)


def varied():
    tests = {}
    for name,m,h in (("saturated",3,49),("late",4,65),("rare",6,81)):
        n = 1 << m
        if name=="saturated":
            x,values = [1]*n,[[1]*h for _ in range(n)]
        elif name=="late":
            x,values = [1]*n,[[0]*(h-1)+[i%2] for i in range(n)]
        else:
            x,values = [1 if i==3 else 0 for i in range(n)],[[0]*(h-1)+[int(i!=5)] for i in range(n)]
        tests[name] = {}
        for method in a.METHODS:
            results = []
            for ratio in (a.F(1,2),a.F(1)):
                k = (h-a.pivot(h))*int(ratio*n)
                if name=="saturated":
                    k = 0
                _,record = trial(x,values,method,k)
                results.append(dict(width_ppm=record["width_ppm"],rows=record["rows"],
                                    signs=record["signs"],order=record["order"]))
            tests[name][method] = results
    return tests


if __name__ == "__main__":
    print(json.dumps(dict(binary=binary(),varied=varied()),sort_keys=True,indent=2))
