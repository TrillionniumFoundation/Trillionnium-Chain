"""Report achievable file support and actual outcomes without changing the trained choices."""
import argparse
from collections import Counter
from fractions import Fraction
import json
import math
from pathlib import Path
import sys

from coverage_fit import (HERE,PREVIOUS,Corpus,accuracy,check,compact,coverage,default_repo,
                          digest,generate,np,ratio)


def gate(wins,losses,total,gain):
    m = wins+losses
    direction = 80*sum(math.comb(m,j) for j in range(wins,m+1)) <= 2**m
    ok = total>=20 and gain>0 and wins>losses and direction
    return bool(ok),int(gain*10**6) if ok else 0


def audit(rows,pred,experts,reference):
    """Every comparison uses the same rows. Unavoidable losses reduce the per-file upper bound."""
    files = {}
    for row,p,answers,ref in zip(rows,pred,zip(*experts,strict=True),reference,strict=True):
        check(p in answers,"realizable predictions")
        y = row["label"]
        q = files.setdefault(row["file"],[0]*7)
        for i,amount in enumerate((1,y==ref,y in answers,y==p,ref!=y and y in answers,
                                   ref!=y and p==y,ref==y and p!=y)):
            q[i] += int(amount)
    data = [files[k] for k in sorted(files)]
    out = {}
    for tag,k in (("actual",3),("ceiling",2)):
        wins = sum(t[k]>t[1] for t in data)
        losses = sum(t[k]<t[1] for t in data)
        gain = sum((Fraction(t[k]-t[1],t[0]) for t in data),Fraction())/len(data)
        passes,score = gate(wins,losses,len(data),gain)
        out[tag] = [wins,losses,ratio(gain),passes,score]
    check(out["actual"][0]<=out["ceiling"][0] and out["actual"][1]>=out["ceiling"][1]
          and Fraction(*out["actual"][2])<=Fraction(*out["ceiling"][2]),"coordinate upper bound")
    return dict(**out,files=data,correctable_rows=sum(t[4] for t in data),
                corrections=sum(t[5] for t in data),regressions=sum(t[6] for t in data),
                missed_choices=sum(t[2]-t[3] for t in data),
                possible_files=sum(t[4]>0 for t in data))


def direct_score(item):
    return [item["wins"],item["losses"],[item["mean_gain_numerator"],item["mean_gain_denominator"]],
            item["cluster_gate"],item["exploratory_score"]]


def read_old():
    name = PREVIOUS/"panels.json"
    raw = (PREVIOUS/"research-model.json").read_bytes()
    check(digest(name.read_bytes())=="ecbe592abf3f30b0382be24dd3d93db4b89df99c5897051daae2ead0f88be3b1"
          and digest(raw)=="a6ef000b413f3a62dbe0a3783960ee25192d0a8e1df1b50024fbfd64f1ed6c52",
          "prior comparator")
    return json.loads(name.read_bytes())["trials"],json.loads(raw)


