"""Exact finite FIFO thresholds and independent observations of production, backlog and handover."""
import argparse
from bisect import bisect_right
from pathlib import Path
import sys
from statistics import median

import verify_stream as v
from verify_stream import check,SECOND


def replay(releases,costs):
    end=0
    delays=[]
    for r,w in zip(releases,costs,strict=True):
        end=max(r,end)+w
        delays.append(end-r)
    return delays


def spacing(costs,deadline):
    # T must satisfy sum(w[i..j]) - (j-i)*T <= D for every pair.
    if max(costs)>deadline:
        return None
    required=0
    for i in range(len(costs)):
        elapsed=costs[i]
        for j in range(i+1,len(costs)):
            elapsed+=costs[j]
            gap=j-i
            required=max(required,(elapsed-deadline+gap-1)//gap)
    return required


def trace(x):
    rows=x["tail"]["trace"]
    ends=[r[14] for r in rows]
    releases=[r[8] for r in rows]
    prev=[x["rows"][-1][-1]]+ends[:-1]
    check(prev[0]<releases[0],"backlog complete before live arrivals")
    service=[r[14]-max(r[8],p) for r,p in zip(rows,prev,strict=True)]
    expected=replay(releases,service)
    check(expected==[r[14]-r[8] for r in rows],"exact arrival recurrence")
    return rows,releases,service,expected


def counts(delays):
    return {str(d):sum(t>d*SECOND for t in delays) for d in (6,8)}


def measures(x):
    rows,release,work,elapsed=trace(x)
    n=len(x["rows"])
    ages=[]
    at_tip={r[0]:r[14] for r in rows}
    for row in rows:
        for q in row[16]:
            if q[3]:
                ages.append(row[14]-at_tip[q[0]])
    check(len(ages)==len(rows)//16*10,"all newly confirmed batches")
    cuts=x["tail"]["progress"]["times"]
    done=[r[14] for r in rows]
    held=[(j+1-bisect_right(done,r[8])) for j,r in enumerate(rows)]
    retained=[sum(p[2] for p in rows[bisect_right(done,r[8]):j+1]) for j,r in enumerate(rows)]
    check(sum(held)>=len(rows),"positive release-to-read stock")
    bounds={}
    for d in (6,8):
        t=spacing(work,d*SECOND)
        if t is not None:
            test=lambda gap:max(replay([i*gap for i in range(len(rows))],work))
            check(test(t)<=d*SECOND and (t==0 or test(t-1)>d*SECOND),"spacing boundary")
        bounds[str(d)]=t
    stamp=x["rows"][-1][-1]
    return dict(startup_ns=stamp,startup_late=[d for d in (6,8) if stamp>d*SECOND],
                last_height=n+len(rows),first_ready_ns=release[0],last_ready_ns=release[-1],
                final_service_ns=done[-1],end_recheck_ns=x["tail"]["checked"],
                producer_span_ns=release[-1]-release[0],live_service_span_ns=done[-1]-release[0],
                distinct_new=rows[-1][15],distinct_total=x["tail"]["distinct"],
                peak_held_packets=max(held),peak_held_bytes=max(retained),
                released_during_switch=sum(cuts[1]<=r<cuts[-1] for r in release),
                switch_ns=cuts[-1]-cuts[0],owner_gap_ns=cuts[-1]-cuts[1],
                application_bytes=x["tail"]["progress"]["bytes"],max_binding_ns=max(r[8]-r[7] for r in rows),
                max_dispatch_ns=max(r[9]-r[8] for r in rows),max_elapsed_ns=max(elapsed),
                median_elapsed_ns=median(elapsed),late=counts(elapsed),required_equal_spacing_ns=bounds,
                new_positive_lag_ns=sorted(ages),live_cost_ns=work,
                new_positive_per_second=round(rows[-1][15]*SECOND/(done[-1]-release[0]),6),
                matched_first_16_ns=done[15]-release[0],matched_first_16_peak_ns=max(elapsed[:16]))



def crossing(lo,hi,delta):
    # lo,hi are offsets from the first release after removing six requested intervals.
    check(lo<hi,"positive handover interval")
    return (delta-hi)//6+1,(delta-lo)//6


def switch_window(x):
    r=x["tail"]["trace"]
    j=x["cadence"]
    a=x["tail"]["progress"]["times"]
    due=r[0][8]+6*SECOND
    lo=a[1]-r[0][8]-6*j
    hi=a[4]-r[0][8]-6*j
    left,right=crossing(lo,hi,6*SECOND)
    check((left<=j<=right)==(a[1]<=due<a[4]),"exact leave window")
    return dict(first_release_cost_ns=r[0][8]-r[0][6],launch_error_ns=r[6][6]-r[0][6]-6*j,
                offsets_ns=[lo,hi],interval_ns=[left,right],delta_minus_leave_ns=due-a[1],
                delta_minus_reopen_ns=due-a[3],requalification_minus_delta_ns=a[4]-due,inside=left<=j<=right)

def report(folder):
    data=v.read(folder)
    groups={stage:measures(x) for stage,x in data.items()}
    r=data["edge"]["cadence"]
    reproduces=(r==groups["busy"]["required_equal_spacing_ns"]["6"])
    contrasts={}
    frozen=trace(data["busy"])[2]
    ideal=[i*r for i in range(len(frozen))]
    for mode in ("edge","edge2","edge3"):
        check(r==data[mode]["cadence"],"same pinned production start interval")
        _,actual,work,observed=trace(data[mode])
        trials={"equal_spacing_frozen":replay(ideal,frozen),
                "actual_spacing_frozen":replay(actual,frozen),
                "equal_spacing_observed_work":replay(ideal,work),
                "observed":observed}
        contrasts[mode]={k:dict(max_ns=max(t),late=counts(t)) for k,t in trials.items()}
    windows={mode:switch_window(data[mode]) for mode in ("paced","steady","renew","renew2")}
    fit=[windows[mode]["interval_ns"] for mode in ("paced","steady")]
    common=[max(w[0] for w in fit),min(w[1] for w in fit)]
    interval=data["renew"]["cadence"]
    check(interval==data["renew2"]["cadence"],"replicated planned launch spacing")
    margin=min(min(windows[mode]["delta_minus_leave_ns"]+6*(data[mode]["cadence"]-interval),
                   windows[mode]["requalification_minus_delta_ns"]+6*(interval-data[mode]["cadence"])-1)
               for mode in ("paced","steady"))
    return v.compact(dict(stages=groups,held_out=contrasts,first_cut=windows,fit_intersection_ns=common,
                          fitted_offset_margin_ns=margin,
                          original_threshold_reproduced=reproduces))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",nargs="?",type=Path,default=v.HERE/"observations")
    sys.stdout.buffer.write(report(p.parse_args().folder))
