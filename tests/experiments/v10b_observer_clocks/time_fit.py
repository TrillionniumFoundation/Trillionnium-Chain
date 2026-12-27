"""Bound additive clock fits at the sampled native host events only."""
import argparse
from pathlib import Path
import json
import collect_clock as c
from collect_clock import check,HERE
S=10**9
LIMIT=120
PHASES=("source-admit","source-activate","reader-admit","reader-activate","answer")


def fit(bounds):
    """Integer minimum slack and offset interval for inclusive ranges."""
    check(bounds and all(a<=b for a,b in bounds),"sample ranges")
    lo=max(a for a,b in bounds)
    hi=min(b for a,b in bounds)
    slack=max(0,(lo-hi+1)//2)
    left=lo-slack
    right=hi+slack
    check(left<=right and (not slack or left+1>right-1),"minimum enlargement")
    return dict(slack=slack,offset_low=left,offset_high=right,
                lower_index=next(i for i,z in enumerate(bounds)if z[0]==lo),
                upper_index=next(i for i,z in enumerate(bounds)if z[1]==hi))


def model(points,n,ms):
    # For tick t relative to the prefix and slope 10000/ms, seek an
    # additive numerator k with t*ms = 10000*x + k, for x in [a,b].
    out={}
    for speed in sorted({10000,ms}):
        f=fit([(10*(h-n)*S*speed-10000*b,10*(h-n)*S*speed-10000*a)
               for name,h,a,b,w in points])
        f.update(denominator=speed,numerator=10000,ceil_slack_ns=(f["slack"]+speed-1)//speed)
        out[str(speed)]=f
    return out


def projection(samples,n,ms):
    rows=[r for r in samples if r[0]in {k+"-before"for k in PHASES}]
    groups={}
    for phase in PHASES:
        active=[r for r in rows if r[0]==phase+"-before"]
        check(active,"observed phase")
        # Conditional wall reinterpretation starts from the already
        # retained prefix's declared timestamp at the begin sample.
        late=[]
        for _,h,a,b,w in active:
            excess=10*(h-n)-w//S-LIMIT
            if excess>0:
                late.append((h,excess))
        groups[phase]=dict(observations=len(active),would_defer=len(late),
                           first_height=late[0][0]if late else None,
                           maximum_excess=max([0]+[k for h,k in late]),
                           fit=model(active,n,ms))
    return dict(count=len(rows),all_phases=model(rows,n,ms),groups=groups)


def trial(row):
    name,k,ms,bill,x,_=row
    n=len(x["rows"])
    t=x["tail"]
    clocks=t["clocks"]
    trace=t["trace"]
    check(len(trace)in (16,80)and x["cadence"]==ms*10**6,"workload")
    width=[b-a for mark,h,a,b,w in clocks]
    offsets=[(w-b,w-a)for mark,h,a,b,w in clocks]
    meters=projection(clocks,n,ms)
    count=len(trace)
    check(meters["count"]==count*4+20*(count//16),"all relevant call starts")
    check(len(clocks)==2*meters["count"]+5*len(t["switches"])+6,"all markers")
    costs=[r[14]-10*S-j*x["cadence"] for j,r in enumerate(trace)]
    return dict(name=name,n=n,k=k,period_ms=ms,samples=len(clocks),calls=meters,
                widest_ns=max(width),last_wall_ns=clocks[-1][-1],
                wall_steps_down=sum(a[-1]>b[-1]for a,b in zip(clocks,clocks[1:])),
                wall_fit=fit(offsets),final_recheck_ns=t["checked"],
                handoffs=len(t["switches"]),startup=x["rows"][-1][-1],max_planned=max(costs),
                wait_excess=sum(v>6*S for v in costs),binding=max(r[8]-r[7]for r in trace),
                wall_ns=bill["elapsed_ns"],cpu_ns=bill["process_cpu_ns"],peak_bytes=bill["service_peak_bytes"])


def report(rows):
    return dict(trials=[trial(row)for row in rows],limit_seconds=LIMIT,
                unit_clock_installed=False,production=False,qualification="HOLD_NO_GO")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--folder",type=Path,default=HERE/"observations")
    a=p.parse_args()
    print(json.dumps(report(c.collect(a.folder)),sort_keys=True,separators=(",",":")))