def run_trial(info,parts,public,prior,old_model):
    import evaluation_bundle as e
    from experiments.model_loop import predict
    name = info["name"]
    main = name=="model"
    tags = ("evaluation_a","evaluation_b","consumer") if main else ("evaluation",)
    parent,model,refs,long_model,bank,train,calib = parts

    def read(key):
        return public._read("model",key) if main else public._read("cycles",name+"/"+key)

    previous = prior["arms"][6]
    data = dict(train=train,calibration=calib)
    data.update({key:json.loads(read(key)) for key in tags})
    original_key = json.loads(read("report" if main else "result"))["evaluation_bundle"]
    historical = e.verify_bundle(read("evaluation-bundle"),original_key,expected_parent=info["parent"])
    check(historical["controls"]["current"]==parent and historical["controls"]["pooled"]==refs["pooled"],
          "same standard controls")
    frozen,key = e.freeze_bundle(source_commit=historical["source_commit"],round_number=historical["round"],
                        parent_release=historical["parent_release"],current=parent,candidate=model,
                        controls=refs,partitions=data)
    b = e.verify_bundle(frozen,key,expected_parent=info["parent"])
    check(historical["partitions"]==b["partitions"] and b["selected"]==info["selected_control"] and
          b["candidate_artifact"]==info["selected_artifact"] and
          b["control_artifacts"]==info["control_artifacts"],"frozen partitions and control identity")
    anchor = dict(parent,deltas=[model["deltas"][0]]*3)
    if main:
        check(old_model["base"]==model["base"] and old_model["deltas"][0]==model["deltas"][0] and
              b["selected"]==previous["selected"]=="best_single" and
              anchor==refs[b["selected"]] and previous["best_single"]==0,"same selected control")
    panels = {}
    for kind in tags:
        rows = data[kind]
        sample = e.evaluate_bundle(frozen,key,rows,kind,calibration_rows=calib,expected_parent=info["parent"])
        check(not any(sample[k] for k in ("public_reward_eligible","independent_accepted","ordinary_hepta_entry")),
              "research only")
        y = sample["predictions"]
        x = np.array([row["x"] for row in rows],dtype=np.int64)
        uniform = [(x@m.T).argmax(1).tolist() for m in bank]
        choices = [uniform[j] for j in info["group"]]
        decisions = (x@np.array(model["router"],dtype=np.int64).T).argmax(1).tolist()
        check(y==predict(model,x).tolist()==[choices[k][i] for i,k in enumerate(decisions)],
              "exact routed predictions")
        check(uniform[0]==e.predict_rows(anchor,rows),"anchor transfer")
        reference = e.predict_rows(refs[b["selected"]],rows)
        actual = audit(rows,y,choices,reference)
        constant = audit(rows,y,choices,uniform[0])
        check(actual["actual"]==direct_score(sample["primary"]),"exact E3 gate")
        check(constant["ceiling"][1]==0 and constant["ceiling"][0]==constant["possible_files"],
              "anchored opportunities")
        for i,item in enumerate(sample["marginal"]):
            reduced = predict(model,x,removed=i).tolist()
            check(audit(rows,y,choices,reduced)["actual"]==direct_score(item),"expert removal")
        pool_scores = [accuracy(rows,v) for v in uniform]
        long = accuracy(rows,e.predict_rows(long_model,rows))
        last = prior["control"][kind]
        check(last["long"]==ratio(long) and last["rows"]==len(rows),"same training-step comparator")
        value = accuracy(rows,y)
        options = coverage(rows,uniform)
        option = options["pairs"][info["pair_index"]]
        check(option[0]==constant["ceiling"][0] and option[2]==constant["ceiling"][2],
              "independent union calculation")
        before = previous["panels"][kind]
        old = None
        if main:
            vectors = [e.predict_rows(dict(old_model,deltas=[d]*3),rows) for d in old_model["deltas"]]
            old_prediction = e.predict_rows(old_model,rows)
            earlier = audit(rows,old_prediction,vectors,uniform[0])
            check(earlier["actual"][:3]==before["primary"][:3] and
                  before["accuracy"]==ratio(accuracy(rows,old_prediction)),"prior outcomes")
            old = dict(ceiling=earlier["ceiling"],actual=earlier["actual"],
                       correctable_rows=earlier["correctable_rows"])
        panels[kind] = dict(rows=len(rows),files=len(actual["files"]),accuracy=ratio(value),
                      controls=actual if reference!=uniform[0] else "anchor",anchor=constant,
                      active=[decisions.count(i) for i in range(3)],prior=old,
                      prior_accuracy=before["accuracy"],long_accuracy=ratio(long),
                      versus_long=ratio(value-long),uniform=list(map(ratio,pool_scores)),
                      versus_best=ratio(value-max(pool_scores[i] for i in info["group"])),
                      versus_eight=ratio(value-max(pool_scores)),all_support=options["all_recoverable_files"],
                      max_pair_support=max(v[0] for v in options["pairs"]),
                      primary=direct_score(sample["primary"]),marginal=list(map(direct_score,sample["marginal"])),
                      predictions=digest(compact(y)))
    eligible = None
    if main:
        a,c = panels["evaluation_a"],panels["evaluation_b"]
        eligible = bool(min(a["primary"][-1],c["primary"][-1])>0 and
                    any(min(w[-1],v[-1])>0 for w,v in zip(a["marginal"],c["marginal"],strict=True)))
    return dict(name=name,artifact=b["candidate_artifact"],bundle=key,control=b["selected"],
                control_artifact=b["control_artifacts"][b["selected"]],panels=panels,
                preliminary_ab=eligible)


def restore(repo):
    check(digest((HERE/"coverage_fit.py").read_bytes())==
          "fc76c30e2bc3d7c0a31dc178b9ccb4c357c2cd0adad28769720a4fa9ff36a3ab" and
          digest((HERE/"LOCK.md").read_bytes())==
          "54403778f1778ce2d00221ddac9745a25e76edb005699e25332e16fb519e5a92","fitting source and lock")
    meta,candidates = generate(repo)
    check(compact(meta)==(HERE/"fit.json").read_bytes() and digest(compact(meta))==
          "51c44b07d6abe77430ca52b0aa0f5e671e59aada47ed0c69061a7b7ea0fa51b6","frozen replay")
    return meta,candidates


def run(repo):
    meta,candidates = restore(repo)
    public = Corpus(repo)
    previous,model = read_old()
    results = []
    for row,prior in zip(meta["trials"],previous,strict=True):
        check(row["name"]==prior["name"],"alignment")
        results.append(run_trial(row,candidates[row["name"]],public,prior,model))
    return dict(trials=results,files=public.inventory(),production=False,ordinary_hepta=False,
                independent=False,public_reward=False)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,default=default_repo())
    args=p.parse_args()
    sys.stdout.buffer.write(compact(run(args.repo.resolve())))
