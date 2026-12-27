"""Audit scheduled latency, observed coverage and finite member overlap independently."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import collect_overlap as c
from collect_overlap import HERE,check
import successive as s
m=s.m
S=10**9


def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":")).encode()


def members(x):
    # One qualified view at the prefix, then native responses. At a handoff
    # the current reader proves its view before the change. The incoming
    # reader can claim this view only after reopening and full verification.
    n=len(x["rows"])
    epochs=[dict(id="r1",opened=x["opened"],qualified=x["rows"][-1][-1],views=[])]
    cuts={q["height"]:q for q in x["tail"]["switches"]}
    for r in x["tail"]["trace"]:
        h=r[0]
        if h not in cuts:
            epochs[-1]["views"].append([r[14],h])
            continue
        p=cuts[h]
        copy=bool(p["copy_bytes"])
        _,start,_,opened,ready=p["times"]
        leave=p["retired"]if copy else start
        check((ready<leave if copy else leave<opened) and r[13]<leave,"physical change")
        epochs[-1]["views"].append([r[13],h])
        epochs[-1]["leave"]=leave
        epochs.append(dict(id=f"r{len(epochs)+1}",opened=opened,qualified=ready,views=[[ready,h]]))
    return epochs


def live(epochs,t):
    # Half-open lifetimes, all events at t precede evaluation.
    return {p["id"]:max([128]+[h for at,h in p["views"]if at<=t])
            for p in epochs if p["qualified"]<=t<p.get("leave",t+1)}


def document(x,d,epochs,extend):
    y=s.joint.view_clock(x)
    doc,paced,stop=m.document(y,d,False,False)
    n=len(y["rows"])
    base=n*m.T
    events=[e for e in doc["events"]if e.get("node")!="reader"]
    for i,p in enumerate(epochs):
        def event(kind,time,**more):
            events.append(dict(node=p["id"],generation=1,kind=kind,time=base+time,**more))
        event("join",p["opened"],view_score=1)
        if not i:
            for j,row in enumerate(y["rows"],1):
                event("view",row[-1],view_score=1+2*j)
        for t,h in p["views"]:
            event("view",t,view_score=1+2*h)
        event("qualify",p["qualified"])
        if "leave" in p:
            event("leave",p["leave"])
    events.sort(key=lambda e:e["time"])
    for seq,row in enumerate(events,1):
        row["seq"]=seq
    doc["events"]=events
    if extend:
        doc["window"]["end"]=max(stop,base+y["tail"]["trace"][-1][8]+d)
    return doc,paced,stop


def exposure(x,d,epochs,extend,checker):
    n=len(x["rows"])
    base=n*m.T
    trace=x["tail"]["trace"]
    stop=trace[-1][14]
    end=max(stop,trace[-1][8]+d)if extend else stop
    fields=["after_end","gap","behind","only_one_fresh","multiple_fresh"]
    groups={k:[]for k in fields}
    for r in trace:
        h,due=r[0],r[8]+d
        subjects=live(epochs,due)
        fresh=sum(z>=h for z in subjects.values())
        category=0 if due>end else 1 if not subjects else 2 if not fresh else 3 if fresh==1 else 4
        groups[fields[category]].append(h)
    check(sum(map(len,groups.values()))==80,"all releases")
    record={k:v for k,v in groups.items()if k!="only_one_fresh"}
    record.update(one=len(groups["only_one_fresh"]),extra_ns=end-stop)
    if any(t[8]-t[7]>m.G for t in trace):
        return dict(record,gamma_exceeded=True)
    doc,paced,finish=document(x,d,epochs,extend)
    check(finish==base+stop and doc["window"]["end"]==base+end,"end")
    matured=[(h,t)for h,t in paced if t<=base+end]
    # The floor rises by the accepted weight of each *paced* event. Keep
    # its identity separate from the block height needed for a fresh read.
    wanted=[]
    for j,(h,t)in enumerate(matured[n:],n+1):
        present=live(epochs,t-base)
        wanted.append([h,t,1+2*j,sorted(present),[k for k,z in present.items()if z<j]])
    record["paced_count"]=len(wanted)
    record["missing_paced"]=[a[0]for a in wanted if not a[3]]
    record["below_floor"]=[a[0]for a in wanted if a[4]]
    record["doc"]=sha256(canonical(doc)).hexdigest()
    if checker:
        result=checker(doc)
        check(result["qualification"]=="HOLD_NO_GO"and not result["production_activation"]and
              result["finite_trace_well_formed"]and not result["unknowns"]and not result["uncompleted_tasks"]
              and result["credit_partition_exact"] and result["total_ready_credit"]==2*(n+len(trace))
              and result["paced_progress_credit"]==2*len(paced),"development contract")
        floors=result["floor_updates"][n:]
        check(len(floors)==len(wanted),"floor count")
        ok=result["declared_contract_holds"]
        if ok:
            check(result["admissions"]==6 and result["departures"]==5 and not record["below_floor"],
                  "qualified readers")
            for row,(h,t,score,present,_) in zip(floors,wanted,strict=True):
                check(row["task"]==f"h{h}"and row["time"]==t and row["score_floor"]==score and
                      sorted(set(row["active_nodes"])-{"source"})==present,"exact IDs and floors")
        record["checker"]=[ok,result["admissions"],result["departures"],result["violations"],
                           sha256(canonical(result)).hexdigest()]
    return record


def measure(row,checker):
    name,_,_,charge,x,_=row
    tail=x["tail"]
    trace=tail["trace"]
    startup=x["rows"][-1][-1]
    check(len(x["rows"])==128 and x["cadence"]==S,"workload")
    t=[r[14]-(10+i)*S for i,r in enumerate(trace)]
    k=[r[8]-r[7]for r in trace]
    epochs=members(x)
    cuts=tail["switches"]
    copy=tail["mode"]=="copy"
    check(len(epochs)==6 and all((a["leave"]>b["qualified"])==copy
          for a,b in zip(epochs,epochs[1:])),"serial versus overlap")
    durations=[a["leave"]-b["qualified"]for a,b in zip(epochs,epochs[1:])]
    return dict(name=name,mode=tail["mode"],startup=startup,binding=max(k),worst=max(t),
                late=sum(z>6*S for z in t),combined=max(startup,max(t))<=6*S and max(k)<=S,
                wall=charge["elapsed_ns"],cpu=charge["process_cpu_ns"],peak=charge["service_peak_bytes"],
                copy_bytes=sum(q["copy_bytes"]for q in cuts),
                serial_or_copy_time=sum(q["times"][2]-q["times"][1]for q in cuts),
                total=sum(q["released"]-q["times"][0]for q in cuts),
                signed_overlaps=durations,sqlite=sorted({q["sqlite"]for q in cuts}),
                deadlines=[[d,extend,exposure(x,d,epochs,extend,checker)]
                           for d in [6*S,8*S]for extend in [False,True]])


def report(rows,source=None):
    checker=None if source is None else m.cohort.load(source)
    return dict(trials=[measure(row,checker)for row in rows[2:]],
                production=False,qualification="HOLD_NO_GO")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path)
    p.add_argument("--folder",type=Path,default=HERE/"observations")
    a=p.parse_args()
    print(canonical(report(c.collect(a.folder),a.source)).decode())
