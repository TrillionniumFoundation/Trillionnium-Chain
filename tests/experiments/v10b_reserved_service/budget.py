"""Account for every request on both clocks, including postponed work."""
import argparse
from bisect import bisect_right
from pathlib import Path
import sys

import verify_reserved as v
from verify_reserved import SECOND,D,ITEM,SWITCH,PRODUCTION,check
import service as fifo


def envelope(costs,limits,ack,plan,start,ready,deadline):
    n=len(plan)
    waits=fifo.replay(ready,costs)
    ideal=fifo.replay(plan,costs)
    bound=[]
    for i in range(n):
        # At release the prior confirmed prefix ends at ack[i] (exclusive index).
        j=ack[i]
        check(0<=j<=i and (j==0 or ready[j-1]+waits[j-1]<=start[i]),"causal ack")
        check(plan[i]<=start[i]<=ready[i],"request order")
        cap=sum(limits[j:i+1])
        ok=all(costs[k]<=limits[k] for k in range(j,i+1))
        production=ready[i]-start[i]
        promise=start[i]+PRODUCTION+cap<=plan[i]+deadline
        if ok:
            check(waits[i]<=cap,"FIFO reservation proof")
            if promise and production<=PRODUCTION:
                check(ready[i]+waits[i]<=plan[i]+deadline,"combined planned-start promise")
        check(ideal[i]<=ready[i]+waits[i]-plan[i],"fixed-cost immediate production lower bound")
        bound.append((cap,ok,production,promise,waits[i],ideal[i]))
    return bound


def ex_ante(upper,budget,release_allowance):
    # Every release upper bound is its request time plus all-in delay B.
    available=budget-release_allowance
    gap=fifo.spacing(upper,available)
    if gap is None:
        return None
    def worst(interval):
        return max(fifo.replay([i*interval for i in range(len(upper))],upper))+release_allowance
    check(worst(gap)<=budget and (gap==0 or worst(gap-1)>budget),"tight envelope gap")
    return gap


def calibrated():
    rows=fifo.v.read(fifo.v.HERE/"observations")
    simple=[]
    checkpoint=[]
    production=[]
    for name,x in rows.items():
        if name=="smoke":
            continue
        t,r,w,y=fifo.trace(x)
        simple.extend(w[:6]+w[7:])
        checkpoint.append(w[6])
        production.extend(row[8]-row[6] for row in t)
    return dict(prior_ordinary_ns=max(simple),prior_switch_ns=max(checkpoint),
                prior_production_ns=max(production),calibration_queries=len(production))


