"""Disjoint receipt timings and nested owner measurements for both page-cache settings."""
import argparse
from pathlib import Path
import sys

import verify_pager as p
from verify_pager import check,compact,a
import windows as w
from volume import working_set
import budget as b

SECOND=b.SECOND
GROUPS=("smoke","dense","wider","repeat")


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


def segment(x,start,end):
    t=x["tail"]
    rows,ready,costs,waits=trace(x)
    meter=t["meters"][start:end]
    due=[book[0] for book,tick in t["bookings"]]
    r=rows[start:end]
    all_samples=[s for z in meter for s in z[:3] if s is not None]
    access=[sum(z[1][i]-z[0][i] for z in meter) for i in (6,7,8,9)]
    hits,misses,writes,spills=access
    total=hits+misses
    check(total>0,"observed lookups")
    fields=p.v.prior.FIELDS
    col=lambda name:fields.index(name)
    count=lambda name:sum(b[col(name)] for z in meter for b in z[3:5])
    owner={name:count(name) for name in fields if name in (
        "record_bytes_observed","packet_bytes_observed","delta_rows_observed","delta_payload_bytes_observed",
        "record_calls","packet_calls","delta_calls","verify_history_calls","admission_persistence_calls",
        "atomic_calls","record_wall_ns","packet_wall_ns","delta_wall_ns","verify_history_wall_ns",
        "admission_wall_ns","activation_wall_ns","admission_persistence_wall_ns","atomic_wall_ns")}
    check(owner["admission_persistence_calls"]==owner["atomic_calls"]==len(meter),"two commits per height")
    check(owner["verify_history_calls"]==3*len(meter),"complete history verifications")
    phases=w.decomposition(r,costs[start:end])
    checked=phases["admit"]+phases["activate"]
    capacity=max(z[5] for z in all_samples)
    peak=max(z[11] for z in all_samples)
    ordinary=max(z[1][5] for z in meter)
    fresh=[z[2][5] for z in meter if z[2] is not None]
    return dict(first=r[0][0],last=r[-1][0],admit_activate_ns=checked,
                time_per_block_ns=round(checked/len(r)),state_confirmation_ns=phases["state_and_confirm"],
                owner=owner,hits=hits,misses=misses,writes=writes,spills=spills,
                hit_share=round(hits/total,8),observed_cache_bytes_max=capacity,
                after_check_bytes_max=ordinary,after_handover_bytes=fresh,peak_rss_kib=peak,
                latest_ledger_page_bytes=meter[-1][1][1]*meter[-1][1][2],
                late_from_plan=sum(z[14]-d>b.D for z,d in zip(r,due[start:end])),
                late_from_release=sum(z>b.D for z in waits[start:end]))


def account(x):
    # Before/after pairs isolate ordinary per-height work. Counters on a new
    # connection include its open and startup before the first observation.
    t=x["tail"]
    m=t["meters"]
    def vector(sample):
        return sample[6:10]
    def subtract(a,b):
        z=[r-l for r,l in zip(vector(a),vector(b))]
        check(min(z)>=0,"one connection")
        return z
    def total(vec):
        return [sum(c) for c in zip(*vec,strict=True)]
    ordinary=total([subtract(z[1],z[0]) for z in m])
    handovers=total([vector(z[2]) for z in m if z[2] is not None])
    between=total([subtract(right[0],left[2] or left[1]) for left,right in zip(m,m[1:])])
    stage=total([ordinary,handovers,between])
    terminals=total([vector(z[1]) for z in m if z[2] is not None]+[vector(m[-1][1])])
    initial=vector(m[0][0])
    check(total([initial,stage])==terminals,"conserve all connections")
    peak_samples=[x["first_pager"],t["end_pager"]]+[s for z in m for s in z[:3] if s is not None]
    return dict(before_live=initial,live_total=stage,ordinary=ordinary,new_sessions=handovers,
                gaps=between,terminal=vector(t["end_pager"]),
                largest_observed_bytes=max(p[5] for p in peak_samples),high_water_rss_kib=max(p[11] for p in peak_samples))


