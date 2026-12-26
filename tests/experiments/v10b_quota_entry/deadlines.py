"""Keep original and recorded release cuts distinct in a finite joining trace."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median
from read_entry import D, check, compact, load, timing

S = timing.b.SPACING
B = 127
N = B+1
J = B*S
WINDOW = timing.b.BUDGETS


def first(opened, done, due):
    """First admissible cut from which all inherited deadlines will be met."""
    check(len(done)==len(due)>0 and 0<=opened<=done[0],"cut size")
    check(all(a<=b for seq in (done,due) for a,b in zip(seq,seq[1:])),"ordered cuts")
    return max([opened]+[t for t,d in zip(done,due,strict=True) if t>d])


def present(q,opened,done,due):
    if q<opened:
        return False
    for t,d in zip(done,due,strict=True):
        if d<q:
            if t>q:
                return False
        elif t>d:
            return False
    return True


def cuts(x,d,nominal):
    check(0<d<S-timing.b.GAMMA and len(x["rows"])==N,"spaced outputs")
    release=S if nominal else x["release"]
    ready=[(h-B)*S for h in range(1,B+1)]+[release]
    due=[t+d for t in ready]
    done=[r[-1] for r in x["rows"]]
    check(done[-2]<=x["release"]<=done[-1] and S<=x["release"],"observed release")
    q=first(x["opened"],done,due)
    check(q>x["opened"] and present(q,x["opened"],done,due) and
          not present(q-1,x["opened"],done,due),"tight cut")
    return ready,due,done,q


def summary(x,d,nominal):
    ready,due,done,q=cuts(x,d,nominal)
    by_deadline=sum(t<=d for t in done[:-1])
    last=done[-1]
    pending=sum(t>=q for t in due)
    # A new request must first open, then complete the backlog and next block.
    check((q<=d)==(done[-2]<=d and last<=due[-1]),"two deadlines")
    check(present(d,x["opened"],done,due)==(q<=d),"entry equivalence")
    return dict(earliest_ns=q,by_original_entry=(q<=d),inherited_at_earliest=pending,
                backlog_reached=by_deadline,successor_from_release_ns=last-ready[-1],
                successor_late_ns=max(0,last-due[-1]),past_last_deadline=q>due[-1])


def document(x,ready,due,done,delta,q):
    # Scores start at 1 and grow by two. The only follower becomes active at q.
    events=[dict(kind="join",node="follower",generation=1,time=J+x["opened"],view_score=1)]
    for h,(r,t) in enumerate(zip(ready,done,strict=True),1):
        at=J+r
        task=f"h{h}"
        events.extend([
            dict(kind="bind",task=task,node="producer",generation=1,time=at-timing.b.GAMMA,
                 parent_score=1+2*(h-1),resource_units=1),
            dict(kind="ready",task=task,weight=2,provider_available=True,resource_units=0,time=at),
            dict(kind="view",node="producer",generation=1,time=at,view_score=1+2*h),
            dict(kind="view",node="follower",generation=1,time=J+t,view_score=1+2*h)])
    events.append(dict(kind="qualify",node="follower",generation=1,time=J+q))
    events.sort(key=lambda e:e["time"])
    for i,e in enumerate(events,1):
        e["seq"]=i
    return dict(schema="pon-dynamic-participation-v1",source_commit=timing.b.REV,
                clock_domain="declared_model_ticks",
                window=dict(start=0,end=J+max(due[-1],done[-1],q),complete_events_as_declared=True),
                bounds=dict(delta_pub=delta,gamma=timing.b.GAMMA,maximum_weight=2),
                initial=dict(reference_score=1,active=[dict(node="producer",generation=1,view_score=1)],
                             carry_in_tasks=[],resource_units=0),events=events)


def cross(label,x,d,nominal,audit):
    ready,due,done,q=cuts(x,d,nominal)
    tests=[]
    for mode,t in (("first",q),("previous",q-1),("entry_deadline",d)):
        doc=document(x,ready,due,done,d,t)
        result=audit(doc)
        ok=t>=q
        check(result["finite_trace_well_formed"] and result["declared_contract_holds"] is ok
              and result["events_checked"]==4*N+2 and not result["uncompleted_tasks"]
              and not result["unknowns"] and len(result["floor_updates"])==N,"finite cohort")
        check(result["qualification"]=="HOLD_NO_GO" and result["production_activation"] is False and
              all(result[k] is False for k in ("physical_resource_cost_authenticated","native_chain_growth_qualified",
                  "native_common_prefix_qualified","native_chain_quality_qualified")),"no external authority")
        check(result["paced_progress_credit"]==2*N and result["final_score_floor"]==1+2*N,"fixed scores")
        if ok:
            check(result["admissions"]==1 and not result["violations"],"admitted")
            active=[z["time"]-J for z in result["floor_updates"] if "follower" in z["active_nodes"]]
            check(active==[j for j in due if t<=j],"deadline inheritance")
        else:
            check(result["violations"] and result["violations"][0]["code"] in
                  ("BOOTSTRAP_BELOW_CURRENT_FLOOR","INHERITED_DELIVERY_OR_RETENTION_DEFICIT"),"rejected")
        tests.append([label,d,"original" if nominal else "observed",mode,t,ok,
                      sorted(set(z["code"]for z in result["violations"])),
                      result["input_sha256"],hashlib.sha256(compact(result)).hexdigest()])
    return tests


def prefix_required(opened,cost,spacing,overhead,d):
    """Conditional replay only. Earlier work is already valid, retained and costless to reopen."""
    check(0<d<spacing and opened>=0 and overhead>=0 and len(cost)>1 and min(cost)>0,"prefix inputs")
    back=opened+sum(cost[:-1])
    if overhead+cost[-1]>d or opened>d:
        return None
    k=0
    while back>d:
        back-=cost[k]
        k+=1
    check(back<=d and max(spacing,back)+overhead+cost[-1]<=spacing+d and
          (k==0 or back+cost[k-1]>d),"minimum warmed prefix")
    return k


def replay(row):
    label,b,pct,n,usage,x=row
    service=timing.measured_load(x)
    backlog=x["rows"][-2][-1]
    terminal=x["rows"][-1][-1]
    held=x["release"]-max(S,backlog)
    check(n==N and held>=0 and terminal==max(S,backlog)+held+service[-1] and
          backlog==x["opened"]+sum(service[:-1]),"elapsed decomposition")
    return dict(job=label,batch=b,quota=pct,resource=usage,open_ns=x["opened"],backlog_ns=backlog,
                activation_ns=x["rows"][-2][6],delay_to_successor_ns=x["release"]-S,
                successor_overhead_ns=held,final_ns=terminal,full_check_ns=x["checked"],
                admit_activate_ns=sum(z[4]-z[3]+z[6]-z[5] for z in x["rows"][:-1]),
                windows=[dict(budget=d,original=summary(x,d,True),fixture=summary(x,d,False),
                    sufficient_prior_prefix_if_costs_fixed=prefix_required(x["opened"],service,S,held,d))
                    for d in WINDOW])


def summarize(rows):
    live=[replay(r) for r in rows if r[3]==N]
    check(len(live)==16,"pairs")
    groups=[]
    for b in (64,256):
        for pct in (100,25):
            sub=[r for r in live if r["batch"]==b and r["quota"]==pct]
            check(len(sub)==4,"stratum")
            def spans(field):
                times=[r[field]for r in sub]
                return [min(times),max(times)]
            budgets=[]
            for i,d in enumerate(WINDOW):
                ws=[r["windows"][i]for r in sub]
                counts=[r["sufficient_prior_prefix_if_costs_fixed"]for r in ws]
                budgets.append(dict(budget=d,meet=sum(r["original"]["by_original_entry"] for r in ws),
                    original_successor_late=sum(r["original"]["successor_late_ns"]>0 for r in ws),
                    recorded_successor_late=sum(r["fixture"]["successor_late_ns"]>0 for r in ws),
                    original_after_all=sum(r["original"]["past_last_deadline"] for r in ws),
                    recorded_after_all=sum(r["fixture"]["past_last_deadline"] for r in ws),
                    conditional_prior=counts,backlog_heights=[r["original"]["backlog_reached"] for r in ws]))
            groups.append(dict(batch=b,quota=pct,runs=len(sub),windows=budgets,backlog=spans("backlog_ns"),
                               final=spans("final_ns"),full_check=spans("full_check_ns")))
    pairs=[]
    for a,z in zip(live[::2],live[1::2],strict=True):
        check(a["batch"]==z["batch"] and {a["quota"],z["quota"]}=={25,100},"pair")
        slow,fast=sorted((a,z),key=lambda r:r["quota"])
        pairs.append(dict(batch=a["batch"],first=a["quota"],
                          ratio=round(slow["backlog_ns"]/fast["backlog_ns"],6)))
    return dict(groups=groups,runs=live,pairs=pairs,pilot_included=False,
                median_ratio=median(r["ratio"] for r in pairs),
                measured_public_network=False,qualified=False,production=False)


def bridge(rows,root):
    audit=timing.cohort.load(root.resolve())
    out=[]
    for label,b,pct,n,usage,x in rows:
        if n==N:
            for d in WINDOW:
                for nominal in (True,False):
                    out.extend(cross(label,x,d,nominal,audit))
    check(len(out)==192,"four windows times three cuts")
    return dict(tests=out,sources=timing.cohort.SOURCES,native_qualification=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path)
    p.add_argument("--observations",type=Path,default=D/"observations")
    args=p.parse_args()
    obs=load(args.observations)
    print(json.dumps(bridge(obs,args.source) if args.source else summarize(obs),
                                 sort_keys=True,separators=(",",":")))
