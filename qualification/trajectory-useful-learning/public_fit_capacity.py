"""Fixed-reference ceilings and nested public training folds. No authority."""
from fractions import Fraction as F
from hashlib import sha256
from time import monotonic_ns,process_time_ns

import numpy as np

import public_fit_quality as q
import public_fit_quality_run as quality_run
from public_native_fit import require,canonical
from evaluation import macro_accuracy
from evaluation_bundle import predict_rows,partition_manifest
from model_contract import load_model_bytes


def append_wins(gate):
    """Arithmetic sensitivity only. Each extra file would be a full-unit win."""
    w,l = gate["wins"],gate["losses"]
    n = w+l+gate["draws"]
    net = n*F(gate["macro_delta"])
    for k in range(513):
        if n+k>=20 and net+k>0 and w+k>l and 80*q.tail(w+l+k,w+k)<=1:
            require((k==0)==gate["cluster_gate"],"inconsistent gate")
            return k
    raise ValueError("outside sensitivity window")


def bound(rows,decisions,reference):
    gate = q.comparison(rows,decisions,reference)
    return dict(correct=sum(r["label"]==d for r,d in zip(rows,decisions,strict=True)),
                gate=gate,minimum_extra_perfect_wins=append_wins(gate))


def ceilings(rows,traces,reference):
    """Any hard routing over a given set is dominated by a label-aware per-row choice."""
    truth = [r["label"] for r in rows]
    ceiling = bound(rows,truth,reference)
    result = dict(reference_correct=sum(a==b for a,b in zip(truth,reference,strict=True)),perfect=ceiling)
    union = [False]*len(rows)
    for name,trace in traces.items():
        decisions = [r["cold"] for r in trace]
        feasible = [label in item["experts"] for label,item in zip(truth,trace,strict=True)]
        best = [label if ok else d for label,ok,d in zip(truth,feasible,decisions,strict=True)]
        actual,oracle = bound(rows,decisions,reference),bound(rows,best,reference)
        require(oracle["correct"]>=actual["correct"] and
                F(oracle["gate"]["sign_tail"])<=F(actual["gate"]["sign_tail"]),"routing bound")
        result[name] = dict(actual=actual,oracle=oracle,
                            missed_correct_expert=oracle["correct"]-actual["correct"],
                            all_wrong=len(rows)-oracle["correct"])
        union = [found or ok for found,ok in zip(union,feasible,strict=True)]
    best = [y if ok else (y+1)%3 for ok,y in zip(union,truth,strict=True)]
    result["combined_oracle"] = bound(rows,best,reference)
    best_gate = result["combined_oracle"]["gate"]
    require(best_gate["losses"]==ceiling["gate"]["losses"]==0 and
            best_gate["wins"]<=ceiling["gate"]["wins"],"reference must be a bank member")
    return result


def outer(name):
    return int.from_bytes(sha256(b"public-outer-v1\0"+name.encode("utf8")).digest(),"big")%5


def heterogeneous_weights(files,labels):
    """These arguments contain the inner training subset only."""
    n = len(files)
    require(n==len(labels)>0 and set(labels)=={0,1,2},"all classes required")
    total = len(set(files))
    counts = np.bincount(labels)
    return (q.weights(files),np.full(n,total/n),total/(3*counts[labels]))


def alternate(train,template):
    partition_manifest(train)
    require(all(r["split"]=="train" for r in train),"unsupported split")
    files = np.asarray([r["file"] for r in train])
    labels = np.asarray([r["label"] for r in train])
    features = np.asarray([r["x"] for r in train],dtype=np.float64)/8
    targets = np.eye(3)[labels]-1/3
    folds = np.asarray([q.fold(name) for name in files])
    require(set(folds)==set(range(5)),"missing inner fold")

    def bank(subset):
        return np.stack([q.solve(features[subset],targets[subset],w,1)
                         for w in heterogeneous_weights(files[subset],labels[subset])])

    utilities = np.empty_like(targets)
    for k in range(5):
        held = folds==k
        for i,weights in enumerate(bank(~held)):
            residual = features[held]@weights.T/q.SCALE-targets[held]
            utilities[held,i] = -(residual**2).sum(axis=1)
    utilities -= utilities.mean(axis=1,keepdims=True)
    router = q.solve(features,utilities,q.weights(files),1)
    experts = bank(np.ones(len(train),dtype=bool))
    changes = experts-np.asarray(template["base"])
    require(np.abs(changes).max()<=32767,"out of range")
    candidate = dict(template,router=router.tolist(),deltas=changes.tolist())
    return load_model_bytes(canonical(candidate))


def choose(calibration,model):
    require(all(row["split"]=="calibration" for row in calibration),"calibration only")
    variants = [dict(model,router=[[0]*q.DIM for _ in range(3)],deltas=[delta]*3)
                for delta in model["deltas"]]
    scores = [macro_accuracy(calibration,predict_rows(v,calibration)) for v in variants]
    k = max(range(3),key=scores.__getitem__)
    return k,variants[k]


def held_result(rows,models,controls):
    traces = {k:quality_run.run_predictions(m,rows) for k,m in models.items()}
    for k,trace in traces.items():
        require([r["cold"] for r in trace]==predict_rows(models[k],rows),"integer discrepancy")
    results = {}
    for k,control in controls.items():
        reference = predict_rows(control,rows)
        require(all(label in record["experts"] for label,record in zip(reference,traces[k],strict=True)),
                "nonmember reference")
        results[k] = ceilings(rows,traces,reference)
    return results


def split(rows,k):
    require(type(k) is int and 0<=k<5,"invalid fold")
    learn,hold = [],[]
    for row in rows:
        require(row["split"]=="train","train split only")
        (hold if outer(row["file"])==k else learn).append(row)
    require(learn and hold and {r["file"] for r in learn}.isdisjoint(r["file"] for r in hold),"outer scope")
    return learn,hold


def train_fold(rows,calibration,base,k):
    learn,hold = split(rows,k)
    times = {}
    start,cpu = monotonic_ns(),process_time_ns()
    standard,_,status = q.fit(learn,base)
    times["ridge"] = dict(cpu_ns=process_time_ns()-cpu,wall_ns=monotonic_ns()-start)
    start,cpu = monotonic_ns(),process_time_ns()
    mixed = alternate(learn,standard)
    times["mixed"] = dict(cpu_ns=process_time_ns()-cpu,wall_ns=monotonic_ns()-start)
    require(standard["deltas"][1]==mixed["deltas"][0],"different shared expert")
    models = dict(ridge=standard,mixed=mixed)
    controls = {}
    selected = {}
    for name,model in models.items():
        selected[name],controls[name] = choose(calibration,model)
    measured = held_result(hold,models,controls)
    details = dict(fold=k,training_rows=len(learn),training_files=len({r["file"] for r in learn}),
                   holdout_rows=len(hold),holdout_files=len({r["file"] for r in hold}),
                   inner=status["folds"],solves_per_bank=status["solves"],selected=selected,
                   by_reference=measured)
    return details,times
