"""Incumbent B-only models, no new training. Exact upper bounds from published cells."""
from fractions import Fraction as Q
from pathlib import Path
import sys

from reuse_fee import BUY,WORST,check,load,moved,wire


def measure(group,old,tv):
    check(group["name"]==old["name"])
    scores = old["p"]["raw"]
    differences = [[group["p"][k][j]-v for k in BUY] for j,v in enumerate(scores)]
    best = [max(row) for row in differences]
    value,w = moved(best,tv)
    return dict(incumbent=str(sum(scores)/4),largest=[str(x) for x in best],
                choice=[BUY[v.index(max(v))] for v in differences],weights=w,bound=str(value))


def run(folder):
    data = load(folder)
    rows = {}
    for size,previous in ((32,8),(128,8),(128,32)):
        for tv in WORST:
            cases = [measure(a,b,tv) for a,b in zip(data[size],data[previous],strict=True)]
            rows[f"{size}/{previous}/{tv}"] = dict(cases=cases,
                common=str(min(Q(a["bound"]) for a in cases)),
                better=sum(Q(a["bound"])>0 for a in cases))
    return dict(order=[g["name"] for g in data[128]],results=rows,payment=False,production=False)


if __name__=="__main__":
    print(wire(run(Path(sys.argv[1]))))
