"""Independent grouped arithmetic, deterministic model checks and original E3 readback."""
from collections import defaultdict
from fractions import Fraction
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from pinned import HERE, check, compact, digest

PANELS = ("evaluation_a", "evaluation_b", "consumer")
CONTROL = ("current", "best_single", "mean_merge", "pooled")


def ratio(x):
    return [x.numerator, x.denominator]


def uniform(router, radius=8, bias=8):
    """Exact fixed route over an integer coordinate box and a fixed bias."""
    check(type(radius) is int and radius>=0 and type(bias) is int and len(router)>0 and
          len(router[0])>=1 and all(len(r)==len(router[0]) and all(type(v) is int for v in r)
                                   for r in router), "router domain")
    for i, row in enumerate(router):
        for j, other in enumerate(router):
            diff = [a-b for a,b in zip(row,other,strict=True)]
            low = bias*diff[-1] - radius*sum(map(abs,diff[:-1]))
            # Competitors with a lower index win exact ties.
            if low < int(j < i):
                break
        else:
            return i
    return None


def fixed_route(model):
    """Subtract the first class from every effective row, preserving all argmax ties."""
    chosen = uniform(model["router"])
    if chosen is None:
        return None
    base, delta = model["base"], model["deltas"][chosen]
    active = [[a+b for a,b in zip(u,v,strict=True)] for u,v in zip(base,delta,strict=True)]
    return [[v-z for v,z in zip(row,active[0],strict=True)] for row in active]


def equivalent(model,control):
    active = fixed_route(model)
    return active is not None and active == fixed_route(control)


def file_values(rows, pred):
    counts = defaultdict(list)
    for row, label in zip(rows,pred,strict=True):
        counts[row["file"]].append(int(row["label"]==label))
    return {name:Fraction(sum(bits),len(bits)) for name,bits in counts.items()}


def accuracy(rows,pred):
    v = file_values(rows,pred)
    return sum(v.values(),Fraction())/len(v)


def score(rows, given, ref, observed):
    a, b = file_values(rows,given), file_values(rows,ref)
    diffs = [a[key]-b[key] for key in a]
    mean = sum(diffs,Fraction())/len(diffs)
    w,l = sum(t>0 for t in diffs),sum(t<0 for t in diffs)
    # Count sign strings by how many wins they contain, starting with the empty string.
    ways = [1]
    for _ in range(w+l):
        ways = [x+y for x,y in zip([0]+ways, ways+[0])]
    yes = len(diffs)>=20 and mean>0 and w>l and 80*sum(ways[w:])<=sum(ways)
    credit = int(mean*10**6) if yes else 0
    check((len(diffs),w,l,mean.numerator,mean.denominator,yes,credit)==tuple(observed[k] for k in (
        "clusters","wins","losses","mean_gain_numerator","mean_gain_denominator","cluster_gate",
        "exploratory_score")), "independent directional and macro gates")
    check(observed["comparisons"]==4 and not any(observed[k] for k in (
        "public_reward_eligible","future_window_observed","caller_future_window_claim")),
        "unchanged gate boundary")
    return [w,l,ratio(mean),credit]


def filter_ab(panels):
    a,b = (panels[p] for p in PANELS[:2])
    shared = [i for i in range(3) if a["experts"][i][-1]>0 and b["experts"][i][-1]>0]
    whole = min(a["primary"][-1],b["primary"][-1])
    return dict(primary_minimum=whole, common_experts=shared, eligible=bool(whole and shared))


def original(inputs,raw,datasets,bundle,expected):
    from experiments.settle_model import verify_observation
    import evaluation_bundle as e
    # The existing adapter opens named files. Supply exact public Git bytes only.
    with TemporaryDirectory(prefix=".observation-", dir=HERE) as d:
        for name in ("evaluation-bundle","calibration","model","report",
                     "evaluation_a","evaluation_b","evaluation_a-result","evaluation_b-result"):
            (Path(d)/(name+".json")).write_bytes(inputs.data(name))
        result, model = verify_observation(d,expected)
    check(model==bundle["candidate"],"actual historical candidate")
    panels = {}
    for name in PANELS:
        record = json.loads(inputs.data(name+"-result"))
        observed = e.evaluate_bundle(raw,expected,datasets[name],name,
                                     calibration_rows=datasets["calibration"])
        check(observed["predictions"]==record["predictions"] and
              observed["value_claim"]==record["value_claim"] and
              dict(observed["primary"],score=observed["primary"]["exploratory_score"])==record["whole_gain"]
              and [dict(o,score=o["exploratory_score"]) for o in observed["marginal"]]==record["marginal"],
              "historical panel")
        check(result["results"][name]["predictions"]==record["predictions"],"same report")
        panels[name] = dict(primary=[observed["primary"]["exploratory_score"]],
                            experts=[[q["exploratory_score"]] for q in observed["marginal"]])
    return dict(artifact=e.artifact_id(model), selected=bundle["selected"], panels=panels,
                preliminary=filter_ab(panels))


