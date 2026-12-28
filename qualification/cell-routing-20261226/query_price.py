"""Price an independent post-execution query under the published seven-panel model."""
import json
import sys
from fractions import Fraction as F

from information_offer import ROOT,STATES,prepare,original,verify
from noisy_signal import rows,need
from post_audit import width
from signal_budget import search

FEES=(0,1,2,4,8,16,32,64,128)
SYMBOLS=4


def charged(scores,pay):
    outcomes={}
    for z,x in zip(scores,pay,strict=True):
        outcomes.setdefault(z,set()).add(x)
    return tuple(int(len(outcomes[z])>1) for z in scores)


def vectors(w,choices,pay):
    gap=[]
    flag=[]
    for d,menu in enumerate(choices):
        raw=rows(w,choices,d,None)
        flag.append({g:charged(v,pay[d]) for g,v in menu if width(v,pay[d])<=SYMBOLS})
        gap.append({g:raw[g] for g in flag[-1]})
    need(all(gap))
    return gap,flag


def costs(gap,flag,fee):
    if fee is None:
        return flag
    return [{g:tuple(x+fee*y for x,y in zip(t[g],q[g],strict=True)) for g in t}
            for t,q in zip(gap,flag,strict=True)]


def peak(tables):
    return max(min(max(v) for v in t.values()) for t in tables)


def prices(data,prior,e):
    gap,flag=vectors(*prepare(data,prior,e))
    # A pure graph per state is sufficient to minimize the maximum realized cash call.
    for fee in (None,*FEES):
        tab=costs(gap,flag,fee)
        game=search(tab)
        r=dict(fee=fee,minimum_peak=peak(tab),optimum=game)
        print(e,fee,game["value"],game["mask"],r["minimum_peak"],max(z["peak"] for z in game["records"]),
              file=sys.stderr,flush=True)
        yield r


def run(cost):
    need(type(cost) is int and cost in (0,1))
    data=original()
    prior=json.loads((ROOT/"available_offer.json").read_bytes())
    verify(prior,data)
    return dict(cost=cost,error="1/10",symbols=SYMBOLS,cases=list(prices(data,prior,cost)))


if __name__=="__main__":
    print(json.dumps(run(int(sys.argv[1])),separators=(",",":"),sort_keys=True))
