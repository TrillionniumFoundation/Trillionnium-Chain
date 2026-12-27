"""Evaluate all predeclared candidates. No fitting pass can consume a test panel."""
import argparse
from collections import Counter
from fractions import Fraction
from itertools import combinations
from pathlib import Path
import sys

from allocate import refit
from fit import np, ratio
from source_rows import Corpus, HERE, NAMES, ORIGIN, check, compact, default_repo, digest
import json


def repeat_fit(repo):
    pins = {"LOCK.md":"20e9712129cbaa908c1211132222f52a8a9366bdbf553bd592c7336ffd39181d",
            "allocate.py":"6e163b42420a25cacd28016fbb77790c46a130f5407a75798b46ce9261d61221",
            "allocation.json":"bedfb26c4828cb0e594c2d189591593b099c76ee34f41066fc8847e5b539e5cc"}
    for f,h in pins.items():
        check(digest((HERE/f).read_bytes())==h,"locked follow-up "+f)
    fitdata = Corpus(repo)
    meta,source,alt,extra = refit(fitdata)
    check(compact(alt)==(HERE/"allocation.json").read_bytes(),"exact second-stage replay")
    check(len(fitdata.inventory())==10,"only the ten fitting files")
    return meta,source,alt,extra


def macro(rows,pred):
    sizes = Counter(row["file"] for row in rows)
    return sum((Fraction(int(row["label"]==p),sizes[row["file"]])
                for row,p in zip(rows,pred,strict=True)),Fraction())/len(sizes)


def contribution(rows,pred,single,routes):
    groups = Counter(row["file"] for row in rows)
    gains = [Fraction() for _ in range(3)]
    counts = [[0,0,0] for _ in range(3)]
    for row,a,b,k in zip(rows,pred,single,routes,strict=True):
        diff = int(a==row["label"])-int(b==row["label"])
        counts[k][0] += 1
        counts[k][1] += diff>0
        counts[k][2] += diff<0
        gains[k] += Fraction(diff,groups[row["file"]]*len(groups))
    check(sum(gains)==macro(rows,pred)-macro(rows,single),"file mass by active route")
    return [n+[ratio(g)] for n,g in zip(counts,gains,strict=True)]


def score(x):
    check(x["comparisons"]==4 and not x["public_reward_eligible"] and not x["future_window_observed"],
          "unchanged scope")
    return [x["wins"],x["losses"],[x["mean_gain_numerator"],x["mean_gain_denominator"]],
            int(x["cluster_gate"]),x["exploratory_score"]]


def gate(reports):
    if "evaluation_a" not in reports:
        return None
    a,b = reports["evaluation_a"],reports["evaluation_b"]
    common = [k for k in range(3) if min(a["marginal"][k][-1],b["marginal"][k][-1])>0]
    whole = min(a["primary"][-1],b["primary"][-1])
    return dict(common=common,minimum_primary=whole,passed=bool(whole and common))


def record(raw,expected,parts,pre,*,legacy=False):
    import evaluation_bundle as e
    from experiments.model_loop import predict
    b = e.verify_bundle(raw,expected,expected_parent=pre["parent"])
    check(b["source_commit"]==ORIGIN,"historical source context")
    model = b["candidate"]
    calib = parts["calibration"]
    experts = [dict(model,deltas=[z]*3) for z in model["deltas"]]
    validation = [macro(calib,e.predict_rows(m,calib)) for m in experts]
    best = validation.index(max(validation))
    check(b["controls"]["best_single"]["deltas"]==experts[best]["deltas"],
          "calibration-selected uniform expert")
    panels = {}
    for kind,data in pre["panels"].items():
        rows = parts[kind]
        result = e.evaluate_bundle(raw,expected,rows,kind,calibration_rows=calib,
                                   expected_parent=pre["parent"])
        check(not any(result[k] for k in ("public_reward_eligible","ordinary_hepta_entry",
                                          "independent_accepted")),"no authority")
        check(result["candidate"]==e.artifact_id(model),"candidate binding")
        x = np.array([r["x"] for r in rows],dtype=np.int64)
        p = result["predictions"]
        check(p==predict(model,x).tolist(),"integer prediction parity")
        singles = [predict(model,x,mode="expert",expert=i).tolist() for i in range(3)]
        route = np.argmax(x@np.array(model["router"],dtype=np.int64).T,axis=1).tolist()
        check(p==[singles[j][i] for i,j in enumerate(route)],"exact routed reconstruction")
        gains = contribution(rows,p,singles[best],route)
        uniform = [macro(rows,s) for s in singles]
        candidate = macro(rows,p)
        selected = macro(rows,e.predict_rows(b["controls"][b["selected"]],rows))
        primary = score(result["primary"])
        check(candidate-selected==Fraction(*primary[2]),"E3 file-weighted difference")
        marginal = [score(z) for z in result["marginal"]]
        for i,item in enumerate(marginal):
            check(candidate-macro(rows,predict(model,x,removed=i).tolist())==Fraction(*item[2]),
                  "expert removal")
        if legacy:
            historical = data["original"]
            if kind=="evaluation":
                check(historical==result,"original numbered cycle")
            else:
                check(historical["predictions"]==p and historical["value_claim"]==result["value_claim"]
                      and historical["whole_gain"]==dict(result["primary"],score=primary[-1])
                      and historical["marginal"]==[dict(s,score=s["exploratory_score"])
                                                   for s in result["marginal"]],"original model results")
        distinct = sum(v[0]>0 for v in gains)>=2
        values = data["pool"]
        panels[kind] = dict(accuracy=ratio(candidate),single=list(map(ratio,uniform)),
                           primary=primary,marginal=marginal,contributions=gains,
                           beats_single=distinct and candidate>max(uniform),
                           beats_pool=distinct and candidate>max(values),
                           vs_calibrated_pool=ratio(candidate-values[pre["pool_index"]]),
                           vs_best_pool=ratio(candidate-max(values)),
                           vs_long=ratio(candidate-data["long"]),
                           vs_history=ratio(candidate-data["history"]),
                           predictions=digest(compact(p)))
    return dict(bundle=expected,artifact=b["candidate_artifact"],selected=b["selected"],
                best_single=best,panels=panels,preliminary=gate(panels))


