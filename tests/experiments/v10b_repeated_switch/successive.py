"""Map confirmed views into either one owner or six successive owner generations."""
import argparse
import json
from pathlib import Path
import receipt_steps as s
from receipt_steps import HERE,check,read,t
import joint
from joint import entry,overlap
S=10**9
m=overlap.membership


def serial(x,d,gaps,extend=True):
    # Start with exactly the source events of the original declared model.
    base=len(x["rows"])*m.T
    doc,paced,stop=m.document(x,d,False,extend)
    if not gaps:
        return doc,paced,stop
    tail=x["tail"]
    index={}
    for turn in tail["switches"]:
        trace=tail["trace"][turn["height"]-len(x["rows"])-1]
        cut=base+trace[14]
        check(cut not in index,"distinct checkpoint")
        index[cut]=(trace,turn)
    generation=1
    events=[]
    for row in doc["events"]:
        e=dict(row)
        if e.get("node")!="reader":
            events.append(e)
            continue
        e["generation"]=generation
        if e["kind"]=="view" and e["time"] in index:
            trace,turn=index[e["time"]]
            _,leave,closed,opened,qualified=turn["times"]
            check(e["view_score"]==1+2*trace[0],"observed height")
            events.extend([dict(e,time=base+trace[13]),
                           dict(kind="leave",time=base+leave,node="reader",generation=generation)])
            generation+=1
            events.extend([dict(kind="join",time=base+opened,node="reader",generation=generation,view_score=1),
                           dict(e,time=base+qualified,generation=generation),
                           dict(kind="qualify",time=base+qualified,node="reader",generation=generation)])
        else:
            events.append(e)
    check(generation==6,"six declared generations")
    events.sort(key=lambda r:r["time"])
    for i,e in enumerate(events,1):
        e["seq"]=i
    return dict(doc,events=events),paced,stop


def membership(x,d,gaps,checker=None):
    if any(q[8]-q[7]>m.G for q in x["tail"]["trace"]):
        return dict(gamma_exceeded=True)
    doc,paced,stop=serial(x,d,gaps)
    states=entry.series(doc)
    floor=[(t,1+2*j)for j,(_,t)in enumerate(paced,1)]
    n=len(x["rows"])
    count=len(states)
    base=n*m.T
    full=[(r["time"]+d,1+2*int(r["task"][1:]))for r in doc["events"]if r["kind"]=="ready"]
    coverage=[]
    cuts={}
    windows=[]
    for k,item in states.items():
        low,end=item["qualify"],item["leave"]
        first=entry.first(low,end,item["views"],floor)
        cuts[k]=first
        until=max(end,full[-1][0]+1)if k==count else end
        each=entry.first(low,until,item["views"],full)
        check(each is None or first is not None and each>=first,"all release scores dominate spaced scores")
        def covered(t,seq,upper):
            return sum(t is not None and t<=due<upper for due,_ in seq)
        active=[h for h,t in paced if h>n and low<=t<end]
        coverage.extend(active)
        windows.append(dict(generation=k,enter=low-base,leave=end-base,
                            floor_wait=None if first is None else first-low,
                            per_release_wait=None if each is None else each-low,
                            paced_due=active,release_due=covered(low,full[n:],until),
                            releases_after_cut=covered(each,full[n:],until),
                            floors_after_cut=covered(first,floor[n:],end)))
    record=dict(eligible_floors=len(paced)-n,window=windows,assumed_ns=doc["window"]["end"]-stop,
                live_at_floor=coverage,absent=len(paced)-n-len(coverage),
                present_at_release_due=sum(z["release_due"] for z in windows))
    check(0<=record["present_at_release_due"]<=80 and record["absent"]>=0,"cut counts")
    if checker:
        actual=checker(doc)
        alternative=checker(entry.replace(doc,cuts))
        for out in (actual,alternative):
            check(out["qualification"]=="HOLD_NO_GO" and not out["production_activation"] and
                  out["finite_trace_well_formed"] and not out["unknowns"] and not out["uncompleted_tasks"]
                  and out["credit_partition_exact"] and out["total_ready_credit"]==2*len(full)
                  and out["paced_progress_credit"]==2*len(paced),"original participation reader")
        check(alternative["declared_contract_holds"] and not alternative["violations"],"computed admissible cuts")
        check(actual["declared_contract_holds"]==all(q["floor_wait"]==0 for q in windows),
              "declared opening and floors")
        if actual["declared_contract_holds"]:
            seen=[int(row["task"][1:]) for row in actual["floor_updates"][n:] if "reader" in row["active_nodes"]]
            check(seen==coverage and actual["admissions"]==count and actual["departures"]==count-1,
                  "membership readback")
        record["checker"]=[[v["input_sha256"],overlap.digest_report(v),v["admissions"],
                            [z["code"]for z in v["violations"]]]for v in (actual,alternative)]
    return record


def measurements(x):
    tail=x["tail"]
    a=overlap.inspect(x)
    plan=joint.cycles.measure(x)
    events=[]
    for turn in tail["switches"]:
        i=turn["height"]-len(x["rows"])-1
        e,l,c,o,q=turn["times"]
        arrivals=sum(l<=row[8]<q for row in tail["trace"])
        events.append(dict(height=turn["height"],bytes=turn["bytes"],read_history=turn["historical_bytes"],
                       omitted=turn["omitted"],all_ns=q-e,save_ns=l-e,
                       no_reader_ns=q-l,close_ns=c-l,open_ns=o-c,
                       reconstruct_ns=turn["restored"]-o,recheck_ns=q-turn["restored"],
                       arrivals=arrivals,source_ns=tail["trace"][i][8]-tail["trace"][i][6]))
    return dict(mode=tail["mode"],period=x["cadence"],handoffs=events,
                written=sum(z["bytes"]for z in events),read=sum(z["read_history"]for z in events),
                total_switch_ns=sum(z["all_ns"]for z in events),largest_gap_ns=max(z["no_reader_ns"]for z in events),
                max_binding_ns=a["maximum_binding_ns"],peak=a["peak_held"],worst_due=plan["budgets"][0]["measured_max_ns"],
                last=a["live_end_ns"],plan=plan)


def report(rows,source=None):
    checker=None if source is None else m.cohort.load(source)
    result=[]
    for name,k,ms,cost,x,change in rows[2:]:
        y=joint.view_clock(x)
        record=measurements(x)
        record["id"]=name
        record["resources"]=cost
        record["members"]=[[d,gaps,membership(y,d,gaps,checker)]for d in (6*S,8*S)for gaps in (False,True)]
        result.append(record)
    return dict(trials=result,production=False,qualification="HOLD_NO_GO")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path)
    p.add_argument("--folder",type=Path,default=HERE/"observations")
    a=p.parse_args()
    print(json.dumps(report(s.collect(a.folder),a.source),sort_keys=True,separators=(",",":")))
