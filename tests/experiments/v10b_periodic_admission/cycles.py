"""Replay the released quota records without invoking a new native service."""
import json
from pathlib import Path
import sys
import period
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_quota_handoff"))
import receipt as r


def measure(x):
    a,w,b,lead,p=period.observed(x)
    limits=[period.evaluate(a,w,b,lead,d,p) for d in (6*10**9,8*10**9)]
    trace=x["tail"]["trace"]
    for row in limits:
        d=row["deadline_ns"]
        row["from_ready_misses"]=sum(q[14]-q[8]>d for q in trace)
        row["opening_within_budget"]=b<=d
        row["qualification_made"]=False
        period.require(row["from_ready_misses"]<=row["misses"],"origins")
    return dict(blocks=len(a),a_total_ns=sum(a),w_total_ns=sum(w),b_ns=b,
                max_isolated_ns=max(t+u for t,u in zip(a,w)),budgets=limits)


def report():
    trials=[]
    for name,kind,pct,costs,x in r.load()[1:]:
        trials.append(dict(id=name,stage=kind,quota=pct,**measure(x)))
    return dict(trials=trials,measured_infinite_trace=False,qualification="HOLD_NO_GO",production=False)


if __name__=="__main__":
    print(json.dumps(report(),sort_keys=True,indent=2))
