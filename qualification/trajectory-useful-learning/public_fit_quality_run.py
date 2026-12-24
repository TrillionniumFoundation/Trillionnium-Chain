"""Evaluate a separately frozen candidate on already exposed public partitions."""
import argparse
import json
from pathlib import Path

import public_fit_quality as quality
import public_fit_quality_seal as seal
import public_native_fit as source
import public_native_fit_full as full
import public_native_fit_run as first
from public_native_fit import HERE,require,canonical
from evaluation import macro_accuracy
from evaluation_bundle import evaluate_bundle,predict_rows


SEALED = "b062a2a4e9fa49c6adf6cceacb1af4a2022fddb7cd1e36be786160ddf762476d"
LOCK = HERE/"public_fit_quality_lock.json"


def run_predictions(model,rows):
    vectors = [row["x"] for row in rows]
    parts = quality.positions([row["file"] for row in rows])
    return quality.observe(model,vectors,parts)


def metric(rows,choices):
    return dict(correct=sum(r["label"]==c for r,c in zip(rows,choices,strict=True)),
                file_accuracy=str(macro_accuracy(rows,choices)))


def mode_values(traces,mode):
    return {k:[row[mode] for row in trace] for k,trace in traces.items()}


def inspect_panel(rows,calibration,part,bundle,data,digest):
    models = dict(candidate=bundle["candidate"],**bundle["controls"])
    observed = {name:run_predictions(model,rows) for name,model in models.items()}
    formal = evaluate_bundle(data,digest,rows,part,calibration_rows=calibration)
    require(formal["public_reward_eligible"] is False and formal["independent_accepted"] is False,
            "admission scope")
    selected = bundle["selected"]
    require(selected==formal["selected_reference"],"changed calibration choice")
    cold = mode_values(observed,"cold")
    require(cold["candidate"]==formal["predictions"] and all(
            cold[k]==predict_rows(models[k],rows) for k in bundle["controls"]),"integer replay")
    require(formal["control_correct"]=={k:metric(rows,cold[k])["correct"] for k in bundle["controls"]},
            "control metrics")
    summary = dict(chosen=selected,oracle=quality.oracle(rows,observed["candidate"],cold[selected]),modes={})
    for mode in quality.MODES:
        predictions = mode_values(observed,mode)
        expected = formal["primary"] if mode=="cold" else None
        comparisons = quality.comparison(rows,predictions["candidate"],predictions[selected],expected)
        summary["modes"][mode] = dict(
            metrics={k:metric(rows,v) for k,v in predictions.items()},versus_selected=comparisons,
            candidate_change=full.delta(rows,cold["candidate"],predictions["candidate"]))
    return summary,observed


def future_control(rows,model,expected):
    replaced = [dict(r,label=(r["label"]+1)%3) for r in rows]
    require(run_predictions(model,replaced)==expected,"label affected prediction")
    parts = quality.positions([r["file"] for r in rows])
    vectors = [r["x"] for r in rows]
    changes = []
    for part in parts:
        if len(part)>1:
            i = part[-1]
            delta = -1 if vectors[i][0]==8 else 1
            vectors[i] = [vectors[i][0]+delta]+vectors[i][1:]
            changes.append(i)
    altered = quality.observe(model,vectors,parts)
    require(all(a==b for i,(a,b) in enumerate(zip(expected,altered,strict=True)) if i not in changes),
            "lookahead or cross-file leak")
    return dict(labels_replaced=len(replaced),suffixes_changed=len(changes),
                unchanged_checks=len(rows)-len(changes))


def old_memory(rows,trace):
    record = json.loads((HERE/"public_native_fit_full_results.json").read_bytes(),
                        object_pairs_hook=source.unique)["observations"]["current"]
    cold = [r["cold"] for r in trace]
    memory = [r["native"] for r in trace]
    require(full.delta(rows,cold,memory)==record["memory_change"],"memory drift")
    for mode,predictions in (("cold",cold),("file_memory",memory)):
        aggregate = full.score(rows,predictions)
        require(all(record[mode][k]==v for k,v in aggregate.items()),"native discrepancy")


def run():
    before = first.sha(Path(__file__))
    require(first.sha(LOCK)==SEALED,"unsealed model")
    frozen,data,model,old,groups,cost = seal.setup()
    require(seal.serialize(frozen).encode()==LOCK.read_bytes(),"different frozen candidate")
    modified = [dict(row,label=(row["label"]+1)%3) if row["split"] in seal.PARTS else row
                for rows in groups.values() for row in rows]
    second,pooled,training = quality.fit([row for row in modified if row["split"]=="train"],
                                        old["controls"]["current"]["base"])
    require(second==model["candidate"] and pooled==model["controls"]["pooled"]["base"] and
            training==frozen["training"],"evaluation labels affected fitting")
    measurements = {}
    for part in seal.PARTS:
        rows = groups[part]
        calibration = groups["calibration"]
        prior,previous = inspect_panel(rows,calibration,part,old,canonical(old),first.BUNDLE)
        current,now = inspect_panel(rows,calibration,part,model,data,frozen["bundle"])
        if part=="consumer":
            old_memory(rows,previous["candidate"])
        negative = future_control(rows,model["candidate"],now["candidate"])
        for mode in quality.MODES:
            targets,base = mode_values(now,mode),mode_values(previous,mode)
            result = current["modes"][mode]
            result["versus_old_selected"] = quality.comparison(rows,targets["candidate"],base[old["selected"]])
            result["versus_old_candidate"] = quality.comparison(rows,targets["candidate"],base["candidate"])
        cold = current["modes"]["cold"]
        passed = cold["versus_selected"]["cluster_gate"] and cold["versus_old_selected"]["cluster_gate"]
        measurements[part] = dict(original=prior,ridge=current,cold_joint_gate=passed,
                                  prediction_controls=negative)
    require(first.sha(LOCK)==SEALED and first.sha(Path(__file__))==before and seal.pins()==frozen["pins"],
            "changed inputs")
    report = dict(schema="public-file-weighted-ridge-observation-v1",lock=SEALED,runner=before,
                  joint_gate_all_partitions=all(m["cold_joint_gate"] for m in measurements.values()),
                  observations=measurements,old_consumer_memory_reconciled=True,training_repeated=True,
                  new_independent_files=0,quality_admission=False,production=False,
                  external_execution=False,payment=False,authority=False)
    return report,cost


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--times",type=Path,required=True)
    args = parser.parse_args()
    report,times = run()
    with args.times.open("x") as f:
        f.write(seal.serialize(times))
    print(seal.serialize(report),end="")
