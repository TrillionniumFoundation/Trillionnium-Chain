"""Joint cold-prefix, planned-arrival, live handover and retained-view checks."""
import argparse
import json
from pathlib import Path
import sys
import store_trace as t
from store_trace import HERE,check,read
import overlap
import entry
sys.path.insert(0,str(HERE.parent/"v10b_periodic_admission"))
import cycles
S=10**9


def view_clock(x):
    # Old times refer to a distinct clock. Give no inherited score credit until
    # every retained packet and the owner ledger have been checked again.
    k=x["prior"][0]
    y=dict(x,rows=[row[:-1]+[x["opened"]] for row in x["rows"][:k]]+x["rows"][k:])
    check(len(y["rows"])==128 and y["rows"][k][-1]>y["opened"]>0,"new view time")
    return y


def one(name,k,ms,cost,x,change):
    current=overlap.inspect(x)
    limits=cycles.measure(x)
    check(current["new_distinct"]==12800 and current["startup_ns"]==limits["b_ns"],"same reader")
    combined=[]
    for q,r in zip(current["per_budget"],limits["budgets"],strict=True):
        check(q["observed_late"]==r["from_ready_misses"] and q["budget_ns"]==r["deadline_ns"],
              "release origin")
        due=r["deadline_ns"]
        check(r["request_period_ns"]==ms*10**6,"requested spacing")
        observed=limits["b_ns"]<=due and r["misses"]==0
        check(observed==(max(limits["b_ns"],r["measured_max_ns"])<=due),"joint opening")
        combined.append(dict(budget=due,observed=observed,
             replay=r["sustained_on_replay"] and r["opening_within_budget"],
             binding_model=current["maximum_binding_ns"]<=S))
    old=x["prior"]
    check(k==old[0] and x["opened"]<limits["b_ns"],"retained count")
    return dict(name=name,k=k,interval_ms=ms,resources=cost,prior=old,
                recheck_ns=x["opened"]-old[-1],opened_ns=x["opened"],
                remaining_ns=limits["b_ns"]-x["opened"],
                changed_counters=change,live=current,plan=limits,combined=combined)


def report(rows):
    data=[one(*row)for row in rows[1:]]
    variants={}
    for v in data:
        variants.setdefault((v["interval_ms"],v["k"]),[]).append(v)
    check(len(variants)==6 and all(len(v)==2 for v in variants.values()),"six pairs")
    summary=[]
    for (ms,k),group in sorted(variants.items()):
        for i in range(2):
            flags=[x["combined"][i]for x in group]
            summary.append(dict(interval_ms=ms,k=k,budget=flags[0]["budget"],
                observed=sum(z["observed"]for z in flags),both_repeat=all(z["replay"]for z in flags),
                both_binding=all(z["binding_model"]for z in flags),
                name=[x["name"]for x in group]))
    return dict(rows=data,pairs=summary,production=False,qualification="HOLD_NO_GO")


def projections(rows,source):
    prepared=[("pilot","smoke",25,None,None)]
    for name,k,ms,cost,x,change in rows[1:]:
        prepared.append((name,"paced",25,cost,view_clock(x)))
    return dict(standard=overlap.project(prepared,source),boundaries=entry.run(prepared,source))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path)
    p.add_argument("--folder",type=Path,default=HERE/"observations")
    a=p.parse_args()
    observed=t.collect(a.folder)
    data=report(observed)if a.source is None else projections(observed,a.source)
    print(json.dumps(data,sort_keys=True,separators=(",",":")))
