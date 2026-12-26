"""Seal the new fit before scoring. Only existing, already observed public partitions are used."""
import argparse
import json
from pathlib import Path
from time import monotonic_ns,process_time_ns

import public_fit_capacity as capacity
import public_fit_quality as q
import public_fit_quality_run as evaluation
import public_fit_quality_seal as old
import public_fit_scatter as scatter
import public_fit_specialists as specialist
from public_native_fit import HERE,require
from public_native_fit_run import sha
from evaluation_bundle import control_models,predict_rows,select_reference

LOCK = HERE/"public_fit_specialists_lock.json"
SCATTER = HERE/"public_fit_scatter_lock.json"
PROGRAMS = ("public_fit_specialists_protocol.md","public_fit_specialists.py","public_fit_specialists_run.py",
            "public_fit_specialists_test.py","public_fit_capacity.py","public_fit_scatter.py",
            "public_fit_quality.py","public_fit_quality_seal.py","public_fit_quality_run.py")
PLAN = "575f8af2c9ef99d4addeae3edd0c54f824e725be"


def setup():
    previous,_,ridge,original,groups,_ = old.setup()
    require(old.serialize(previous).encode()==evaluation.LOCK.read_bytes() and
            sha(evaluation.LOCK)==evaluation.SEALED,"earlier ridge")
    bank,pooled,detail,_ = scatter.fit(groups["train"],ridge["candidate"])
    check,_,variance = old.freeze(groups,original,bank,pooled,detail)
    pinned = json.loads(SCATTER.read_bytes())
    require(all(check[k]==pinned[k] for k in ("bundle","candidate","control_artifacts","chosen")),
            "earlier scatter")
    model,single,info,clocks = specialist.fit(groups["train"],ridge["candidate"])
    lock,payload,candidate = old.freeze(groups,original,model,single,info)
    lock.update(schema="public-fit-directional-specialists-v1",plan=PLAN,
                programs={n:sha(HERE/n) for n in PROGRAMS},
                ridge_lock=evaluation.SEALED,scatter_lock=sha(SCATTER),
                references={k:v["control_artifacts"][v["selected"]]
                            for k,v in dict(ridge=ridge,scatter=variance).items()})
    return lock,payload,candidate,ridge,variance,groups,clocks


def panel(rows,name,bundle,payload,lock,groups,ridge,variance):
    primary,traces = evaluation.inspect_panel(rows,groups["calibration"],name,bundle,payload,lock["bundle"])
    trace = traces["candidate"]
    pred = [s["cold"] for s in trace]
    fixed = {}
    for key,prior in dict(ridge=ridge,scatter=variance).items():
        reference = predict_rows(prior["controls"][prior["selected"]],rows)
        actual = predict_rows(prior["candidate"],rows)
        fixed[key] = dict(selected=prior["selected"],metric=evaluation.metric(rows,reference),
                          versus_selected=q.comparison(rows,pred,reference),
                          versus_previous=q.comparison(rows,pred,actual),oracle=q.oracle(rows,trace,reference))
    ok = primary["modes"]["cold"]["versus_selected"]["cluster_gate"] and all(
        r["versus_selected"]["cluster_gate"] for r in fixed.values())
    return dict(primary=primary,previous=fixed,accepted=ok,
                routes=[sum(s["route"]==k for s in trace) for k in range(3)],
                prefix=evaluation.future_control(rows,bundle["candidate"],trace))


def outer(train,calibration,current,k):
    learn,held = capacity.split(train,k)
    ridge,pooled,_ = q.fit(learn,current["base"])
    variance,uniform,_,_ = scatter.fit(learn,ridge)
    candidate,one,_,_ = specialist.fit(learn,ridge)
    decisions = predict_rows(candidate,held)
    reports = {}
    for key,(model,single) in dict(ridge=(ridge,pooled),scatter=(variance,uniform),
                                    candidate=(candidate,one)).items():
        controls = control_models(current,model,calibration,single)
        chosen,_ = select_reference(calibration,{name:predict_rows(m,calibration) for name,m in controls.items()})
        ref = predict_rows(controls[chosen],held)
        reports[key] = dict(selected=chosen,against=q.comparison(held,decisions,ref),
                            routed=q.comparison(held,decisions,predict_rows(model,held)))
    return dict(fold=k,held_files=len({r["file"] for r in held}),held_rows=len(held),
                metric=evaluation.metric(held,decisions),comparisons=reports)


def run():
    lock,payload,candidate,ridge,variance,groups,clocks = setup()
    require(LOCK.read_bytes()==old.serialize(lock).encode(),"changed fit")
    start,cpu = monotonic_ns(),process_time_ns()
    panels = {part:panel(groups[part],part,candidate,payload,lock,groups,ridge,variance) for part in old.PARTS}
    clocks["panel"] = dict(wall_ns=monotonic_ns()-start,cpu_ns=process_time_ns()-cpu)
    start,cpu = monotonic_ns(),process_time_ns()
    nested = [outer(groups["train"],groups["calibration"],candidate["controls"]["current"],k)
              for k in range(5)]
    require(sum(r["held_rows"] for r in nested)==1601 and sum(r["held_files"] for r in nested)==189,
            "outer coverage")
    clocks["outer"] = dict(wall_ns=monotonic_ns()-start,cpu_ns=process_time_ns()-cpu)
    return dict(lock=sha(LOCK),panels=panels,outer=nested,passed=sum(v["accepted"] for v in panels.values()),
                production=False,authority=False,payment=False,new_independent_files=0),clocks


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase",choices=("seal","score"))
    parser.add_argument("--times",type=Path)
    args = parser.parse_args()
    if args.phase=="seal":
        print(old.serialize(setup()[0]),end="")
    else:
        require(args.times is not None,"timing file")
        result,timing = run()
        with args.times.open("x") as output:
            output.write(old.serialize(timing))
        print(old.serialize(result),end="")
