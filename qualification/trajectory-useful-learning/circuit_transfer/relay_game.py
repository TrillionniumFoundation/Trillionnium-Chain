"""Exact regret bounds when local prices and one withdrawal are uncertain."""
from fractions import Fraction as Q
from itertools import combinations
import json
import sys

from relay_menu import PIN,alternatives,area,check,evaluate,read,regions

ZERO,ONE = Q(0),Q(1)
SQUARE = ((ZERO,ZERO),(ONE,ZERO),(ONE,ONE),(ZERO,ONE))
HALF = ((ZERO,ZERO),(ONE,ONE),(ZERO,ONE))
CORNERS = ((ZERO,ZERO),(ZERO,ONE),(ONE,ONE))
DIRECT = "-".join(["1"]*16)


def system(a,b):
    n = len(b)
    mat = [list(row)+[x] for row,x in zip(a,b)]
    for j in range(n):
        i = next((r for r in range(j,n) if mat[r][j]),None)
        if i is None:
            return
        mat[i],mat[j] = mat[j],mat[i]
        mat[j] = [v/mat[j][j] for v in mat[j]]
        for i in range(n):
            if i!=j:
                mat[i] = [x-mat[i][j]*y for x,y in zip(mat[i],mat[j])]
    return [row[-1] for row in mat]


def mix(active,loss,worst):
    for n in (1,2,3):
        for group in combinations(active,n):
            for tight in combinations(range(3),n-1):
                mat = [[ONE]*n]+[[loss[k][j] for k in group] for j in tight]
                w = system(mat,[ONE]+[worst]*(n-1))
                if not w or min(w)<0:
                    continue
                expectation = [sum(q*loss[k][j] for q,k in zip(w,group)) for j in range(3)]
                if max(expectation)==worst:
                    return {k:p for k,p in zip(group,w) if p},expectation
    raise ValueError("no primal certificate")


def certify(options):
    full = dict(regions(options,SQUARE))
    check(sum(area(p) for p in full.values())==1)
    def opt(p):
        return min((evaluate(v,*p),k) for k,v in options.items())
    base = [opt(p) for p in CORNERS]
    check(opt((ONE,ZERO))[1]==base[2][1]==DIRECT)
    loss = {k:tuple(evaluate(v,*p)-best for p,(best,_) in zip(CORNERS,base)) for k,v in options.items()}
    pure = min((max(row),k) for k,row in loss.items())
    # E[lambda],E[p] are (x,y) in 0 <= x <= y <= 1.
    # The adversary mixes corners (0,0), (0,1), (1,1) with weights 1-y,y-x,x.
    expected = {k:(a,c-b,b-a) for k,(a,b,c) in loss.items()}
    triangle = dict(regions(expected,HALF))
    check(sum(area(p) for p in triangle.values())==Q(1,2))
    worst,xy = max((evaluate(expected[k],*point),point) for k,poly in triangle.items() for point in poly)
    at = {k:evaluate(v,*xy) for k,v in expected.items()}
    check(min(at.values())==worst)
    active = sorted(k for k,cost in at.items() if cost==worst)
    strategy,payments = mix(active,loss,worst)
    x,y = xy
    adversary = [1-y,y-x,x]
    check(min(adversary)>=0 and sum(adversary)==1 and sum(strategy.values())==1)
    check(all(sum(p*v for p,v in zip(adversary,row))>=worst for row in loss.values()))
    check(max(payments)==worst<=pure[0])
    separation = None
    if set(full)=={DIRECT,"16"}:
        separation = min((evaluate(row,*point)-evaluate(options[k],*point),other)
                         for k,poly in full.items() for point in poly
                         for other,row in options.items() if other not in full)
        check(separation[0]>0)
    return dict(separation=separation,corners=base,positive_regions=len(full),regions={k:dict(area=area(p),vertices=p) for k,p in full.items()},
                deterministic=pure,randomized=worst,weights=strategy,adversary=adversary,regret=payments)


def audit(data):
    result = dict(input=PIN,activation=False,settlement=False)
    for scenario in ("uniform","worst"):
        options = alternatives(data,scenario)
        fixed = {k:v for k,v in options.items() if len(set(k.split("-")))==1}
        check(len(fixed)==5)
        result[scenario] = dict(fixed=certify(fixed),flexible=certify(options))
    return json.loads(json.dumps(result,default=str))


if __name__=="__main__":
    print(json.dumps(audit(read(sys.argv[1])),separators=(",",":"),sort_keys=True))
