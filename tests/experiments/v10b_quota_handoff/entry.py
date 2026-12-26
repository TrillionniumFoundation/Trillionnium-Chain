"""Exact reader admission on disjoint monotone generations with inherited maturities."""
import argparse
import json
from pathlib import Path
import overlap as o
from overlap import r,check,D,membership



def first(start,leave,views,maturities):
    # Departures precede same-tick maturity. At a cut, declare views before entry.
    check(start<leave and views and all(t<leave for t,s in views),"generation")
    for seq in (views,maturities):
        check(all(a<=b and y<=z for (a,y),(b,z) in zip(seq,seq[1:])),"ordered local records")
    j=0
    q=start
    for due,score in maturities:
        if due>=leave:
            break
        while j<len(views) and views[j][1]<score:
            j+=1
        if j==len(views):
            return None
        when=views[j][0]
        if when>due:
            q=max(q,when)
    return q


def series(doc):
    by={}
    for e in doc["events"]:
        if e.get("node")!="reader":
            continue
        key=e["generation"]
        if e["kind"]=="join":
            by[key]=dict(views=[(e["time"],e["view_score"])],leave=doc["window"]["end"]+1)
        elif e["kind"]=="view":
            by[key]["views"].append((e["time"],e["view_score"]))
        elif e["kind"] in {"qualify","leave"}:
            by[key][e["kind"]]=e["time"]
    return by


def replace(doc,cuts):
    events=[e.copy() for e in doc["events"] if e["kind"]!="qualify"]
    for k,t in cuts.items():
        if t is not None:
            events.append(dict(kind="qualify",time=t,generation=k,node="reader"))
    events.sort(key=lambda e:e["time"])
    for i,e in enumerate(events,1):
        e["seq"]=i
    return dict(doc,events=events)


def project(x,budget,renew,checker=None):
    if any(z[8]-z[7]>membership.G for z in x["tail"]["trace"]):
        return dict(gamma_exceeded=True)
    doc,paced,stop=membership.document(x,budget,renew,True)
    base=len(x["rows"])*membership.T
    states=series(doc)
    due=[(t,1+2*j)for j,(_,t) in enumerate(paced,1)]
    full=[(e["time"]+budget,1+2*int(e["task"][1:])) for e in doc["events"]if e["kind"]=="ready"]
    # For packet accounting always follow the last deadline, even if unpaced.
    cuts={}
    result=[]
    tests=[]
    for k,s in states.items():
        lower,upper=s["qualify"],s["leave"]
        last=k==len(states)
        q=first(lower,upper,s["views"],due)
        cuts[k]=q
        full_upper=max(upper,full[-1][0]+1) if last else upper
        all_packets=first(lower,full_upper,s["views"],full)
        check(all_packets is None or (q is not None and q<=all_packets),"dominance")
        def covered(t,end,items):
            return 0 if t is None else sum(t<=d<end for d,_ in items)
        def rel(a):
            return a-base if a is not None else None
        result.append(dict(generation=k,requested=rel(lower),first_floor=rel(q),
                           first_packet=rel(all_packets),shift_for_floor=None if q is None else q-lower,
                           floor_covered=covered(q,upper,due),packet_covered=covered(all_packets,full_upper,full),
                           release_deadlines_during_floor=covered(q,full_upper,full)))
    for key in [None]+[k for k,q in cuts.items() if q is None or q>states[k]["qualify"]]:
        schedule=dict(cuts)
        if key is not None:
            schedule[key]=(schedule[key] or states[key]["leave"])-1
        if checker is not None:
            source=replace(doc,schedule)
            a=checker(source)
            check(a["finite_trace_well_formed"] and a["events_checked"]==len(source["events"])
                  and not a["unknowns"] and not a["uncompleted_tasks"]
                  and a["declared_contract_holds"] is (key is None),"original boundary")
            check(a["qualification"]=="HOLD_NO_GO" and not a["production_activation"] and
                  a["paced_progress_credit"]==len(paced)*2 and a["credit_partition_exact"],"scope")
            if key is None:
                check(not a["violations"] and a["admissions"]==sum(q is not None for q in cuts.values()),
                      "admitted sessions")
                check(len(a["floor_updates"])==len(paced) and
                      sum("reader" in row["active_nodes"]for row in a["floor_updates"])==
                      sum(q["floor_covered"]for q in result),"all inherited cut counts")
            else:
                check(a["violations"],"earlier cutoff")
            tests.append([key,a["input_sha256"],o.digest_report(a),[v["code"] for v in a["violations"]]])
    return dict(views=result,total_floors=len(due),total_packet_deadlines=len(full),
                extra_time_ns=doc["window"]["end"]-stop,checks=tests)


def run(rows,root=None):
    checker=None if root is None else membership.cohort.load(root)
    out=[]
    for label,kind,pct,costs,x in rows[1:]:
        for d in (6*o.S,8*o.S):
            for renew in (False,True):
                out.append([label,d,renew,project(x,d,renew,checker)])
    return dict(results=out,qualification="HOLD_NO_GO",production=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path)
    p.add_argument("--folder",type=Path,default=D/"observations")
    a=p.parse_args()
    print(json.dumps(run(r.load(a.folder),a.source),sort_keys=True,separators=(",",":")))
