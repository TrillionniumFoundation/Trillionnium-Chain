"""Disjoint receipt timings and nested owner measurements for adjacent records."""
import argparse
from pathlib import Path
import sys

import coverage_pool as bound
import verify_records as p
from verify_records import check,compact,a
import windows as w
import budget as b

SECOND=b.SECOND
GROUPS=("dense","wider")


def trace(x):
    rows=x["tail"]["trace"]
    startup=x["rows"][-1][-1]
    ready=[r[8] for r in rows]
    reached=[r[14] for r in rows]
    starts=[max(p,r) for p,r in zip([startup]+reached[:-1],ready)]
    costs=[d-s for d,s in zip(reached,starts)]
    effective=[max(startup,r) for r in ready]
    predicted=b.fifo.replay(effective,costs)
    check([t+r for t,r in zip(predicted,effective)]==reached,"assess the real initial stock")
    return rows,ready,costs,[d-r for d,r in zip(reached,ready)]


def measure(x,m):
    r,ready,service,elapsed=trace(x)
    t=x["tail"]
    n=len(x["rows"])
    prefix=x["rows"][-1][-1]
    plan=[p[0] for p,ticks in t["bookings"]]
    end=[row[14] for row in r]
    from_plan=[d-a for d,a in zip(end,plan)]
    denominator=end[-1]-plan[0]
    votes=[(i,a) for i,row in enumerate(r) for a in row[16] if a[3]]
    count=sum(a[4] for i,a in votes)
    timely=sum(a[4] for i,a in votes if from_plan[i]<=b.D)
    timely_ready=sum(a[4] for i,a in votes if elapsed[i]<=b.D)
    check(count==r[-1][15]==len(r)//16*2560 and t["distinct"]==count+n//16*2560,"full denominator")
    rate=lambda num:round(num*SECOND/denominator,6)
    cpu=t["bookings"][-1][1]-x["prefix_cpu"]
    return dict(offered=len(r),realized=len(end),all_positive=count,on_time_positive=timely,
                on_time_released=timely_ready,rate_planned=rate(count),planned_on_time_rate=rate(timely),
                total_confirmations=t["distinct"],late_plan=b.fifo.counts(from_plan),late_ready=b.fifo.counts(elapsed),
                max_lag_plan_ns=max(from_plan),max_lag_ready_ns=max(elapsed),first_ready_ns=ready[0],
                last_ready_ns=ready[-1],schedule_to_last_ns=denominator,raw_service_ns=sum(service),
                service_cpu_ns=round(SECOND*cpu/m["ticks_per_s"]),whole_cpu_ns=m["runs"][0]["cpu_ns"],
                whole_wall_ns=m["runs"][0]["wall_ns"],recheck_ns=t["checked"]-end[-1],
                at_initial_sync=w.stock(plan,ready,end,prefix),at_final_plan=w.stock(plan,ready,end,plan[-1]),
                at_final_release=w.stock(plan,ready,end,ready[-1]),at_final_cut=w.stock(plan,ready,end,plan[-1]+b.D),
                prefix_cpu_ns=round(SECOND*(x["prefix_cpu"]-x["first_cpu"])/m["ticks_per_s"]))


def segment(x,mode,start,end):
    t=x["tail"]
    meter=t["meters"][start:end]
    rows,ready,costs,waits=trace(x)
    due=[book[0] for book,tick in t["bookings"]]
    r=rows[start:end]
    fields=p.v.prior.FIELDS
    count=lambda name:sum(b[fields.index(name)] for z in meter for b in z[3:5])
    owner={name:count(name) for name in fields if name in (
        "record_bytes_observed","packet_bytes_observed","delta_rows_observed","delta_payload_bytes_observed",
        "record_calls","record_hits","record_computations","verify_history_calls","admission_persistence_calls",
        "atomic_calls","record_wall_ns","packet_wall_ns","delta_wall_ns","verify_history_wall_ns",
        "admission_wall_ns","activation_wall_ns","admission_persistence_wall_ns","atomic_wall_ns")}
    heights=[row[0] for row in r]
    calls,offers,miss,equal,shadow=[sum(z[i] for m in meter for z in m[:2]) for i in range(5)]
    potential=sum(3*h-1 for h in heights)
    check(calls==(3*len(meter) if mode else 0) and offers==(potential if mode else 0),"same walk lengths")
    floors=[bound.floor(row[0]) for row in r]
    if mode:
        for row,m,f in zip(r,meter,floors,strict=True):
            check(m[0][2]+m[1][2]>=f,"adjacent miss lower bound")
    saturated=all(v[0]==bound.CAPACITY for m in meter for v in m[5])
    coverage=None
    if mode and saturated:
        # This append-only interval has a constant full record pool in
        # each call. The first and second SQL read of a pair therefore
        # hit together or miss together under the stated assumptions.
        extra=0
        for row,m in zip(r,meter,strict=True):
            for i,max_extra in enumerate(bound.unpaired(row[0])):
                uncached=m[3+i][fields.index("record_computations")]
                remainder=uncached-2*m[i][3]
                check(0<=remainder<=max_extra,"bound on unpaired ordinary misses")
                extra+=remainder
        outside=sum(sum(bound.unpaired(h)) for h in heights)
        coverage=dict(unpaired_calls=outside,unpaired_misses=extra,
                      eligible_rate_limits=bound.ratio_range(sum(floors),outside),
                      above_floor_heights=[row[0] for row,m,f in zip(r,meter,floors,strict=True)
                                           if m[0][3]+m[1][3]>f])
    check(equal==miss and shadow==(equal if mode==2 else 0),"exact records")
    check(owner["admission_persistence_calls"]==owner["atomic_calls"]==len(meter),"two commits")
    check(owner["verify_history_calls"]==3*len(meter),"complete history verifications")
    check(owner["record_calls"]==sum(6*h+21 for h in heights)==owner["record_computations"]+owner["record_hits"],
          "same fresh record reads")
    misses=owner["record_computations"]
    skipped=equal-shadow
    phases=w.decomposition(r,costs[start:end])
    checked=phases["admit"]+phases["activate"]
    return dict(first=r[0][0],last=r[-1][0],admit_activate_ns=checked,
                time_per_block_ns=round(checked/len(r)),state_confirmation_ns=phases["state_and_confirm"],
                owner=owner,saturated=saturated,pairing=coverage,guaranteed_positions=sum(floors),adjacent_positions=potential,offers=offers,exact_misses=equal,shadow_reparses=shadow,
                saved_parses=skipped,remaining_parses=misses-skipped,
                share_saved=round(skipped/misses,8) if misses else None,
                late_from_plan=sum(z[14]-d>b.D for z,d in zip(r,due[start:end])),
                late_from_release=sum(z>b.D for z in waits[start:end]))


def stats(x,m):
    total=measure(x,m)
    n=len(x["tail"]["trace"])
    mode=a.STAGES[m["stage"]][-1]
    step=n//4
    z=segment(x,mode,0,n)
    periods=[segment(x,mode,i,i+step) for i in range(0,n,step)]
    for k in ("admit_activate_ns","offers","saved_parses","remaining_parses","late_from_plan","late_from_release"):
        check(sum(row[k] for row in periods)==z[k],"complete coverage "+k)
    for k in z["owner"]:
        check(sum(row["owner"][k] for row in periods)==z["owner"][k],"observed phases")
    samples=[u[2] for u in x["tail"]["meters"]]+[x["tail"]["peak"]]
    return dict(totals=total,overall=z,periods=periods,peak_rss_kib=max(samples),
                final_rss_hwm_kib=samples[-1],hwm_over_final_kib=max(samples)-samples[-1],
                hwm_decreases=sum(a>b for a,b in zip(samples,samples[1:])),
                prefix_ns=x["rows"][-1][-1],mode=mode)


def intervals(x):
    rows,ready,cost,delays=trace(x)
    m=x["tail"]["meters"]
    labels=p.v.prior.FIELDS
    # load_observed and adjacent_load do not call one another. Both
    # phase deltas count the complete synchronous record timer only once.
    record=[sum(phase[labels.index("record_wall_ns")] for phase in z[3:5]) for z in m]
    other=[c-k for c,k in zip(cost,record,strict=True)]
    check(min(other)>=0,"disjoint record timers")
    return x["rows"][-1][-1],ready,other,record


def contrast(data,group):
    arms=[data[group+"_"+k][0] for k in ("plain","carry")]
    inputs=[intervals(x) for x in arms]
    plan=[item[0] for item,ticks in arms[0]["tail"]["bookings"]]
    check(plan==[item[0] for item,ticks in arms[1]["tail"]["bookings"]],"same plan")
    out=[]
    for arrivals in (0,1):
        for work in (0,1):
            for records in (0,1):
                startup,ready=inputs[arrivals][:2]
                others=inputs[work][2]
                rec=inputs[records][3]
                end=startup
                finish=[]
                for r,u,k in zip(ready,others,rec,strict=True):
                    end=max(r,end)+u+k
                    finish.append(end)
                measured=arrivals==work==records
                if measured:
                    check(finish==[r[14] for r in arms[arrivals]["tail"]["trace"]],"measured recurrence")
                ages=[f-d for f,d in zip(finish,plan,strict=True)]
                timely=256*sum(i%16>=6 and age<=b.D for i,age in enumerate(ages))
                elapsed=finish[-1]-plan[0]
                out.append(dict(arrivals=arrivals,work=work,records=records,measured=measured,
                                span_ns=elapsed,late=b.fifo.counts(ages),timely=timely,
                                timely_rate=round(timely*SECOND/elapsed,6)))
    return out


def report(folder,periods=False):
    data=p.read(folder)
    sets={name:stats(x,m) for name,(x,m) in data.items()}
    results={}
    for prefix in GROUPS:
        old=sets[prefix+"_plain"]
        carry=sets[prefix+"_carry"]
        ratios={}
        for name,cls,k in [("native","overall","admit_activate_ns"),
                           ("cpu","totals","service_cpu_ns"),("wall","totals","schedule_to_last_ns"),
                           ("rate","totals","rate_planned"),("timely","totals","planned_on_time_rate")]:
            denom=old[cls][k]
            ratios[name]=round(carry[cls][k]/denom,8) if denom else None
        for metric in ("record_wall_ns","verify_history_wall_ns","packet_wall_ns","delta_wall_ns"):
            ratios[metric]=round(carry["overall"]["owner"][metric]/old["overall"]["owner"][metric],8)
        results[prefix]=ratios
    by_period={name:sample.pop("periods") for name,sample in sets.items()}
    if periods:
        return compact(by_period)
    cross={name:contrast(data,name) for name in GROUPS}
    return compact(dict(stages=sets,carry_over_plain=results,counterfactuals=cross))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",nargs="?",type=Path,default=p.HERE/"observations")
    parser.add_argument("--periods",action="store_true")
    args=parser.parse_args()
    sys.stdout.buffer.write(report(args.folder,args.periods))
