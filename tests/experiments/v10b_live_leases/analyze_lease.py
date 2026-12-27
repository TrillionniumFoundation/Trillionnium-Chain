"""Direct paired service, progress and confirmation accounting for live lease trials."""
import argparse
from pathlib import Path
import sys

import verify_lease as v
from verify_lease import check,compact,a

SECOND=1_000_000_000
GROUPS=("smoke","dense","wider")


def age(values):
    check(all(q>=0 for q in values),"causal end times")
    values=sorted(values)
    return dict(median_ns=values[(len(values)-1)//2],p95_ns=values[(95*len(values)+99)//100-1],
                max_ns=values[-1],within_six=sum(q<=6*SECOND for q in values),
                within_eight=sum(q<=8*SECOND for q in values))


def settlement(x):
    t=x["tail"]
    rows=t["trace"]
    due=[b[0] for b,cpu in t["bookings"]]
    samples=[]
    for i,r in enumerate(rows):
        if i%16>=10:
            continue
        for depth in (5,6):
            hits=[entry for entry in rows[i+depth][16] if entry[0]==r[0]]
            check(len(hits)==1 and hits[0][1]==r[0]+depth and hits[0][4]==256 and
                  hits[0][3] is (depth==6),"pending then qualified")
        j=i+6
        done=rows[j][14]
        check(due[j]-due[i]==6*x["cadence"],"scheduled depth gap")
        samples.append(dict(inclusion_due=done-due[i],inclusion_ready=done-r[8],
                            inclusion_ack=done-r[14],confirmation_due=done-due[j],
                            confirmation_ready=done-rows[j][8]))
    check(len(samples)*256==rows[-1][15],"complete additional transfer count")
    duration=rows[-1][14]-due[0]
    clocks={}
    for metric in samples[0]:
        q=age([e[metric] for e in samples])
        for label in ("six","eight"):
            key="within_"+label
            q[key]*=256
            q[key+"_rate"]=round(q[key]*SECOND/duration,6)
        clocks[metric]=q
    check(clocks["inclusion_due"]["p95_ns"]==clocks["confirmation_due"]["p95_ns"]+6*x["cadence"],
          "inclusion and confirmation scheduling clocks")
    return clocks


def totals(x,m):
    t=x["tail"]
    rows=t["trace"]
    due=[q[0] for q,cpu in t["bookings"]]
    ready=[r[8] for r in rows]
    ends=[r[14] for r in rows]
    prefix=x["rows"][-1][-1]
    start=[max(a,b) for a,b in zip([prefix]+ends[:-1],ready,strict=True)]
    cost=[done-begin for done,begin in zip(ends,start,strict=True)]
    span=ends[-1]-due[0]
    service=sum(cost)
    mount=sum(t["meters"][j][2]>0 for j in range(len(rows)))
    check(mount==len(rows) and service<=span,"measured service times")
    phases={}
    for k,label in enumerate(("admission","activation","state_and_receipts","handover_and_ack")):
        phases[label]=sum(r[11+k]-r[10+k] for r in rows)
    phases["preparation_and_dispatch"]=service-sum(phases.values())
    phases["initial_overlap_and_idle"]=span-service
    check(min(phases.values())>=0 and sum(phases.values())==span,"disjoint wall accounting")
    all_fields=v.v.prior.FIELDS
    native={key:sum(f[j] for mtr in t["meters"] for f in mtr[3:5]) for j,key in enumerate(all_fields)}
    lease=[sum(o[k] for mtr in t["meters"] for o in mtr[:2]) for k in range(11)]
    total=rows[-1][15]
    check(native["verify_history_calls"]==lease[0]==lease[1]==3*len(rows),"every walk")
    check(native["atomic_calls"]==native["admission_persistence_calls"]==len(rows),"both original commits")
    check(native["verify_history_wall_ns"]<=phases["admission"]+phases["activation"],"nested history time")
    check(t["distinct"]==total+len(x["rows"])//16*2560,"distinct after reopen")
    ticks=m["ticks_per_s"]
    rates=lambda volume:round(volume*SECOND/span,6)
    return dict(prefix_blocks=len(x["rows"]),prefix_ns=prefix,offered=len(rows),processed=len(ends),
                steps_from_due=age([done-d for done,d in zip(ends,due,strict=True)]),
                steps_from_release=age([done-r for done,r in zip(ends,ready,strict=True)]),
                confirmations=total,reopened=t["distinct"],cadence_ns=x["cadence"],span_ns=span,
                rate=rates(total),service_ns=service,phases_ns=phases,clocks=settlement(x),
                prefix_ticks=x["prefix_cpu"]-x["first_cpu"],
                live_ticks=t["bookings"][-1][1]-x["prefix_cpu"],ticks_per_s=ticks,
                process_cpu_ns=m["runs"][0]["cpu_ns"],process_ns=m["runs"][0]["wall_ns"],
                check_after_drain_ns=t["checked"]-ends[-1],peak_kib=t["peak"],
                walks=lease[0],progress_calls=lease[2],projection_reads=lease[3:7] if any(lease[3:]) else None,
                projection_checkouts=lease[7:] if any(lease[7:]) else None,native=native)


def effect(control,leased):
    check(control["cadence_ns"]==leased["cadence_ns"] and control["confirmations"]==leased["confirmations"]
          and control["progress_calls"]==leased["progress_calls"],"same schedule, callbacks and work")
    def delta(old,new):
        return dict(change=new-old,ratio=round(new/old,8) if old else None)
    compare={k:delta(control[k],leased[k]) for k in
             ("span_ns","rate","service_ns","process_cpu_ns","process_ns","live_ticks","peak_kib")}
    for label in ("admission","activation"):
        compare[label+"_ns"]=delta(control["phases_ns"][label],leased["phases_ns"][label])
    for k in ("verify_history_wall_ns","record_wall_ns","packet_wall_ns","delta_wall_ns"):
        compare[k]=delta(control["native"][k],leased["native"][k])
    compare["late_steps_change"]=control["steps_from_due"]["within_six"]-leased["steps_from_due"]["within_six"]
    for label in ("inclusion_due","inclusion_ready","confirmation_due","confirmation_ready"):
        compare[label+"_timely_change"]=leased["clocks"][label]["within_six"]-control["clocks"][label]["within_six"]
    return compare


def report(folder,smoke_only=False):
    runs={k:totals(x,m) for k,(x,m) in v.read(folder,smoke_only).items()}
    effects={k:effect(runs[k+"_native"],runs[k+"_leased"]) for k in (("smoke",) if smoke_only else GROUPS)}
    return compact(dict(runs=runs,effects=effects))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",nargs="?",type=Path,default=a.HERE/"observations")
    p.add_argument("--smoke-only",action="store_true")
    args=p.parse_args()
    sys.stdout.buffer.write(report(args.folder,args.smoke_only))
