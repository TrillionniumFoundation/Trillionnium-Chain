"""Exact byte policy over previously measured publisher candidates."""
import argparse
from fractions import Fraction as F
import json
from pathlib import Path


def costs(record):
    return {k:(placement,full,F(one,record["scale"]))
            for k,(placement,full,one) in record["cards"].items()}


def quote(cards,full,page):
    if min(full,page)<0:
        raise ValueError("negative request count")
    bills={k:s+full*x+page*y for k,(s,x,y) in cards.items()}
    winner=min(bills,key=bills.get)
    return winner,bills[winner]


def intervals(cards):
    """All positive-width optimal intervals with equal repetition counts."""
    lines={}
    for k,(s,x,y) in cards.items():
        lines.setdefault((s,x+y),k)
    result=[]
    for (s,v),k in lines.items():
        if any(w==v and t<s for t,w in lines):
            continue
        lo=max([F(0)]+[(s-t)/(w-v) for t,w in lines if w>v])
        hi=min(((t-s)/(v-w) for t,w in lines if w<v),default=None)
        if hi is None or lo<hi:
            result.append((lo,hi,k))
    return sorted(result)


if __name__=="__main__":
    q=argparse.ArgumentParser()
    q.add_argument("calibration",type=Path)
    q.add_argument("--full",type=F,default=F(1))
    q.add_argument("--page",type=F,default=F(1))
    q.add_argument("--intervals",action="store_true")
    q.add_argument("--stage",type=Path)
    a=q.parse_args()
    rec=json.loads(a.calibration.read_bytes())
    cards=costs(rec)
    k,b=quote(cards,a.full,a.page)
    print(k,"deployment byte objective",float(b))
    if a.intervals:
        for left,right,key in intervals(cards):
            print(key,str(left),str(right) if right is not None else "unbounded")
    if a.stage:
        from placement import Planner,Profile,sites,need
        p=Profile(a.calibration.stem)
        cost,plan=Planner(p).plan(k)
        need(rec["cards"][k]==cost and p.kind in ("fixture","normal32","normal16"),"selected card")
        a.stage.mkdir()
        print("logical and allocated bytes",*sites(a.stage,plan,p.width))