def stats(x,m):
    total=measure(x,m)
    r=x["tail"]["trace"]
    n=len(r)
    step=n//4
    z=segment(x,0,n)
    periods=[segment(x,i,i+step) for i in range(0,n,step)]
    for k in ("admit_activate_ns","hits","misses","writes","spills","late_from_plan","late_from_release"):
        check(sum(row[k] for row in periods)==z[k],"complete coverage "+k)
    return dict(totals=total,overall=z,periods=periods,account=account(x),payload=working_set(x),
                target=x["first_pager"][0],end_pager=x["tail"]["end_pager"],
                prefix_ns=x["rows"][-1][-1])

def intervals(x):
    rows,ready,cost,delays=trace(x)
    m=x["tail"]["meters"]
    labels=p.v.prior.FIELDS
    # These SQL timers belong to different top-level calls, both inside
    # the observed service step. No other nested timing is subtracted.
    commits=[z[3][labels.index("admission_persistence_wall_ns")]+
             z[4][labels.index("atomic_wall_ns")] for z in m]
    other=[c-k for c,k in zip(cost,commits,strict=True)]
    check(min(other)>=0,"disjoint SQL completion timers")
    return x["rows"][-1][-1],ready,other,commits


def contrast(data,group):
    arms=[data[group+"_"+k][0] for k in ("default","large")]
    inputs=[intervals(x) for x in arms]
    plan=[item[0] for item,ticks in arms[0]["tail"]["bookings"]]
    check(plan==[item[0] for item,ticks in arms[1]["tail"]["bookings"]],"same plan")
    out=[]
    for arrivals in (0,1):
        for work in (0,1):
            for commits in (0,1):
                startup,ready=inputs[arrivals][:2]
                others=inputs[work][2]
                sql=inputs[commits][3]
                end=startup
                finish=[]
                for r,u,k in zip(ready,others,sql,strict=True):
                    end=max(r,end)+u+k
                    finish.append(end)
                measured=arrivals==work==commits
                if measured:
                    check(finish==[r[14] for r in arms[arrivals]["tail"]["trace"]],"measured recurrence")
                ages=[f-d for f,d in zip(finish,plan,strict=True)]
                timely=256*sum(i%16>=6 and age<=b.D for i,age in enumerate(ages))
                elapsed=finish[-1]-plan[0]
                out.append(dict(arrivals=arrivals,work=work,commits=commits,measured=measured,
                                span_ns=elapsed,late=b.fifo.counts(ages),timely=timely,
                                timely_rate=round(timely*SECOND/elapsed,6)))
    return out


def report(folder,periods=False):
    data=p.read(folder)
    sets={name:stats(x,m) for name,(x,m) in data.items()}
    results={}
    for prefix in GROUPS:
        old=sets[prefix+"_default"]
        large=sets[prefix+"_large"]
        ratios={}
        for name,cls,k in [("native","overall","admit_activate_ns"),("misses","overall","misses"),
                           ("cpu","totals","service_cpu_ns"),("wall","totals","schedule_to_last_ns"),
                           ("rate","totals","rate_planned"),("timely","totals","planned_on_time_rate")]:
            denom=old[cls][k]
            ratios[name]=round(large[cls][k]/denom,8) if denom else None
        results[prefix]=ratios
    by_period={name:sample.pop("periods") for name,sample in sets.items()}
    if periods:
        return compact(by_period)
    cross={name:contrast(data,name) for name in GROUPS}
    return compact(dict(stages=sets,large_over_default=results,counterfactuals=cross))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",nargs="?",type=Path,default=p.HERE/"observations")
    parser.add_argument("--periods",action="store_true")
    args=parser.parse_args()
    sys.stdout.buffer.write(report(args.folder,args.periods))
