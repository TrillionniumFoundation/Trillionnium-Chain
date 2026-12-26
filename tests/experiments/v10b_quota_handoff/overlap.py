"""Separate backlog from service while source production continues."""
import argparse
from bisect import bisect_right
from itertools import accumulate
import json
from pathlib import Path
import receipt as r
from receipt import check,D,live
import service
import membership
S=10**9


def finish(B,R,W):
    check(len(R)==len(W)>0 and min(W)>0 and B>=0 and R[0]>=0 and
          all(a<=b for a,b in zip(R,R[1:])),"ordered arrivals")
    state=B
    out=[]
    for t,w in zip(R,W,strict=True):
        state=max(t,state)+w
        out.append(state)
    return out


def bounds(B,R,W,D):
    check(D>=0,"deadline")
    zero=finish(0,R,W)
    due=[r+D for r in R]
    latest=min(t-u for t,u in zip(due,accumulate(W),strict=True))
    possible=all(c<=t for c,t in zip(zero,due))
    deadline=min(D,latest) if possible else None
    if possible:
        check(latest>=R[0] and all(x<=y for x,y in zip(finish(latest,R,W),due))
              and any(x>y for x,y in zip(finish(latest+1,R,W),due)),"sharp entry boundary")
    delays=[c-u for c,u in zip(finish(B,R,W),R,strict=True)]
    check((possible and B<=latest)==(max(delays)<=D),"exact live condition")
    check((deadline is not None and B<=deadline)==(max(delays+[B])<=D),"joint entry")
    return dict(budget_ns=D,observed_late=sum(q>D for q in delays),
                late_even_without_backlog=sum(t>u for t,u in zip(zero,due)),
                latest_start_for_live_ns=latest if possible else None,
                latest_start_for_both_ns=deadline,
                earlier_start_needed_ns=max(0,B-latest) if possible else None)


def inspect(x,start=None):
    rows=x["tail"]["trace"]
    B=x["rows"][-1][-1] if start is None else start
    R=[q[8] for q in rows]
    C=[q[14] for q in rows]
    base=[B]+C[:-1]
    W=[c-max(t,p)for c,t,p in zip(C,R,base,strict=True)]
    check(finish(B,R,W)==C,"observed replay")
    latency=[c-t for c,t in zip(C,R,strict=True)]
    wait=[max(0,p-t)for p,t in zip(base,R,strict=True)]
    check([u+v for u,v in zip(wait,W)]==latency,"queue decomposition")
    held=[(i+1-bisect_right(C,t))for i,t in enumerate(R)]
    stock=[sum(q[2]for q in rows[bisect_right(C,t):i+1])for i,t in enumerate(R)]
    scheduled=[10*S+i*x["cadence"]for i in range(len(rows))]
    latest_start=max(q[6]-t for q,t in zip(rows,scheduled))
    arrivals=[a-b for a,b in zip(R,scheduled)]
    check(min(arrivals)>=0 and latest_start>=0,"actual production")
    late=finish(0,R,W)
    shift=max(B-R[0],0)
    check(C==[max(a,B+s) for a,s in zip(late,accumulate(W))],"max-plus decomposition")
    first_equal=next((i+1 for i,(a,b) in enumerate(zip(C,late))if a==b),None)
    if first_equal is not None:
        check(C[first_equal-1:]==late[first_equal-1:],"once caught up remains coupled")
    packets=rows[-1][15]
    switch=x["tail"]["progress"]["times"]
    return dict(startup_ns=B,ready_first_ns=R[0],ready_last_ns=R[-1],live_end_ns=C[-1],
         final_recovery_ns=x["tail"]["checked"]-C[-1],peak_held=max(held),peak_payload_bytes=max(stock),
         initial_debt_ns=shift,before_startup=sum(t<B for t in R),preparation_lag_ns=max(arrivals),
         max_start_slip_ns=latest_start,maximum_binding_ns=max(q[8]-q[7] for q in rows),
         max_elapsed_ns=max(latency),max_without_backlog_ns=max(t-u for t,u in zip(late,R)),
         maximum_wait_ns=max(wait),max_service_ns=max(W),sum_service_ns=sum(W),
         single_handover_ns=switch[-1]-switch[0],no_owner_ns=switch[-1]-switch[1],
         arrivals_in_owner_gap=sum(switch[1]<=t<switch[-1] for t in R),first_equal=first_equal,
         residual_ns=C[-1]-late[-1],new_distinct=packets,
         live_positives_per_second=round(packets*S/(C[-1]-R[0]),4),
         from_request_per_second=round(packets*S/C[-1],4),
         per_budget=[bounds(B,R,W,d*S)for d in (6,8)])


def summarize(rows):
    results=[]
    for name,kind,pct,costs,x in rows[1:]:
        data=inspect(x)
        results.append(dict(id=name,stage=kind,quota=pct,resources=costs,**data))
    check(len(results)==12,"pairs")
    return dict(samples=results,qualification="HOLD_NO_GO",independent_producer_cpu=False)


def project(rows,source):
    checker=membership.cohort.load(source)
    result=[]
    for name,kind,pct,costs,x in rows[1:]:
        tail=x["tail"]["trace"]
        for delay in (6*S,8*S):
            for renew in (False,True):
                for extend in (False,True):
                    if any(z[8]-z[7]>membership.G for z in tail):
                        result.append([name,delay,renew,extend,dict(gamma_exceeded=True)])
                        continue
                    doc,paced,stop=membership.document(x,delay,renew,extend)
                    report=checker(doc)
                    check(report["qualification"]=="HOLD_NO_GO" and not report["production_activation"]
                          and report["finite_trace_well_formed"] and report["events_checked"]==len(doc["events"])
                          and not report["uncompleted_tasks"] and not report["unknowns"],"scope")
                    check(report["total_ready_credit"]==2*(len(x["rows"])+len(tail)) and
                          report["credit_partition_exact"] and report["paced_progress_credit"]==2*len(paced),
                          "score accounting")
                    if not report["violations"]:
                        membership.validate(x,report,doc,paced,stop,renew)
                    observed=[int(p["task"][1:]) for p in report["floor_updates"][len(x["rows"]):]
                              if "reader" in p["active_nodes"]]
                    result.append([name,delay,renew,extend,dict(floor=len(report["floor_updates"]),
                          covered=observed,first=report["admissions"],departures=report["departures"],
                          total_paced=len(paced),held=report["declared_contract_holds"],
                          add_ns=doc["window"]["end"]-stop,
                          reasons=[z["code"]for z in report["violations"]],
                          input=report["input_sha256"],output=digest_report(report))])
    return dict(projections=result,sources=membership.cohort.SOURCES,qualification="HOLD_NO_GO")


def digest_report(report):
    return r.digest(r.compact(report))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path)
    p.add_argument("--folder",type=Path,default=D/"observations")
    a=p.parse_args()
    rows=r.load(a.folder)
    report=project(rows,a.source)if a.source else summarize(rows)
    print(json.dumps(report,sort_keys=True,separators=(",",":")))
