"""Audit scheduled repeated reads using one service clock including the observed tail."""
import argparse
import json
from pathlib import Path
import read_timed as c
from read_timed import HERE,check,S
import exposure as e


def stats(values):
    x=sorted(values)
    if not x:
        return None
    return dict(n=len(x),p95=x[(95*len(x)-1)//100],worst=x[-1],
                within250=sum(t<=S//4 for t in x),within1000=sum(t<=S for t in x),
                total=sum(x))


def decompose(tape,epochs):
    cuts=tape["switches"]
    previous=0
    data=[]
    rank=sorted((r[0],r[1],r[6][0])for r in tape["requests"])
    for i,(due,period,epoch,old,start,end,reply)in enumerate(tape["requests"]):
        origin,h=reply[:2]
        running=e.live(epochs,start)
        check(running.get(f"r{epoch}")==h,"reader served from its own view")
        ready=e.live(epochs,due)
        fresh=any(z>=origin+6 for z in ready.values())
        changes=[r["height"]for r in cuts if r["times"][1]<=due<r["times"][-1]]
        check(len(changes)<=1,"changes disjoint")
        lag=max(previous-due,0)
        dispatch=start-max(previous,due)
        service=end-start
        total=end-due
        depth=sum(x[0]<=due<x[5]for x in tape["requests"])-1
        ahead=sum(r[0]<due for r in tape["requests"][i+1:])
        displaced=rank[i]!=(due,period,origin)
        check(lag+dispatch+service==total and min(lag,dispatch)>=0 and service>0 and
              depth>=0,"delay identity")
        phase="change"if changes else "steady"
        row=dict(period=period,origin=origin,due=due,depth=depth,carry=lag,dispatch=dispatch,
                 service=service,wait=start-due,total=total,old=old,phase=phase,epoch=epoch,
                 displaced=displaced,ahead=ahead,change=changes[0]if changes else None,at_height=h,
                 status="fresh"if fresh else "behind"if ready else "absent")
        data.append(row)
        previous=end
    check(max(row["due"]for row in data)==tape["trace"][-1][8]+8*S<tape["served"],"tail")
    return data


def aggregate(data):
    def group(key,value):
        return stats(r["total"]for r in data if r[key]==value)
    p={k:stats(r[k]for r in data)for k in ["carry","dispatch","service","wait","total"]}
    p.update(displaced=sum(r["displaced"]for r in data),inversions=sum(r["ahead"]for r in data),
             depth=max(r["depth"]for r in data),peak=max(data,key=lambda r:r["total"]),
             old=group("old",True),during=group("phase","change"),steady=group("phase","steady"),
             handled_during=sum(r["old"]and r["phase"]=="change"for r in data),
             absent=group("status","absent"),behind=group("status","behind"),
             fresh=group("status","fresh"),six=group("period",6),eight=group("period",8))
    return p


def measure(row,checker):
    x=row[4]
    t=x["tail"]
    mode=t["mode"]
    proxy=dict(x,tail=dict(t,mode="copy"))if mode=="serve"else x
    projected=(*row[:4],proxy,*row[5:])
    base=e.measure(projected,checker)
    base.update(mode=mode,observed_until=t["served"])
    for d,tail,facts in base["deadlines"]:
        if tail:
            check(not facts["after_end"] and t["served"]>t["trace"][-1][8]+d,"measured horizon")
    data=decompose(t,e.members(x))
    return dict(**base,queries=aggregate(data)),data


def report(rows,source=None):
    checker=None if source is None else e.m.cohort.load(source)
    trials=[]
    groups={}
    for row in rows[3:]:
        item,data=measure(row,checker)
        trials.append(item)
        groups.setdefault(item["mode"],[]).extend(data)
    return dict(trials=trials,pooled={m:aggregate(a)for m,a in groups.items()},
                production=False,qualification="HOLD_NO_GO")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path)
    p.add_argument("--folder",type=Path,default=HERE/"observations")
    a=p.parse_args()
    print(e.canonical(report(c.collect(a.folder),a.source)).decode())
