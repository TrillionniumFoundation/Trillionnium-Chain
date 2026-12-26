"""An existing store can expose the retained prefix only after full reopening checks."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import records as r
from records import check,compact,D
sys.path.insert(0,str(D.parent/"v10b_quota_entry"))
import deadlines as d
import read_entry as cold


def baseline():
    groups={64:[],256:[]}
    for _,b,q,n,_,x in cold.load(cold.c.HERE.parent/"v10b_quota_entry/observations"):
        if n==128 and q==25:
            groups[b].append((x["opened"],d.timing.measured_load(x)))
    check(all(len(x)==4 for x in groups.values()),"fixed cold controls")
    return groups


def clock(obj,k,extra=0):
    x=obj["result"]
    done=[extra+x["opened"]]*k+[extra+z[-1] for z in x["rows"]]
    ready=[(h-d.B)*d.S for h in range(1,d.N+1)]
    check(len(done)==len(ready)==d.N and extra>=0 and done[-1]>=ready[-1],"schedule")
    return extra+x["opened"],done,ready


def slack(backlog,succ,budget):
    return min(budget-backlog,d.S+budget-succ)


def one(record,controls):
    tag,b,n,k,receipt,parts=record
    obj=parts[-1]
    x=obj["result"]
    check(n==128 and len(parts)==1+(k>0),"receiver pair")
    op,done,ready=clock(obj,k)
    backlog,terminal=done[-2:]
    forecasts=[setup+sum(t[k:-1])for setup,t in controls[b]]
    observed=backlog-op
    by_cost=[observed-sum(t[k:-1])for setup,t in controls[b]]
    check(all(backlog-f==op-setup+y for f,(setup,_),y in zip(forecasts,controls[b],by_cost,strict=True)),
          "split retrospective error")
    windows=[]
    for budget in d.WINDOW:
        due=[j+budget for j in ready]
        q=d.first(op,done,due)
        margin=slack(backlog,terminal,budget)
        check((margin>=0)==(q<=budget),"two remaining deadlines")
        windows.append(dict(budget=budget,first_ns=q,margin_ns=margin,on_time=margin>=0,
                            with_fixture=margin>=obj["input_ns"],cold_votes=sum(f<=budget for f in forecasts)))
    run=receipt["runs"][-1]
    prior=receipt["runs"][0]if k else {}
    return dict(job=tag,batch=b,k=k,prior_ns=prior.get("wall_ns",0),reader_ns=run["wall_ns"],
                total_process_ns=sum(q["wall_ns"]for q in receipt["runs"]),
                total_cpu_ns=sum(q["cpu_ns"]for q in receipt["runs"]),reader_cpu_ns=run["cpu_ns"],
                file_ns=obj["input_ns"],store_ns=x["available"],evidence_ns=op-x["available"],
                prefix_ready_ns=op,suffix_ns=observed,backlog_ns=backlog,release_ns=x["release"],
                last_ns=terminal,recovery_ns=x["checked"]-terminal,all_checked_ns=x["checked"],
                predictions_ns=forecasts,suffix_only_error_ns=by_cost,windows=windows)


def describe(items):
    controls=baseline()
    rows=[one(item,controls) for item in items if item[2]==128]
    groups=[]
    check(len(rows)==24 and r.PLAN==r.PLAN[::-1],"both orders")
    for b,k in sorted({tuple(u)for u in r.PLAN}):
        pair=[z for z in rows if z["batch"]==b and z["k"]==k]
        check(len(pair)==2,"pair")
        est=pair[0]["predictions_ns"]
        values=[z["backlog_ns"] for z in pair]
        groups.append(dict(batch=b,k=k,backlog_ns=values,cold_range=[min(est),max(est)],
            positions=["below" if y<min(est) else "above" if y>max(est) else "within" for y in values],
            windows=[dict(budget=w,original=sum(z["windows"][i]["on_time"]for z in pair),
                          including_file=sum(z["windows"][i]["with_fixture"]for z in pair))
                     for i,w in enumerate(d.WINDOW)]))
    return dict(rows=rows,groups=groups,production=False,snapshot_qualification=False)


def formal(items,source):
    checker=d.timing.cohort.load(source)
    output=[]
    for name,b,n,k,receipt,parts in items:
        if n!=128:
            continue
        obj=parts[-1]
        for extra in (0,obj["input_ns"]):
            op,done,ready=clock(obj,k,extra)
            for budget in d.WINDOW:
                due=[t+budget for t in ready]
                q=d.first(op,done,due)
                for mode,at in (("earliest",q),("deadline",budget)):
                    data=d.document(dict(opened=op),ready,due,done,budget,at)
                    result=checker(data)
                    ok=at>=q
                    check(result["finite_trace_well_formed"] and result["declared_contract_holds"] is ok
                          and not result["unknowns"] and not result["uncompleted_tasks"]
                          and result["events_checked"]==514 and len(result["floor_updates"])==128,
                          "original cohort agreement")
                    check(result["qualification"]=="HOLD_NO_GO" and not any(result[z]for z in
                          ("production_activation","native_chain_growth_qualified",
                           "native_common_prefix_qualified","native_chain_quality_qualified",
                           "physical_resource_cost_authenticated")),"scope")
                    if ok:
                        check(result["admissions"]==1 and not result["violations"],"accepted entry")
                        observed=[x["time"]-d.J for x in result["floor_updates"]if "follower" in x["active_nodes"]]
                        check(observed==[u for u in due if u>=at],"deadline coverage")
                    else:
                        check(result["violations"],"late cut")
                    output.append([name,extra,budget,mode,at,ok,result["input_sha256"],
                                   hashlib.sha256(compact(result)).hexdigest()])
    check(len(output)==192,"declared schedule")
    return dict(results=output,sources=d.timing.cohort.SOURCES,qualified=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path)
    p.add_argument("--folder",type=Path,default=D/"observations")
    args=p.parse_args()
    items=r.collect(args.folder)
    report=describe(items) if args.source is None else formal(items,args.source)
    print(json.dumps(report,sort_keys=True,separators=(",",":")))
