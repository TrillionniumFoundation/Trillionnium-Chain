"""Compare preserved due times, stock, CPU and conditional bounds on nested horizons."""
import argparse
from bisect import bisect_right
from pathlib import Path
import sys

import verify_horizon as v
import budget as b
from budget import SECOND,D,PRODUCTION,check


def stock(due,released,ends,t):
    offered=bisect_right(due,t)
    sent=bisect_right(released,t)
    done=bisect_right(ends,t)
    check(0<=done<=sent<=offered,"causal stock")
    return [offered,offered-sent,sent-done,done]


def decomposition(rows,cost):
    names=("dispatch","decode_target","admit","activate","state_and_confirm","postcheck_and_switch")
    elapsed={k:0 for k in names}
    for r,w in zip(rows,cost,strict=True):
        stamps=[r[14]-w,*r[9:15]]
        for key,u,z in zip(names,stamps,stamps[1:]):
            check(z>=u,"nonnegative disjoint time")
            elapsed[key]+=z-u
    check(sum(elapsed.values())==sum(cost),"complete service attribution")
    return elapsed


def profile(x,m):
    rows,ready,w,wait=b.fifo.trace(x)
    n=len(x["rows"])
    t=x["tail"]
    due=[p[0] for p,k in t["bookings"]]
    end=[r[14] for r in rows]
    budgets=v.p.costs(n,n+len(rows))
    segments=[]
    nested=[]
    tick=m["ticks_per_s"]
    q=len(rows)//4
    for i in range(0,len(rows),q):
        j=i+q
        s=slice(i,j)
        cap=b.ex_ante(budgets[:j],D,PRODUCTION)
        prod=max(ready[k]-due[k] for k in range(j))
        position=stock(due[:j],ready[:j],end[:j],due[j-1])
        last=stock(due[:j],ready[:j],end[:j],ready[j-1])
        cutoff=stock(due[:j],ready[:j],end[:j],due[j-1]+D)
        deadline=[end[k]-due[k] for k in range(j)]
        declared=x["cadence"]>=cap and prod<=PRODUCTION and all(a<=u for a,u in zip(w[:j],budgets))
        if declared:
            check(max(deadline)<=D,"all robust conditions observed")
        count=rows[j-1][15]
        ontime=sum(ans[4] for k in range(j) if deadline[k]<=D for ans in rows[k][16] if ans[3])
        elapsed=end[j-1]-due[0]
        nested.append(dict(N=j,admissible_spacing_ns=cap,all_in_max_ns=prod,
            all_conditions=declared,max_lag_plan_ns=max(deadline),plan_late=b.fifo.counts(deadline),
            ready_late=b.fifo.counts(wait[:j]),fixed_cost_spacing_ns=b.fifo.spacing(w[:j],D),
            at_last_plan=position,at_last_release=last,at_last_deadline=cutoff,
            plan_drain_ns=deadline[-1],release_drain_ns=wait[j-1],
            on_time_positives=ontime,total_positives=count,observed_span_ns=elapsed,
            rate=round(count*SECOND/elapsed,6),on_time_rate=round(ontime*SECOND/elapsed,6)))
        start=t["bookings"][i-1][1] if i else x["prefix_cpu"]
        cpu=t["bookings"][j-1][1]-start
        peak=max(1+k-bisect_right(end,due[k]) for k in range(i,j))
        trigger=[k+n+1 for k in range(i,j) if w[k]>budgets[k]]
        segments.append(dict(index=i//q+1,mean_service_ns=round(sum(w[s])/q),cpu_ns=round(cpu*SECOND/tick),
            plan_late=sum(a>D for a in deadline[s]),release_late=sum(a>D for a in wait[s]),
            peak_requested=peak,excess_heights=trigger,phase_ns=decomposition(rows[s],w[s])))
    return dict(totals=b.analyze(x,m),horizons=nested,segments=segments)

def comparison(release,cost,due):
    elapsed=b.fifo.replay(release,cost)
    finish=[r+w for r,w in zip(release,elapsed,strict=True)]
    check(all(e>=d for e,d in zip(finish,due)),"no negative planned lag")
    planned=[e-d for e,d in zip(finish,due)]
    timely=sum(256 for i,d in enumerate(planned) if i%16>=6 and d<=D)
    return dict(late_original=b.fifo.counts(planned),late_ready=b.fifo.counts(elapsed),
                final_original_ns=planned[-1],final_ready_ns=elapsed[-1],
                timely=timely,timely_rate=round(timely*SECOND/(finish[-1]-due[0]),6))


def counterfactuals(samples):
    pair=("middle_cap","middle_free")
    campaigns={name:b.fifo.trace(samples[name][0]) for name in pair}
    due=[p[0] for p,tick in samples["middle_cap"][0]["tail"]["bookings"]]
    check(due==[p[0] for p,tick in samples["middle_free"][0]["tail"]["bookings"]],"same due times")
    table=[]
    for source in (*pair,"instant"):
        for service in pair:
            r=due if source=="instant" else campaigns[source][1]
            work=campaigns[service][2]
            z=comparison(r,work,due)
            table.append(dict(release=source,service=service,measured=(source==service),**z))
    # Repeat actual short costs without ever emptying the queue by assumption.
    # The prefix data files are independent of the four new runs.
    _,first,_=v.earlier.recover(v.earlier.HERE/"observations","busy")
    _,second,_=v.p.recover(v.p.HERE/"observations","middle")
    for name,x in [("repeat_prior_80",first),("repeat_prior_160",second)]:
        short=b.fifo.trace(x)[2]
        check(len(due)%len(short)==0,"complete repetitions")
        z=comparison(due,short*(len(due)//len(short)),due)
        table.append(dict(release="instant",service=name,measured=False,**z))
    return table


def report(folder):
    samples=v.read(folder)
    stages={name:profile(x,m) for name,(x,m) in samples.items()}
    return v.compact(dict(plan=v.PLAN,stages=stages,comparisons=counterfactuals(samples)))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path,nargs="?",default=v.HERE/"observations")
    sys.stdout.buffer.write(report(parser.parse_args().folder))
