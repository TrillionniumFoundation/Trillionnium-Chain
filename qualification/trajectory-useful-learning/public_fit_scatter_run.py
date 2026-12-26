"""Use the public verifier and also the previous calibrator without changing its choice."""
import argparse
from pathlib import Path
from collections import Counter
from time import process_time_ns,monotonic_ns

import public_fit_capacity as capacity
import public_fit_quality as q
import public_fit_quality_run as prev
import public_fit_quality_seal as old
import public_fit_scatter as scatter
import public_fit_scatter_seal as seal
from public_native_fit import HERE,require
from public_native_fit_run import sha
from evaluation_bundle import predict_rows


def compare(rows,model,base,reference):
    trace = prev.run_predictions(model,rows)
    current = [s["cold"] for s in trace]
    require(current==predict_rows(model,rows),"deployed versus research")
    prior = predict_rows(base,rows)
    controls = {str(g):[s["experts"][i] for s in trace] for i,g in enumerate(scatter.GAMMA)}
    by = {k:dict(metrics=prev.metric(rows,r),against=q.comparison(rows,current,r)) for k,r in controls.items()}
    return dict(integer=prev.metric(rows,current),prior=prev.metric(rows,prior),
                vs_previous=q.comparison(rows,current,prior),vs_reference=q.comparison(rows,current,reference),
                experts=by,ceiling=q.oracle(rows,trace,reference),
                usage=dict(Counter(str(scatter.GAMMA[r["route"]]) for r in trace)))


def outer(train,calibration,i,scatter_seed):
    left,right = capacity.split(train,i)
    base,_,_ = q.fit(left,scatter_seed)
    model,_,meta,cost = scatter.fit(left,base)
    selected,control = capacity.choose(calibration,base)
    reference = predict_rows(control,right)
    return dict(fold=i,fit=meta,files=len(set(r["file"] for r in right)),rows=len(right),
                prior_selected=selected,outcome=compare(right,model,base,reference)),cost


def run():
    lock,timing,payload,verified,ridge,groups = seal.setup()
    path = HERE/"public_fit_scatter_lock.json"
    require(old.serialize(lock).encode()==path.read_bytes(),"different lock")
    nested,times = [],[]
    for i in range(5):
        data,cost = outer(groups["train"],groups["calibration"],i,ridge["candidate"]["base"])
        nested.append(data)
        times.append(cost)
    panels = {}
    start = process_time_ns(),monotonic_ns()
    for tag in old.PARTS:
        rows = groups[tag]
        primary,obs = prev.inspect_panel(rows,groups["calibration"],tag,verified,payload,lock["bundle"])
        fixed = predict_rows(ridge["controls"][ridge["selected"]],rows)
        more = compare(rows,verified["candidate"],ridge["candidate"],fixed)
        leakage = prev.future_control(rows,verified["candidate"],obs["candidate"])
        panels[tag] = dict(primary=primary,fixed=more,prefix=leakage)
    duration = dict(cpu_ns=process_time_ns()-start[0],wall_ns=monotonic_ns()-start[1])
    return dict(lock=sha(path),panels=panels,outer=nested,production=False,payment=False,authority=False,
                new_independent_files=0),dict(rebuild=timing,outer=times,panels=duration)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--times",type=Path,required=True)
    args = p.parse_args()
    result,clock = run()
    with args.times.open("x") as stream:
        stream.write(old.serialize(clock))
    print(old.serialize(result),end="")