def replay_trial(corpus,meta,first,extra,second):
    import evaluation_bundle as e
    parent,train,calib,pooled,arms = first
    final,controls,individuals,long_model = second
    name = meta["name"]
    kinds = ("evaluation_a","evaluation_b","consumer") if name=="model" else ("evaluation",)

    def raw(k):
        return corpus._read("model",k) if name=="model" else corpus._read("cycles",name+"/"+k)
    parts = dict(train=train,calibration=calib)
    parts.update({k:json.loads(raw(k)) for k in kinds})
    current = raw("evaluation-bundle")
    key = json.loads(raw("report" if name=="model" else "result"))["evaluation_bundle"]
    archived = e.verify_bundle(current,key,expected_parent=meta["parent"])
    check(archived["controls"]["current"]==parent and archived["controls"]["pooled"]==pooled[1],
          "exact parent and unchanged 120-step pooled control")
    best = extra["plans"][extra["pick"]]["best_fixed"]
    prelim = dict(parent=meta["parent"],pool_index=best,panels={})
    baseline = {}
    for k in kinds:
        rows = parts[k]
        original = json.loads(raw(k+"-result" if name=="model" else "bound-evaluation"))
        values = [macro(rows,e.predict_rows(m,rows)) for m in individuals]
        history = macro(rows,original["predictions"])
        longer = macro(rows,e.predict_rows(long_model,rows))
        prelim["panels"][k] = dict(pool=values,long=longer,history=history,original=original)
        baseline[k] = dict(rows=len(rows),files=len(set(r["file"] for r in rows)),pool=list(map(ratio,values)),
                           long=ratio(longer),history=ratio(history))
    previous = record(current,key,parts,prelim,legacy=True)
    result = []
    for (candidate,refs),expected in zip(arms+[(final,controls)],meta["arms"]+[extra],strict=True):
        wire,identity = e.freeze_bundle(source_commit=archived["source_commit"],
            round_number=archived["round"],parent_release=archived["parent_release"],
            current=parent,candidate=candidate,controls=refs,partitions=parts)
        new = e.verify_bundle(wire,identity,expected_parent=meta["parent"])
        check(new["partitions"]==archived["partitions"] and new["selected"]==expected["selected"]
              and new["control_artifacts"]==expected["control_artifacts"]
              and new["candidate_artifact"]==expected["artifact"],"frozen identity and score lineage")
        result.append(record(wire,identity,parts,prelim))
    return dict(name=name,control=baseline,archive=previous,arms=result,choice=meta["choice"],
                pool_index=best,first_recommendation=meta["development_choice"],
                second_recommendation=extra["development_choice"]),parts


def overlaps(groups):
    def collect(datasets):
        rows = [row for items in datasets.values() for row in items]
        return {k:{r[k] for r in rows} for k in ("file","source_content_sha256","id")}
    values = {k:collect(v) for k,v in groups.items()}
    return [[a,b,{tag:len(values[a][tag]&values[b][tag]) for tag in values[a]}]
            for a,b in combinations(values,2)]


def run(repo):
    meta,parts,alt,extra = repeat_fit(repo)
    evaluation = Corpus(repo)
    trials = []
    sets = {}
    for name,one,two in zip(NAMES,meta["trials"],alt["trials"],strict=True):
        check(name==one["name"]==two["name"],"trial order")
        record,sets[name] = replay_trial(evaluation,one,parts[name],two,extra[name])
        trials.append(record)
    return dict(trials=trials,overlap=overlaps(sets),public_evaluation_files=evaluation.inventory(),
                public_reward_eligible=False,production_activation=False,ordinary_hepta_entry=False)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,default=default_repo())
    args = p.parse_args()
    sys.stdout.buffer.write(compact(run(args.repo.resolve())))
