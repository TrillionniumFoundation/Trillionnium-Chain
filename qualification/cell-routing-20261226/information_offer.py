"""Exact information partitions for useful-only dispatch on the fixed public panels."""
from functools import cache
from pathlib import Path
import json
import sys

from sunk_market import networks,suppliers,realized,rights,need,STATES
from available_check import original,verify,ROOT

PANELS=7


def partitions(n):
    """Label-free set partitions, blocks in order of least element."""
    if not n:
        yield ()
        return
    bit=1<<(n-1)
    for p in partitions(n-1):
        yield (*p,bit)
        for j,x in enumerate(p):
            yield p[:j]+(x|bit,)+p[j+1:]


@cache
def members(mask):
    return tuple(i for i in range(PANELS) if mask>>i&1)


def prepare(data,prior,e):
    # Reuse one exact integer vector per (panel, declared supply).
    r,=[t for t in prior["records"] if t["mode"]=="useful" and
        t["cost"]==e and t["denominator"]==1]
    paid={(k,d):tuple(x) for d,k,x in r["pay"]}
    panels=list(data.values())
    w=[rights(p,e) for p in panels]
    opt=[[t[d][15] for t in w] for d in STATES]
    choices=[[(g,tuple(realized(p,g,d,e) for p in panels))
              for g in networks() if not suppliers(g)&~d] for d in STATES]
    pay=[[paid[k,d] for k in data] for d in STATES]
    need(all(sum(x)==a for q,y in zip(pay,opt,strict=True) for x,a in zip(q,y,strict=True)))
    return opt,choices,pay


def frontier(data,prior,e,restricted):
    opt,choices,pay=prepare(data,prior,e)
    groups=list(partitions(PANELS))
    need(len(set(groups))==len(groups)==877)
    costs={}
    graph={}
    for d in STATES:
        for mask in range(1,128):
            ids=members(mask)
            best=None
            for g,y in choices[d]:
                loss=[opt[d][j]-y[j] for j in ids]
                observed={}
                collisions=0
                for j in ids:
                    if observed.setdefault(y[j],pay[d][j])!=pay[d][j]:
                        collisions+=1
                if restricted and collisions:
                    continue
                key=(max(loss),collisions,sum(loss),g)
                if best is None or key<best:
                    best=key
            if best is None:
                best=(10**9,0,0,None)
            costs[d,mask]=best[:2]
            graph[d,mask]=best[3]
    def objective(p,states):
        scores=[costs[d,m] for d in states for m in p]
        return max(a for a,b in scores),sum(b for a,b in scores),sum(a for a,b in scores),p
    result=[]
    for count in range(1,8):
        menu=[p for p in groups if len(p)==count]
        a,b,c,static=min(objective(p,STATES) for p in menu)
        adaptive=[min(objective(p,[d]) for p in menu) for d in STATES]
        entry=dict(messages=count,partitions=len(menu),static=a,late_conflicts=b,
                   groups=static,adaptive=max(z[0] for z in adaptive),
                   by_state=[z[0] for z in adaptive],
                   adaptive_groups=[z[3] for z in adaptive],
                   graphs=[[graph[d,m] for m in static] for d in STATES],
                   adaptive_graphs=[[graph[d,m] for m in adaptive[d][3]] for d in STATES])
        if a==10**9:
            entry.update(static=None,groups=None,graphs=None)
        if entry["adaptive"]==10**9:
            entry.update(adaptive=None,adaptive_groups=None,adaptive_graphs=None,
                         by_state=[i if i!=10**9 else None for i in entry["by_state"]])
        result.append(entry)
    return result


def run():
    data=original()
    prior=json.loads((ROOT/"available_offer.json").read_bytes())
    verify(prior,data)
    return dict(order=list(data),frontiers=[frontier(data,prior,e,False) for e in (0,1)],
                total_only=[frontier(data,prior,e,True) for e in (0,1)])


if __name__=="__main__":
    sys.stdout.buffer.write(json.dumps(run(),sort_keys=True,separators=(",",":")).encode()+b"\n")