def analyze(x,meta):
    n=len(x["rows"])
    tail=x["tail"]
    rows,ready,costs,waits=fifo.trace(x)
    raw=tail["bookings"]
    due=[b[0] for b,_ in raw]
    start=[r[6] for r in rows]
    end=[r[14] for r in rows]
    limits=v.costs(n,n+len(rows))
    ack=[b[3]-n for b,_ in raw]
    pending=[b[2]-n for b,_ in raw]
    model=envelope(costs,limits,ack,due,start,ready,D)
    peak_ready=[]
    peak_request=[]
    for i,r in enumerate(rows):
        b,tick=raw[i]
        cap,ok,p,flag,w,ideal=model[i]
        check(b[4]==cap and w==waits[i],"observed cost equality")
        q=bisect_right(end,r[8])
        peak_ready.append(i+1-q)
        peak_request.append(i+1-bisect_right(end,due[i]))
        check(end[i]-due[i]==b[1]-due[i]+start[i]-b[1]+p+w,"complete elapsed partition")
        check(i+1-q<=i+1-ack[i],"held work is reserved")
    count=len(rows)
    late=[e-p for e,p in zip(end,due,strict=True)]
    positives=rows[-1][15]
    scale=meta["ticks_per_s"]
    half=count//2
    cuts=[]
    for p in tail["progress"]:
        entry,leave,closed,reopened,valid=p["times"]
        cuts.append(dict(version=p["version"],bytes=p["bytes"],write_and_precheck_ns=leave-entry,
                         drop_reopen_ns=reopened-leave,read_check_ns=valid-reopened,
                         total_ns=valid-entry,arrivals=sum(leave<=r<valid for r in ready)))
    cpu_ns=lambda ticks:round(ticks*SECOND/scale)
    elapsed=end[-1]-due[0]
    cost=cpu_ns(raw[-1][1]-x["prefix_cpu"])
    rate=lambda span:round(positives*SECOND/span,6)
    check(positives==count//16*2560 and all(r[0]==n+1+i for i,r in enumerate(rows)),"entire offered load")
    ceiling=ex_ante(limits,D,PRODUCTION)
    all_in=max(r-p for r,p in zip(ready,due))
    viable=ceiling is not None and x["cadence"]>=ceiling
    met=viable and all_in<=PRODUCTION and all(w<=l for w,l in zip(costs,limits))
    if met:
        check(max(late)<=D,"robust planned admission")
    reviews=[(i,q) for i,row in enumerate(rows) for q in row[16] if q[3]]
    check(sum(q[4] for _,q in reviews)==positives and len(reviews)==count//16*10,
          "one positive reply per live transfer")
    planned_on_time=sum(q[4] for i,q in reviews if late[i]<=D)
    ready_on_time=sum(q[4] for i,q in reviews if waits[i]<=D)
    max_to_positive=max(end[i]-due[q[0]-n-1] for i,q in reviews)
    periods=[]
    for p in (0,half):
        s=slice(p,p+half)
        periods.append(dict(count=half,service_ns=sum(costs[s]),plan_late=sum(t>D for t in late[s]),
            ready_late=sum(t>D for t in waits[s]),end_backlog_ns=waits[p+half-1],
            empty_start_spacing_ns=fifo.spacing(costs[s],D),
            period_cpu_ns=cpu_ns(raw[p+half-1][1]-(raw[p-1][1] if p else x["prefix_cpu"]))))
    return dict(admissible_spacing_ns=ceiling,robust_plan_eligible=viable,robust_conditions_met=met,
        max_request_to_ready_ns=all_in,requests_over_allowance=sum(r-p>PRODUCTION for r,p in zip(ready,due)),
        planned_on_time_positives=planned_on_time,release_on_time_positives=ready_on_time,
        planned_on_time_rate=round(planned_on_time*SECOND/elapsed,6),max_request_to_positive_ns=max_to_positive,
        offered=count,executed=len(end),dropped=0,live_positives=positives,all_distinct=tail["distinct"],
        prefix_ns=x["rows"][-1][-1],first_due_ns=due[0],last_due_ns=due[-1],first_ready_ns=ready[0],
        last_ready_ns=ready[-1],last_end_ns=end[-1],interval_ns=x["cadence"],gate=x["gate"],
        service_cap_excess=[i+n+1 for i,(w,u) in enumerate(zip(costs,limits)) if w>u],
        production_cap_excess=[i+n+1 for i,b in enumerate(model) if b[2]>PRODUCTION],
        conditional_rows_failed=sum(not b[1] for b in model),ordinary_max_ns=max(w for u,w in zip(limits,costs) if u==ITEM),
        switched_max_ns=max(w for u,w in zip(limits,costs) if u>ITEM),startup_before_release=x["rows"][-1][-1]<=ready[0],
        max_production_ns=max(b[2] for b in model),waited_for_ack=sum(p<q for p,q in zip(pending,ack)),
        max_outstanding_released=max(peak_ready),max_outstanding_planned=max(peak_request),
        release_reservation_fits=sum(b[0]<=D for b in model),planned_reservation_fits=sum(b[3] for b in model),
        actual_release_plus_reservation_fits_plan=sum(ready[i]+b[0]<=due[i]+D for i,b in enumerate(model)),
        total_producer_delay_ns=sum(start[i]-due[i] for i in range(count)),
        max_producer_delay_ns=max(start[i]-due[i] for i in range(count)),
        total_booking_ns=sum(b[-1]-b[1] for b,_ in raw),
        max_booking_ns=max(b[-1]-b[1] for b,_ in raw),
        max_lag_ready_ns=max(waits),max_lag_plan_ns=max(late),
        late_ready=fifo.counts(waits),late_plan=fifo.counts(late),late_instant_production=fifo.counts([b[-1] for b in model]),
        schedule_to_last_ns=elapsed,rate_planned=rate(elapsed),rate_released=rate(end[-1]-ready[0]),
        prefix_cpu_ns=cpu_ns(x["prefix_cpu"]-x["first_cpu"]),service_cpu_ns=cost,
        live_cpu_us_per_new=round(cost/1000/positives,3),full_process_cpu_ns=meta["runs"][0]["cpu_ns"],
        full_process_wall_ns=meta["runs"][0]["wall_ns"],tick_hz=scale,
        period=periods,handovers=cuts,required_fixed_release_ns=fifo.spacing(costs,D),
        final_recheck_ns=tail["checked"]-end[-1])


def report(folder):
    samples=v.read(folder)
    data={name:analyze(*obj) for name,obj in samples.items()}
    return v.compact(dict(calibration=calibrated(),service_ns=ITEM,handover_extra_ns=SWITCH,deadline_ns=D,
                          preparation_ns=PRODUCTION,stages=data))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",nargs="?",type=Path,default=v.HERE/"observations")
    sys.stdout.buffer.write(report(p.parse_args().folder))
