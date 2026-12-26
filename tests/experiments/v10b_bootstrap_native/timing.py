"""Compare original proxy work and actual local service under the same release gate."""
import argparse
from hashlib import sha256
from pathlib import Path
import sys

import verify_native as v
from native_observer import bootstrap as b
import cohort

N=128
B=N-1
J=B*b.SPACING


def measured_load(x):
    previous=x["opened"]
    service=[]
    for row in x["rows"]:
        if row[0]==N:
            previous=x["release"]
        service.append(row[-1]-previous)
        previous=row[-1]
    b.check(all(t>0 for t in service),"positive observed service")
    return service


def clocks(x,p,delta,measured):
    release=x["release"]
    y=measured_load(x) if measured else p.service
    setup=x["opened"] if measured else p.setup
    jobs=[]
    for i,t in enumerate(y,1):
        r=i*b.SPACING if i<=B else J+release
        jobs.append(b.Job(r,r+delta,0,t,r))
    times=b.schedule(jobs,J,setup=setup)
    if measured:
        b.check([t[2]-J for t in times]==[row[-1] for row in x["rows"]],"exact local timeline")
    q=b.earliest(jobs,times,J+setup)
    b.check(q<=jobs[-1].due,"uncensored follow-up")
    return jobs,times,q


def outcome(x,p,delta,measured):
    jobs,times,q=clocks(x,p,delta,measured)
    deadline=jobs[B-1].due
    missed=times[B-1][2]>deadline
    budget=b.slack(jobs,times,deadline)[0]
    b.check((budget<0)==(q>deadline)==missed,"complete backlog and successor constraint")
    return dict(earliest_ns=q-J,backlog_cut_ns=times[B-1][2]-J,meets_by_127=not missed,
                successor_work_ns=times[-1][2]-jobs[-1].ready,
                successor_slack_ns=jobs[-1].due-times[-1][2],
                uniform_extra_ns=budget if budget>=0 else None)


def comparison(i,batch,x,p):
    actual=measured_load(x)
    spread=[a-z for a,z in zip(actual,p.service,strict=True)]
    result=dict(job=i,batch=batch,open_ns=x["opened"],last_activation_ns=x["rows"][B-1][6],
                actual_backlog_ns=x["rows"][B-1][-1],successor_release_ns=x["release"],
                idle_at_gate_ns=x["release"]-x["rows"][B-1][-1],checked_ns=x["checked"],
                wake_after_spacing_ns=x["release"]-b.SPACING,
                successor_work_since_nominal_ns=x["rows"][-1][-1]-b.SPACING,
                recovery_ns=x["checked"]-x["rows"][-1][-1],profile_backlog_ns=p.setup+sum(p.service[:B]),
                backlog_excess_count=sum(s>0 for s in spread[:B]),max_backlog_excess_ns=max(0,max(spread[:B])),
                new_owner_admit_activate_ns=sum(r[4]-r[3]+r[6]-r[5] for r in x["rows"][:B]),
                deadlines=[])
    result["actual_over_profile"]=round(result["actual_backlog_ns"]/result["profile_backlog_ns"],6)
    for d in b.BUDGETS:
        result["deadlines"].append(dict(delta_ns=d,observed=outcome(x,p,d,True),profile=outcome(x,p,d,False)))
    return result


def document(x,p,delta,wait_for_tip,nominal=False):
    jobs,times,q=clocks(x,p,delta,True)
    if nominal:
        r=N*b.SPACING
        jobs[-1]=b.Job(r,r+delta,0,times[-1][2]-r,r)
        b.check(times[-1][2]<=r+delta,"nominal successor deadline")
    if wait_for_tip:
        q=times[B-1][2]
    first=next(i for i,j in enumerate(jobs,1) if j.due>=q)
    b.check(first in (B,N),"at least the successor must remain open")
    events=[dict(kind="join",node="follower",generation=1,time=J+x["opened"],view_score=1)]
    for h,(job,t) in enumerate(zip(jobs,times,strict=True),1):
        task=f"h{h}"
        events.extend([
            dict(kind="bind",task=task,node="producer",generation=1,time=job.ready-b.GAMMA,
                 parent_score=1+2*(h-1),resource_units=1),
            dict(kind="ready",task=task,weight=2,provider_available=True,resource_units=0,time=job.ready),
            dict(kind="view",node="producer",generation=1,time=job.ready,view_score=1+2*h),
            dict(kind="view",node="follower",generation=1,time=t[2],view_score=1+2*h)])
    events.append(dict(kind="qualify",node="follower",generation=1,time=q))
    events.sort(key=lambda row:row["time"])
    for j,e in enumerate(events,1):
        e["seq"]=j
    doc=dict(schema="pon-dynamic-participation-v1",source_commit=b.REV,clock_domain="declared_model_ticks",
             window=dict(start=0,end=jobs[-1].due,complete_events_as_declared=True),
             bounds=dict(delta_pub=delta,gamma=b.GAMMA,maximum_weight=2),
             initial=dict(reference_score=1,active=[dict(node="producer",generation=1,view_score=1)],
                          carry_in_tasks=[],resource_units=0),events=events)
    return doc,first


def records(folder):
    profiles={batch:p for batch,p,_ in b.profiles()}
    return [(i,batch,x,profiles[batch]) for i,batch,n,x in v.read(folder) if n==N]


def report(folder):
    return v.compact(dict(revision=b.REV,backlog=B,results=[comparison(*z) for z in records(folder)]))


def measured_check(a,doc,first,release):
    b.check(a["declared_contract_holds"] and not a["violations"] and not a["unknowns"]
            and not a["uncompleted_tasks"] and a["admissions"]==1
            and a["events_checked"]==len(doc["events"])==4*N+2,"full dynamic contract")
    b.check(a["qualification"]=="HOLD_NO_GO" and not a["production_activation"] and
            not any(a[x] for x in ("physical_resource_cost_authenticated","native_chain_growth_qualified",
                                   "native_common_prefix_qualified","native_chain_quality_qualified")),
            "no native authority")
    b.check(a["paced_progress_credit"]==a["total_ready_credit"]==2*N and a["credit_partition_exact"]
            and a["final_score_floor"]==1+2*N and a["entry_or_carryover_credit_debt"]==0
            and len(a["floor_updates"])==N,"all floor maturities")
    for h,row in enumerate(a["floor_updates"],1):
        ready=J+release if h==N else h*b.SPACING
        expected=["producer"] if h<first else ["follower","producer"]
        b.check(row["active_nodes"]==expected and row["score_floor"]==1+2*h and
                row["time"]==ready+doc["bounds"]["delta_pub"],"exact recorded release and deadline")


def bridge(folder,root):
    checker=cohort.load(root)
    rows=[]
    for i,batch,x,p in records(folder):
        for delta in b.BUDGETS:
            for wait in (False,True):
                for nominal in (True,False):
                    doc,first=document(x,p,delta,wait,nominal)
                    data=checker(doc)
                    if nominal:
                        cohort.validate(data,doc,first)
                    else:
                        measured_check(data,doc,first,x["release"])
                    rows.append([i,batch,delta,"complete" if wait else "earliest",
                                 "nominal" if nominal else "recorded",first,
                                 data["input_sha256"],sha256(v.compact(data)).hexdigest()])
    return v.compact(dict(revision=b.REV,sources=cohort.SOURCES,records=rows,qualification="HOLD_NO_GO"))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",nargs="?",type=Path,default=v.HERE/"observations")
    parser.add_argument("--source",type=Path)
    args=parser.parse_args()
    sys.stdout.buffer.write(bridge(args.folder,args.source.resolve()) if args.source else report(args.folder))
