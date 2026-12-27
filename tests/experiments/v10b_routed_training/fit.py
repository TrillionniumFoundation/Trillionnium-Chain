"""Fit exactly six predeclared models per trial, before any evaluation file is read."""
import argparse
from collections import Counter
from fractions import Fraction
import os
from pathlib import Path
import sys

for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[key] = "1"
import numpy as np

from source_rows import Corpus, NAMES, DESIGN, check, compact, default_repo, digest

ARMS = tuple((rule,boost) for rule in ("pair","context","file_context") for boost in (2,8))


def ratio(v):
    return [v.numerator,v.denominator]


def fold_ids(rows):
    files = {row["file"]:row["label"] for row in rows}
    check(all(files[row["file"]]==row["label"] for row in rows),"consistent source labels")
    order = {f:i%5 for label in range(3)
             for i,f in enumerate(sorted(f for f,y in files.items() if y==label))}
    return np.array([order[r["file"]] for r in rows])


def factors(rows,labels,routes,rule,boost,index):
    if rule=="pair":
        return np.where(labels==index,1.,float(boost))
    check(rule in ("context","file_context"),"rules")
    weight = np.where(routes==index,float(boost),1.)
    if rule=="file_context":
        by_file = Counter(row["file"] for row in rows)
        by_label = Counter(row["label"] for row in rows)
        file_counts = Counter(dict((r["file"],r["label"]) for r in rows).values())
        weight *= np.array([by_label[r["label"]]/(file_counts[r["label"]]*by_file[r["file"]])
                            for r in rows])
    check(np.min(weight)>0,"all rows retained")
    return weight


def choose(arms,pooled):
    def objectives(arm):
        value = Fraction(*arm["accuracy"])
        reference = Fraction(*arm["control_scores"][arm["selected"]])
        return value,value-reference
    index = max(range(len(arms)),key=lambda k:objectives(arms[k]))
    winner = arms[index]
    value,gain = objectives(winner)
    recommend = (gain>0 and value>max(Fraction(*p["accuracy"]) for p in pooled)
                 and sum(n>0 for n in winner["routes"])>=2)
    return index,recommend


def fit_trial(src,name):
    import evaluation_bundle as e
    import evaluation as metric
    from experiments.model_loop import train,quantize
    parent = src.parent(name)
    rows = src.rows(name,"train")
    calib = src.rows(name,"calibration")
    e.partition_manifest(rows)
    e.partition_manifest(calib)
    check(all(not ({r[k] for r in rows}&{r[k] for r in calib})
              for k in ("id","file","source_content_sha256")),"fit separation")
    x = np.array([row["x"] for row in rows],dtype=np.int64)
    y = np.array([row["label"] for row in rows],dtype=np.int64)
    xc = np.array([row["x"] for row in calib],dtype=np.int64)
    base = np.array(parent["base"],dtype=np.int64)
    calls = []

    def step(family,xx,yy,steps=120,initial=None,weight=None):
        calls.append([family,len(yy),steps])
        return train(xx,yy,steps,initial,weight)

    def evaluate(model):
        return metric.macro_accuracy(calib,e.predict_rows(model,calib))

    # All three checkpoints come from a single continuous full-batch fit.
    pooled = []
    extra = {}
    w = base/1024
    total = 0
    for k in (1,8,23):
        w = step("pooled"+str(k),x,y,(k-total)*120,w)
        total = k
        matrix = quantize(w)
        if k==1:
            router = -matrix
        model = dict(parent,base=matrix.tolist())
        extra[k] = model
        pooled.append(dict(units=k,artifact=e.artifact_id(model),accuracy=ratio(evaluate(model))))
    folds = fold_ids(rows)
    weak = np.full(len(rows),-1,dtype=np.int64)
    for k in range(5):
        sub = folds!=k
        check(set(y[sub])=={0,1,2} and np.count_nonzero(~sub)>0,"all three training classes")
        teacher = quantize(step("fold"+str(k),x[sub],y[sub]))
        weak[~sub] = np.argmin(x[~sub]@teacher.T,axis=1)
    check(min(weak)>=0 and max(weak)<=2,"one held-file assignment per row")
    routes = np.argmax(xc@router.T,axis=1)
    records = []
    frozen = []
    for rule,boost in ARMS:
        deltas = []
        for index in range(3):
            weights = factors(rows,y,weak,rule,boost,index)
            expert = step(rule+str(boost)+"/"+str(index),x,y,120,base/1024,weights)
            deltas.append((quantize(expert)-base).clip(-32767,32767).tolist())
        candidate = dict(parent,router=router.tolist(),deltas=deltas)
        controls = e.control_models(parent,candidate,calib,extra[1]["base"])
        scores = {key:evaluate(controls[key]) for key in metric.CONTROL_ORDER}
        selected = max(metric.CONTROL_ORDER,key=scores.get)
        singles = [evaluate(dict(candidate,deltas=[d]*3)) for d in deltas]
        check(max(singles)==scores["best_single"],"best expert")
        correct = evaluate(candidate)
        records.append(dict(rule=rule,boost=boost,artifact=e.artifact_id(candidate),
            bytes=len(e.canonical(candidate)),accuracy=ratio(correct),
            control_scores={k:ratio(v) for k,v in scores.items()},
            control_artifacts={k:e.artifact_id(v) for k,v in controls.items()},
            selected=selected,expert_scores=list(map(ratio,singles)),
            routes=np.bincount(routes,minlength=3).tolist()))
        frozen.append((candidate,controls))
    winner,recommend = choose(records,pooled)
    n = len(y)
    steps = sum(nrows*loop for _,nrows,loop in calls)
    check(len(calls)==26 and steps==45*n*120,"23 search units and 22 longer single-model units")
    meta = dict(name=name,parent=e.artifact_id(parent),train=n,calibration=len(calib),
                folds=np.bincount(folds,minlength=5).tolist(),weak=np.bincount(weak,minlength=3).tolist(),
                fold_labels_sha256=digest(compact([folds.tolist(),weak.tolist()])),
                calls=calls,example_steps=steps,search_steps=23*n*120,pooled=pooled,
                arms=records,choice=winner,development_choice=recommend)
    return meta,(parent,rows,calib,extra,frozen)


def train_all(src):
    meta = []
    fitted = {}
    for name in NAMES:
        record,fitted[name] = fit_trial(src,name)
        meta.append(record)
    return dict(design=DESIGN,inputs=src.inventory(),trials=meta),fitted


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,default=default_repo())
    p.add_argument("--candidate",choices=NAMES)
    args = p.parse_args()
    src = Corpus(args.repo.resolve())
    if args.candidate:
        import evaluation_bundle as e
        decision,(_,_,_,_,arms) = fit_trial(src,args.candidate)
        sys.stdout.buffer.write(e.canonical(arms[decision["choice"]][0]))
    else:
        sys.stdout.buffer.write(compact(train_all(src)[0]))
