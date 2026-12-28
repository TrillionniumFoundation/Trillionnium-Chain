"""Choose a one-bit classifier at 10% error, then price per-outcome funding caps."""
from fractions import Fraction as F
import json
import sys

from noisy_signal import ROOT,STATES,original,need,prepare,verify,solve,rows

EPS=F(1,10)


def search(tables):
    best=None
    cuts=[]
    # Order only changes how many nonwinning witnesses we need to generate.
    states=sorted(STATES,key=lambda d:(-len(tables[d]),d))
    for mask in range(1,127,2):
        worst=None
        records=[None]*16
        for d in states:
            r=solve(tables[d],EPS,mask)
            records[d]=r
            x=F(r["value"])
            if worst is None or worst[0]<x:
                worst=(x,d)
            if best is not None and worst[0]>=best[0]:
                break
        x,d=worst
        cuts.append([mask,d,str(x),records[d]["dual"]])
        if best is None or best[0]>x:
            need(None not in records)
            best=x,mask,records
    x,mask,plan=best
    need(len(cuts)==63 and all(F(c[2])>=x for c in cuts))
    return dict(mask=mask,value=str(x),records=plan,cuts=cuts)


def budget(opt,choices,mask,goal):
    # Only a change in feasible support can change the game value.
    tables=[rows(opt,choices,d,None) for d in STATES]
    ends=sorted({max(row) for t in tables for row in t.values() if max(row)>=30})
    all_cases=[]
    memo={}
    for cap in ends:
        states=[]
        for d,t in enumerate(tables):
            allowed={g:r for g,r in t.items() if max(r)<=cap}
            key=d,tuple(allowed)
            if key not in memo:
                memo[key]=solve(allowed,EPS,mask)
            states.append(memo[key])
        value=max(F(r["value"]) for r in states)
        worst=next(i for i,r in enumerate(states) if F(r["value"])==value)
        all_cases.append((cap,value,worst,states))
        if cap>=max(z["peak"] for z in states) and all_cases[-1][1]==goal:
            break
    # For each constant interval, feasible at the low end and lower bound
    # at the high end. The final lower bound uses all available graphs.
    result=[]
    j=0
    while j<len(all_cases):
        k=j+1
        while k<len(all_cases) and all_cases[k][1]==all_cases[j][1]:
            k+=1
        low,value,_,records=all_cases[j]
        high=None if k==len(all_cases) else all_cases[k][0]-1
        if high is None:
            last=[solve(t,EPS,mask) for t in tables]
            worst=max(range(16),key=lambda i:F(last[i]["value"]))
        else:
            worst,last=all_cases[k-1][2:]
        need(F(last[worst]["value"])==value)
        result.append(dict(low=low,high=high,value=str(value),
                           plans=[r["plan"] for r in records],cut=[worst,last[worst]["dual"]]))
        j=k
    return result


def run():
    data=original()
    prior=json.loads((ROOT/"available_offer.json").read_bytes())
    verify(prior,data)
    results=[]
    for e in (0,1):
        opt,choices,_=prepare(data,prior,e)
        table=[rows(opt,choices,d,None) for d in STATES]
        best=search(table)
        print(e,best["mask"],best["value"],file=sys.stderr,flush=True)
        levels=budget(opt,choices,best["mask"],F(best["value"]))
        need(levels[-1]["value"]==best["value"])
        print(e,[(r["low"],r["high"],r["value"]) for r in levels],file=sys.stderr,flush=True)
        results.append(dict(cost=e,search=best,levels=levels))
    return dict(error=str(EPS),order=list(data),cases=results)


if __name__=="__main__":
    sys.stdout.write(json.dumps(run(),sort_keys=True,separators=(",",":"))+"\n")
