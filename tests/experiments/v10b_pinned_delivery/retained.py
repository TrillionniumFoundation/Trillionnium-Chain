"""Separate native receipt readiness, delivery and the retained-payload footprint."""
import argparse
from pathlib import Path
import read_frozen as c
from read_frozen import HERE,check,S
import exposure as e


def stats(seq):
    v=sorted(seq)
    return dict(n=len(v),p95=v[(95*len(v)-1)//100],worst=v[-1],sum=sum(v),
                within250=sum(a<=S//4 for a in v),within1000=sum(a<=S for a in v))if v else None


def audit(x):
    tail=x["tail"]
    tape=tail["requests"]
    held={}
    rows=[]
    for due,period,sent,tip,start,end,reply in tape:
        origin=reply[0]
        size=reply[5]
        cost=end-start
        ready_delay=max(0,sent-due)
        dispatch=start-max(due,sent)
        check(dispatch>=0 and cost>0 and ready_delay+dispatch+cost==end-due,"clock identity")
        during=any(y["times"][1]<=due<y["times"][-1]for y in tail["switches"])
        rows.append(dict(period=period,origin=origin,during=during,due=due,start=start,end=end,
                     bytes=size,ready_delay=ready_delay,dispatch=dispatch,copy_and_compare=cost,
                     total=end-due))
        rec=held.setdefault(origin,[sent,end,size])
        check((rec[0],rec[2])==(sent,size),"unique versions")
        rec[1]=max(rec[1],end)
    # [sent, last completion) is the observed lifetime required by this
    # implementation. Exclude channel overhead and transient copies.
    events=sorted((t,sign,n*sign)for a,b,n in held.values()for t,sign in ((a,1),(b,-1)))
    count=peak=mem=peak_mem=0
    for t,delta,b in events:
        count+=delta
        mem+=b
        check(min(count,mem)>=0,"payload sweep")
        peak=max(peak,count)
        peak_mem=max(peak_mem,mem)
    check(count==mem==0 and len(held)*2==len(tape),"final release")
    size=sum(z[2]for z in held.values())
    check(2*size==sum(r["bytes"]for r in rows),"two copies")
    return rows,dict(peak_groups=peak,peak_retained_bytes=peak_mem,distinct_payload_bytes=size,
                     delivered_bytes=2*size,
                     byte_ns=sum(n*(b-a)for a,b,n in held.values()))


def summary(data):
    q={key:stats(r[key]for r in data)for key in ("total","ready_delay","dispatch","copy_and_compare")}
    return dict(**q,worst_request=max(data,key=lambda r:r["total"]),
                released_after_due=sum(r["ready_delay"]>0 for r in data),
                at_change=stats(r["total"]for r in data if r["during"]),
                early=stats(r["total"]for r in data if r["period"]==6),
                late=stats(r["total"]for r in data if r["period"]==8))


def measure(row,checker):
    name,keep,ms,bill,x,_=row
    tail=x["tail"]
    trace=tail["trace"]
    start=x["rows"][-1][-1]
    check(keep==120 and len(x["rows"])==128 and x["cadence"]==ms*10**6,"workload")
    planned=[r[14]-10*S-j*x["cadence"]for j,r in enumerate(trace)]
    release=[r[14]-r[8]for r in trace]
    binding=max(r[8]-r[7]for r in trace)
    epochs=e.members(x)
    check(len(epochs)==6 and all(a["leave"]>b["qualified"]
          for a,b in zip(epochs,epochs[1:])),"overlapping readers")
    check(tail["served"]>trace[-1][8]+8*S,"observed horizon")
    data,physical=audit(x)
    check(len(data)==100 and max(r["end"]for r in data)<tail["closed"],"actual deliveries")
    ok=max(start,max(planned))<=6*S and binding<=S
    trial=dict(name=name,period_ms=ms,mode=tail["mode"],startup=start,binding=binding,
                worst=max(planned),misses=sum(z>6*S for z in planned),combined=ok,
                worst_from_ready=max(release),late_from_ready=sum(z>6*S for z in release),
                cpu=bill["process_cpu_ns"],wall=bill["elapsed_ns"],peak=bill["service_peak_bytes"],
                copy_bytes=sum(q["copy_bytes"]for q in tail["switches"]),
                observed_until=tail["served"],queries=summary(data),**physical,
                deadlines=[[d,e.exposure(x,d,epochs,True,checker)]for d in (6*S,8*S)])
    return trial,data


def report(rows,source=None):
    checker=None if source is None else e.m.cohort.load(source)
    trials=[]
    groups={}
    for row in rows[2:]:
        item,data=measure(row,checker)
        trials.append(item)
        groups.setdefault(str(item["period_ms"])+"-"+item["mode"],[]).extend(data)
    return dict(trials=trials,pooled={m:summary(a)for m,a in groups.items()},
                production=False,qualification="HOLD_NO_GO")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path)
    p.add_argument("--folder",type=Path,default=HERE/"observations")
    a=p.parse_args()
    print(e.canonical(report(c.collect(a.folder),a.source)).decode())
