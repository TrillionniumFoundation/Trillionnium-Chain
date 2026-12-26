"""Compare declared continuous retention with an explicit leave and later generation."""
import argparse
from hashlib import sha256
from pathlib import Path
import sys

import verify_stream as v
import cohort

T=10*v.SECOND
G=v.SECOND


def document(x,d,renew,extend):
    n=len(x["rows"])
    origin=n*T
    tail=x["tail"]
    rows=tail["trace"]
    opens=origin+x["opened"]
    events=[dict(kind="join",node="reader",time=opens,generation=1,view_score=1)]
    generation=1
    last=None
    paced=[]
    for h in range(1,n+len(rows)+1):
        if h<=n:
            ready=h*T
            bound=ready-G
            viewed=origin+x["rows"][h-1][-1]
        else:
            r=rows[h-n-1]
            bound=origin+r[7]
            ready=origin+r[8]
            viewed=origin+r[14]
        v.check(ready>G+d and 0<ready-bound<=G,"declared initial pacing and measured live binding interval")
        if last is None or ready>last+G+d:
            last=ready
            paced.append((h,ready+d))
        task=f"h{h}"
        events.extend([
            dict(kind="bind",time=bound,node="source",generation=1,parent_score=1+2*(h-1),task=task,resource_units=1),
            dict(kind="ready",time=ready,task=task,weight=2,provider_available=True,resource_units=0),
            dict(kind="view",time=ready,node="source",generation=1,view_score=1+2*h)])
        if h==n+7 and renew:
            _,leave,closed,opened,rejoin=tail["progress"]["times"]
            events.extend([
                dict(kind="view",node="reader",time=origin+r[13],generation=1,view_score=1+2*h),
                dict(kind="leave",node="reader",time=origin+leave,generation=1),
                dict(kind="join",node="reader",time=origin+opened,generation=2,view_score=1),
                dict(kind="view",node="reader",time=origin+rejoin,generation=2,view_score=1+2*h),
                dict(kind="qualify",node="reader",time=origin+rejoin,generation=2)])
            generation=2
        else:
            events.append(dict(kind="view",time=viewed,node="reader",generation=generation,view_score=1+2*h))
            if h==n:
                events.append(dict(kind="qualify",time=viewed,node="reader",generation=1))

    events.sort(key=lambda x:x["time"])
    for i,e in enumerate(events,1):
        e["seq"]=i
    stop=origin+rows[-1][14]
    end=max(stop,paced[-1][1]) if extend else stop
    return {"schema":"pon-dynamic-participation-v1","source_commit":cohort.b.REV,
            "clock_domain":"declared_model_ticks",
            "window":{"start":0,"end":end,"complete_events_as_declared":True},
            "bounds":{"delta_pub":d,"gamma":G,"maximum_weight":2},
            "initial":{"reference_score":1,
                       "active":[{"node":"source","generation":1,"view_score":1}],
                       "carry_in_tasks":[],"resource_units":0},
            "events":events},paced,stop


def validate(x,audit,doc,paced,stop,renew):
    n=len(x["rows"])
    last=n+len(x["tail"]["trace"])
    first=n*T+x["rows"][-1][-1]
    cuts=x["tail"]["progress"]["times"]
    left=n*T+cuts[1]
    admitted=n*T+cuts[4]
    end=doc["window"]["end"]
    matured=sum(d<=end for _,d in paced)
    v.check(audit["qualification"]=="HOLD_NO_GO" and not audit["production_activation"] and
            all(audit[k] is False for k in ("native_chain_growth_qualified","native_common_prefix_qualified",
                "native_chain_quality_qualified","physical_resource_cost_authenticated")),"unchanged hold")
    v.check(audit["events_checked"]==len(doc["events"])==4*last+2+4*renew and
            audit["admissions"]==1+renew and audit["departures"]==int(renew) and
            not audit["unknowns"] and not audit["uncompleted_tasks"],"declared sequencing")
    v.check(audit["paced_progress_credit"]==2*len(paced) and audit["total_ready_credit"]==2*last and
            audit["eligible_unpaced_credit"]==2*(last-len(paced)) and audit["credit_partition_exact"] and
            audit["final_score_floor"]==1+2*matured,"score and credit conservation")
    for i,(item,(h,due)) in enumerate(zip(audit["pacers"],paced,strict=True),1):
        v.check(item["task"]==f"h{h}" and item["deadline"]==due and item["required_score"]==1+2*i
                and item["completion_score"]==1+2*h,"spaced selection and credit")
    for i,(row,(h,due)) in enumerate(zip(audit["floor_updates"],paced[:matured],strict=True),1):
        present=due>=first and not (renew and left<=due<admitted)
        expected=["reader","source"] if present else ["source"]
        v.check(row["active_nodes"]==expected and row["score_floor"]==1+2*i and
                row["task"]==f"h{h}" and row["time"]==due,"matured cohort")
    missed=audits_pending(audit)
    v.check(missed==[(f"h{h}",due) for h,due in paced[matured:]] and
            audit["declared_contract_holds"]==(not missed),"exact right censoring")
    return dict(admissions=audit["admissions"],departures=audit["departures"],
                live_paced=[h for h,_ in paced if h>n],live_unpaced=last-len(paced),
                live_matured=matured-n,
                reader_present_at_live_cuts=[int(item["task"][1:]) for item in audit["floor_updates"][n:]
                                             if "reader" in item["active_nodes"]],
                censored=[task for task,_ in missed],
                first_in_last_history_cut=first<=paced[n-1][1],assumed_retention_ns=end-stop,
                declared_contract_holds=audit["declared_contract_holds"],
                input_sha256=audit["input_sha256"],output_sha256=sha256(v.compact(audit)).hexdigest())


def audits_pending(audit):
    v.check(all(r["code"]=="DELIVERY_DEADLINE_CENSORED" for r in audit["violations"]),
            "retain all reported deficits")
    return [(item["task"],item["deadline"]) for item in audit["violations"]]


def report(folder,root):
    checker=cohort.load(root)
    data=v.read(folder)
    rows=[]
    for mode,x in data.items():
        if mode=="smoke":
            continue
        for seconds in (6,8):
            for renew in (False,True):
                for extend in (False,True):
                    doc,paced,stop=document(x,seconds*v.SECOND,renew,extend)
                    result=validate(x,checker(doc),doc,paced,stop,renew)
                    rows.append(dict(stage=mode,seconds=seconds,renew=renew,extend=extend,**result))
    return v.compact(dict(revision=cohort.b.REV,sources=cohort.SOURCES,qualification="HOLD_NO_GO",rows=rows))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--folder",type=Path,default=v.HERE/"observations")
    args=p.parse_args()
    sys.stdout.buffer.write(report(args.folder,args.root.resolve()))
