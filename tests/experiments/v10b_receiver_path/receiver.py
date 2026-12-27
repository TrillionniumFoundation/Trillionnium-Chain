"""Evaluate measured receiver intervals with a fixed producer and fixed reply order."""
from fractions import Fraction
from pathlib import Path
import sys
import argparse
import json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_double_receipts"))
import read_horizon as c
from read_horizon import check
S=10**9


def split(x):
    t=x["tail"]
    changes={h["height"]:h for h in t["switches"]}
    prev=x["rows"][-1][-1]
    result=[]
    for j,r in enumerate(t["trace"]):
        ready=r[8]
        start=max(ready,prev)
        plan=10*S+j*x["cadence"]
        check(start<=r[9] and plan<=r[6],"causal order")
        pieces=dict(release=r[6]-plan,prepare=r[7]-r[6],binding=ready-r[7],
                    queue=start-ready,dispatch=r[9]-start,check=r[10]-r[9],
                    admit=r[11]-r[10],activate=r[12]-r[11],answer=r[13]-r[12])
        if r[0] in changes:
            h=changes[r[0]]
            a,b,d,e,f=h["times"]
            g=h["restored"]
            seg=[b-a,d-b,e-d,g-e,f-g,h["released"]-f]
            check(min(seg)>0 and r[13]<=a<h["released"]<=r[14],"handoff order")
        else:
            seg=[0]*6
        names=["checkpoint","backup","open","restore","confirm","retire"]
        pieces.update(zip(names,seg))
        pieces["other"]=r[14]-r[13]-sum(seg)
        check(min(pieces.values())>=0 and sum(pieces.values())==r[14]-plan,"delay identity")
        result.append(dict(h=r[0],due=plan,ready=ready,base=start,work=r[14]-start,
                           finish=r[14],parts=pieces,change=sum(seg)))
        prev=r[14]
    return result


def reductions(segments,field):
    result=[]
    for z in segments:
        value=z["change"]if field=="change"else z["parts"][field]
        check(0<=value<=z["work"],"within segment")
        result.append(value)
    return result


def constraints(segments,tape,budget):
    # Shift each order-preserving deadline back through all later responses.
    # A handoff starts strictly after the reply has been given to the worker.
    due=[z["due"]+6*S for z in segments]
    tags=[["block",z["h"]]for z in segments]
    limit=None
    tag=None
    for request in reversed(tape):
        target,extra,sent,tip,start,end,reply=request
        i=reply[1]-segments[0]["h"]
        row=segments[i]
        check(row["h"]==reply[1] and row["base"]<=sent<=row["finish"]-row["change"],
              "reply transfer")
        own=target+budget
        if limit is None or own<=limit:
            limit=own
            tag=["reply",reply[0],extra]
        limit-=end-start
        if limit<target:
            return None,dict(request=tag,origin=reply[0],extra=extra,unavoidable=target-limit)
        # Compare predecessor completion to this upper bound less the
        # prefix of the current service. Keep the current handoff intact.
        cutoff=limit-(sent-row["base"])
        if row["ready"]>cutoff:
            return None,dict(request=tag,height=row["h"],unavoidable=row["ready"]-cutoff)
        if i and cutoff<due[i-1]:
            due[i-1]=cutoff
            tags[i-1]=tag
    return list(zip(due,tags)),None


def minimum(segments,savings,deadlines):
    # All intervals ending in each block. Sums include the endpoint itself.
    required=Fraction(0)
    witness=None
    for end,(limit,tag) in enumerate(deadlines):
        work=0
        reducible=0
        for start in range(end,-1,-1):
            work+=segments[start]["work"]
            reducible+=savings[start]
            excess=segments[start]["ready"]+work-limit
            if excess<1:
                continue
            if not reducible or excess>reducible or excess>required*reducible:
                witness=dict(first=segments[start]["h"],last=segments[end]["h"],tag=tag,
                             excess=excess,removable=reducible)
                if excess>reducible:
                    return None,witness
                required=Fraction(excess,reducible)
    return required,witness


def replay(seg,save,tape,rate):
    end=0
    starts=[]
    finishes=[]
    for r,a in zip(seg,save,strict=True):
        start=max(end,r["ready"])
        starts.append(start)
        end=start+r["work"]-a*rate
        finishes.append(end)
    reads=[]
    end=0
    for target,extra,sent,tip,start,done,reply in tape:
        i=reply[1]-seg[0]["h"]
        shifted=starts[i]+sent-seg[i]["base"]
        end=max(end,shifted,target)+(done-start)
        reads.append(end-target)
    return finishes,reads


def describe(f):
    return [f.numerator,f.denominator]if f is not None else None


def profile(seg):
    parts=[r["parts"]for r in seg]
    sums={k:sum(z[k] for z in parts)for k in parts[0]}
    return dict(blocks=len(seg),by_part=sums,changes=sum(r["change"]for r in seg),
                wall=sum(r["work"]for r in seg),
                binding_misses=sum(r["binding"]>S for r in parts),
                over=sum(r["finish"]-r["due"]>6*S for r in seg),
                after_ready=sum(r["finish"]-r["ready"]>6*S for r in seg),
                worst=max(r["finish"]-r["due"]for r in seg))


def plan(x):
    seg=split(x)
    tape=x["tail"]["requests"]
    observations=[r["finish"]for r in seg]
    results=[]
    for key in ["restore","open","change"]:
        save=reductions(seg,key)
        actual,reads=replay(seg,save,tape,0)
        check(actual==observations and all(a<=b[5]-b[0]for a,b in zip(reads,tape,strict=True)),
              "measured block finish and earliest queue")
        free,fast=replay(seg,save,tape,1)
        gaps=[z-r["due"]for z,r in zip(free,seg,strict=True)]
        possible=[]
        for budget in (None,S//4,S):
            limits,initial=constraints(seg,tape if budget else [],budget)
            rate,witness=minimum(seg,save,limits)if limits else (None,initial)
            if rate is not None:
                end,r=replay(seg,save,tape,rate)
                check(all(z-v["due"]<=6*S for z,v in zip(end,seg,strict=True))and
                      (not budget or max(r)<=budget),"attained minimum")
                if rate>0:
                    earlier=rate-Fraction(1,rate.denominator+1)
                    end1,r1=replay(seg,save,tape,earlier)
                    check(any(z-v["due"]>6*S for z,v in zip(end1,seg,strict=True))or
                          (budget and max(r1)>budget),"smaller fails")
            else:
                check(max(gaps)>6*S or (budget and max(fast)>budget),"infeasible")
            possible.append(dict(budget=budget,fraction=describe(rate),witness=witness))
        results.append(dict(field=key,zero_cost_peak=max(gaps),late=sum(z>6*S for z in gaps),
                            zero_cost_read_peak=max(fast),limits=possible))
    return dict(first=profile(seg[:80]),second=profile(seg[80:])if len(seg)>80 else None,
                full=profile(seg),sensitivity=results,
                actual_read_peak=max(a[5]-a[0]for a in tape),earliest_peak=max(reads),
                handoffs=[dict(height=r["h"],total=r["change"],open=r["parts"]["open"],
                               restore=r["parts"]["restore"]) for r in seg if r["change"]])


def report(rows):
    return dict(trials=[dict(name=name,period_ms=ms,**plan(x))for name,k,ms,t,x,d in rows],
                conditional=True,production=False,qualification="HOLD_NO_GO")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--folder",type=Path,default=c.HERE/"observations")
    print(json.dumps(report(c.collect(p.parse_args().folder)),sort_keys=True,separators=(",",":")))
