"""Verify robust dispatch by exact upper and lower certificates, without the optimizer."""
from fractions import Fraction as Q
from pathlib import Path
import json

from available_check import ROOT,integer,original,verify
from information_check import table
from sunk_check import graph,need

HERE=Path(__file__).resolve().parent
EPS=Q(1,10)
RATE=("0","1/100","1/20","1/10","1/4","1/2")
BITS=range(1,127,2)


def q(s):
    need(type(s) is str and len(s)<=80)
    try:
        t=Q(s)
    except ZeroDivisionError as err:
        raise ValueError('denominator') from err
    need(str(t)==s and t>=0)
    return t


def supports(legal,cap):
    tables=[{} for i in range(16)]
    for (d,g),(_,gap,_) in legal.items():
        if cap is None or max(gap)<=cap:
            tables[d][g]=tuple(gap)
    need(all(tables))
    return tables


def upper(t,mask,eps,plan):
    need(type(plan) is list and len(plan)==2)
    risks=[]
    peak=0
    for b,support in enumerate(plan):
        avg=[Q(0)]*7
        total=Q(0)
        seen=set()
        for raw,v in support:
            g=graph(raw)
            p=q(v)
            need(g in t and g not in seen and p>0)
            seen.add(g)
            total+=p
            for j,gap in enumerate(t[g]):
                avg[j]+=p*gap
                if eps>0 or bool(mask&(1<<j))==(b==0):
                    peak=max(peak,gap)
        need(total==1)
        risks.append(avg)
    worst=Q(0)
    for j in range(7):
        a,b=risks if mask&(1<<j) else risks[::-1]
        worst=max(worst,a[j]+eps*max(0,b[j]-a[j]))
    return worst,peak


def lower(t,mask,eps,dual):
    # Add costs of the least expensive admissible response to each message
    # under the given common distribution of (panel, channel).
    total=Q(0)
    events={}
    for j,e,p in dual:
        flip=q(e)
        prob=q(p)
        need(integer(j) and j<7 and flip in (0,eps) and prob>0 and (j,flip) not in events)
        events[j,flip]=prob
        total+=prob
    need(total==1)
    value=0
    for b in (0,1):
        def expected(row):
            z=0
            for (j,err),mass in events.items():
                true=int((mask&(1<<j))==0)
                z+=mass*row[j]*(err if true!=b else 1-err)
            return z
        value+=min(map(expected,t.values()))
    return value


def entry(t,mask,eps,r):
    u,h=upper(t,mask,eps,r["plan"])
    need(q(r["value"])==u==lower(t,mask,eps,r["dual"]))
    need(integer(r["peak"]) and r["peak"]==h)
    return u,h


def search(tables,r):
    mask=r["mask"]
    need(integer(mask) and mask in BITS)
    need([z[0] for z in r["cuts"]]==list(BITS))
    target=q(r["value"])
    for m,d,v,certificate in r["cuts"]:
        need(integer(m) and integer(d) and d<16)
        need(lower(tables[d],m,EPS,certificate)==q(v)>=target)
    vals=[entry(t,mask,EPS,z)[0] for t,z in zip(tables,r["records"],strict=True)]
    need(max(vals)==target)
    return target


def frontier(legal,mask,levels):
    prev=None
    nxt=30
    for i,z in enumerate(levels):
        lo,hi=z["low"],z["high"]
        val=q(z["value"])
        need(integer(lo) and lo==nxt and (prev is None or val<prev))
        need((hi is None)==(i==len(levels)-1))
        if hi is not None:
            need(integer(hi) and hi>=lo)
            nxt=hi+1
        d,certificate=z["cut"]
        need(integer(d) and d<16)
        need(lower(supports(legal,hi)[d],mask,EPS,certificate)==val)
        risks=[upper(t,mask,EPS,plan)[0] for t,plan in zip(supports(legal,lo),z["plans"],strict=True)]
        need(max(risks)==val)
        prev=val
    return prev


def audit(a,b,c):
    data=original()
    prior=json.loads((ROOT/"available_offer.json").read_bytes())
    deviations=verify(prior,data)
    need(a["order"]==b["order"]==c["order"]==list(data))
    need(a["classes"]==[25,102] and b["error"]==c["error"]=="1/10")
    need(len(a["cases"])==24 and len(b["cases"])==len(c["cases"])==2)
    checked=0
    levels=0
    for e in (0,1):
        legal=table(data,prior,e)
        need(not all(any(max(y)<=29 for (s,g),(_,y,_) in legal.items() if s==d)
                     for d in range(16)))
        for h,cap in enumerate((None,30)):
            tables=supports(legal,cap)
            prev=0
            for j,text in enumerate(RATE):
                rec=a["cases"][12*e+6*h+j]
                need((rec["cost"],rec["cap"],rec["error"])==(e,cap,text))
                vals=[entry(t,25,q(text),r) for t,r in zip(tables,rec["records"],strict=True)]
                value=q(rec["value"])
                need(prev<=value==max(z[0] for z in vals))
                need(rec["peak"]==max(z[1] for z in vals))
                need(rec["worst"]==[i for i,z in enumerate(vals) if z[0]==value])
                prev=value
                checked+=len(vals)
        bc,cc=b["cases"][e],c["cases"][e]
        need(bc["cost"]==cc["cost"]==e)
        best=search(supports(legal,None),bc["search"])
        need(frontier(legal,bc["search"]["mask"],bc["levels"])==best)
        levels+=len(bc["levels"])
        need([z["cap"] for z in cc["cases"]]==[30,55])
        constrained=[search(supports(legal,z["cap"]),z["search"]) for z in cc["cases"]]
        need(constrained[0]==30 and constrained[1]>best)
        need(max(z["peak"] for z in bc["search"]["records"])==56)
    return dict(noise_states=checked,classifier_cuts=6*63,constant_ranges=levels,
                checked_deviations=sum(deviations))


if __name__=="__main__":
    print(audit(*(json.loads((HERE/f).read_text()) for f in
                  ("noisy_signal.json","signal_budget.json","signal_caps.json"))))