def subset(bundle,datasets,plan,mask,old_predictions):
    import model_attribution as a
    import evaluation_bundle as e
    import evaluation
    model = a._subset_model(plan,mask)
    calib = datasets["calibration"]
    controls = e.control_models(plan["parent"],model,calib,bundle["controls"]["pooled"]["base"])
    raw,key = e.freeze_bundle(source_commit=bundle["source_commit"],round_number=bundle["round"],
                parent_release=bundle["parent_release"], current=plan["parent"], candidate=model,
                controls=controls,partitions=datasets)
    new = e.verify_bundle(raw,key,expected_parent=bundle["parent_artifact"])
    check(new["partitions"]==bundle["partitions"] and key!=plan["evaluation_bundle"],
          "same partitions and distinct study bundle")
    candidate = e.predict_rows(model,calib)
    baseline = e.predict_rows(plan["parent"],calib)
    check(accuracy(calib,candidate)>=accuracy(calib,baseline) and equivalent(model,controls["best_single"]),
          "slot zero is at least tied with the other two and matches best single")
    check(controls["best_single"]["deltas"]==[model["deltas"][0]]*3,"actual chosen expert")
    values = {k: accuracy(calib,e.predict_rows(controls[k],calib)) for k in CONTROL}
    strongest = max(CONTROL,key=lambda k:values[k])
    check(strongest==new["selected"] and values=={k:Fraction(*map(int,v))
          for k,v in new["control_macro_scores"].items()}, "calibration selection")
    equal = equivalent(model,controls[strongest])
    panels = {}
    counts = 0
    for name in PANELS:
        rows = datasets[name]
        report = e.evaluate_bundle(raw,key,rows,name,calibration_rows=calib,
                                   expected_parent=bundle["parent_artifact"])
        cand = report["predictions"]
        primary = e.predict_rows(controls[strongest],rows)
        original_parent,old_reference = old_predictions[name]
        check(all(not report[k] for k in ("public_reward_eligible","ordinary_hepta_entry","independent_accepted")),
              "no use authority")
        check(report["candidate"]==e.artifact_id(model) and report["selected_reference"]==strongest and
              report["reference_artifact"]==e.artifact_id(controls[strongest]),"actual comparator")
        check(not equal or cand==primary,"universal identity agrees with observed rows")
        # The entire parent had zero deltas. Only expert zero changes.
        expert = [score(rows,cand,original_parent if i==0 else cand,item)
                  for i,item in enumerate(report["marginal"])]
        old = score(rows,cand,old_reference,evaluation.assess(rows,cand,old_reference))
        observed = score(rows,cand,primary,report["primary"])
        panels[name] = dict(primary=observed,experts=expert,archived_control=old,
                            accuracy=ratio(accuracy(rows,cand)), predictions=digest(compact(cand)))
        accounting = report["value_claim"]["verification"]
        check(accounting["evaluation_prediction_rows"]==8*len(rows) and
              accounting["calibration_prediction_rows"]==4*len(calib), "reported prediction rows")
        counts += 8*len(rows)+4*len(calib)
    return dict(mask=mask,bundle=key,artifact=e.artifact_id(model), selected=strongest,
                control_artifact=e.artifact_id(controls[strongest]), same_active_map=equal,
                calibration={k:ratio(v) for k,v in values.items()},panels=panels,
                preliminary=filter_ab(panels), evaluator_rows=counts)


def run(inputs):
    import model_attribution as a
    import evaluation_bundle as e
    report = inputs.read("report")
    expected = report["bundle"]
    raw = inputs.data("evaluation-bundle")
    for k,h in report["input_files_sha256"].items():
        check(digest(inputs.data(k.removesuffix(".json")))==h,"original campaign input "+k)
    bundle = e.verify_bundle(raw,expected)
    data = {key:json.loads(inputs.data(key)) for key in bundle["partitions"]}
    old = original(inputs,raw,data,bundle,expected)
    plan = a.verify_attribution_plan(inputs.archive("evaluation_a-plan"),inputs.read("evaluation_a-result")["plan"],
             expected_parent=bundle["parent_artifact"],expected_bundle=expected)
    check(plan["contract"]["slot"]==0 and plan["parent"]==bundle["controls"]["current"] and
          not any(x for delta in plan["parent"]["deltas"] for row in delta for x in row)
          and not any(x for row in plan["parent"]["router"] for x in row),"frozen family")
    old_pred = {name:[e.predict_rows(bundle["controls"][key],data[name]) for key in ("current",bundle["selected"])]
                for name in PANELS}
    variants = [subset(bundle,data,plan,mask,old_pred) for mask in range(1<<len(plan["groups"]))]
    return dict(original=old, variants=variants,
                partitions={k:[len(v),len({row["file"] for row in v})] for k,v in data.items()})


if __name__ == "__main__":
    import sys
    from pinned import Inputs,repository
    inputs = Inputs(repository())
    sys.stdout.buffer.write(compact(run(inputs)))
