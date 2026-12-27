"""Grade additional handoff demand separately from the original timed stream."""
import argparse
from pathlib import Path
import read_change as c
from read_change import S,check,HERE
import delay as m
from delay import e


def trial(row,checker):
    name,keep,ms,bill,x,_=row
    t=x["tail"]
    trace=t["trace"]
    start=x["rows"][-1][-1]
    check(keep==120 and len(x["rows"])==128 and x["cadence"]==ms*10**6,"workload")
    planned=[r[14]-10*S-j*x["cadence"]for j,r in enumerate(trace)]
    released=[r[14]-r[8]for r in trace]
    binding=max(r[8]-r[7]for r in trace)
    epochs=e.members(x)
    check(len(epochs)==6 and all(a["leave"]>b["qualified"]
          for a,b in zip(epochs,epochs[1:])),"overlapping readers")
    check(t["served"]>trace[-1][8]+8*S,"observed horizon")
    data=m.decompose(t,epochs)
    steady=[r for r in data if r["period"]]
    local=[r for r in data if not r["period"]]
    check(len(steady)==100 and len(local)==5,"all demand")
    changes=[]
    for j,(r,q) in enumerate(zip(local,t["switches"],strict=True)):
        h=q["height"]
        due=r["due"]
        check(h==r["origin"]+6 and due==trace[h-129][13],"change anchor")
        check(r["at_height"]==h and r["status"]=="fresh","verified on old handle")
        arrival=due+r["wait"]
        finish=due+r["total"]
        began=q["times"][1]
        qualified=q["times"][4]
        if r["old"]:
            check(r["epoch"]==j+1 and arrival>=began and finish<=q["retired"],"old reader served")
        else:
            check(r["epoch"]==j+2 and arrival>=q["released"],"new reader served")
        changes.append(dict(height=h,old=r["old"],reader=r["epoch"],other_due=r["depth"],
                            clock=due,finish=finish,elapsed=r["total"],waiting=r["wait"],
                            carry=r["carry"],dispatch=r["dispatch"],service=r["service"],
                            qualified_at=qualified,qualified_delay=qualified-due,
                            completed_before_new=finish<=qualified,
                            during_backup=began<=arrival<q["times"][2]))
    ordinary=m.aggregate(steady)
    ordinary.pop("inversions")
    ordinary.pop("displaced")
    qualified=max(start,max(planned))<=6*S and binding<=S
    rec=dict(name=name,period_ms=ms,mode=t["mode"],startup=start,binding=binding,
             worst=max(planned),misses=sum(z>6*S for z in planned),combined=qualified,
             worst_from_ready=max(released),late_from_ready=sum(z>6*S for z in released),
             cpu=bill["process_cpu_ns"],wall=bill["elapsed_ns"],peak=bill["service_peak_bytes"],
             copy_bytes=sum(q["copy_bytes"]for q in t["switches"]),
             observed_until=t["served"],changes=changes,ordinary=ordinary,
             all_inv=sum(r["ahead"]for r in data),local=m.stats(r["total"]for r in local),
             deadlines=[[d,e.exposure(x,d,epochs,True,checker)]for d in (6*S,8*S)])
    return rec,steady,local


def pooled(rows):
    live=[z["total"]for r in rows for z in r[1]]
    local=[z["total"]for r in rows for z in r[2]]
    changed=[x for r in rows for x in r[0]["changes"]]
    return dict(ordinary=m.stats(live),handoff=m.stats(local),
                retiring=sum(x["old"]for x in changed),
                before_new=sum(x["completed_before_new"]for x in changed),
                opening_and_delivery=sum(r[0]["combined"]for r in rows))


def report(rows,source=None):
    checker=None if source is None else e.m.cohort.load(source)
    slots={}
    observed=[]
    for row in rows[2:]:
        r=trial(row,checker)
        observed.append(r[0])
        slots.setdefault(str(r[0]["period_ms"])+"-"+r[0]["mode"],[]).append(r)
    grouped={k:pooled(v)for k,v in slots.items()}
    adjacent=[]
    for i in range(0,len(observed)-1,2):
        a,b=observed[i:i+2]
        order=a["mode"]
        if order=="serve":
            a,b=b,a
        check(a["mode"]=="copy"and b["mode"]=="serve"and a["period_ms"]==b["period_ms"],"pair")
        adjacent.append(dict(first=order,ms=a["period_ms"],
            deltas=[y["elapsed"]-x["elapsed"]for x,y in zip(a["changes"],b["changes"],strict=True)],
            ordinary_p95=b["ordinary"]["total"]["p95"]-a["ordinary"]["total"]["p95"],
            block_max=b["worst"]-a["worst"],cpu=b["cpu"]-a["cpu"]))
    return dict(trials=observed,pooled=grouped,pairs=adjacent,production=False,qualification="HOLD_NO_GO")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path)
    p.add_argument("--folder",type=Path,default=HERE/"observations")
    a=p.parse_args()
    print(e.canonical(report(c.collect(a.folder),a.source)).decode())
