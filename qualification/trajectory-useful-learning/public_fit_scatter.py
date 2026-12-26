"""Fixed-size file scatter heads. Fitting accepts labeled training features only."""
from collections import defaultdict
from time import process_time_ns
import numpy as np

import public_fit_quality as q
from public_native_fit import canonical,require
from model_contract import load_model_bytes
from evaluation_bundle import partition_manifest

GAMMA = (0,1,4)


def summaries(x,y,files):
    require(len(x)==len(y)==len(files)>0,"group sizes")
    groups = defaultdict(list)
    for i,key in enumerate(files):
        groups[key].append(i)
    means,targets,indices = [],[],[]
    for ids in groups.values():
        require(np.all(y[ids]==y[ids[0]]),"file labels differ")
        means.append(x[ids].mean(axis=0))
        targets.append(y[ids[0]])
        indices.append(ids)
    m,t = np.stack(means),np.stack(targets)
    # File summaries suffice: E[zz'] - E[z]E[z]' within each file.
    gram = m.T@m
    within = (x.T*q.weights(files))@x-gram
    rhs = m.T@t
    return gram,within,rhs,m,t,indices


def bank(x,y,files):
    gram,within,rhs,m,t,ids = summaries(x,y,files)
    models = []
    for gamma in GAMMA:
        a = gram+gamma*within+np.eye(x.shape[1])
        solution = np.linalg.solve(a,rhs)
        require(np.allclose(a@solution,rhs,atol=1.e-10,rtol=1.e-10),"normal equation")
        models.append(q.quantize(solution.T))
    return np.stack(models),(m,t,ids)


def audit(x,y,files,models,meta):
    # Independent explicit design: one mean observation per file, plus centered rows.
    m,t,ids = meta
    offsets = np.empty_like(x)
    for center,group in zip(m,ids,strict=True):
        offsets[group] = (x[group]-center)/np.sqrt(len(group))
    worst = 0.
    for gamma,got in zip(GAMMA,models,strict=True):
        z = np.concatenate((m,np.sqrt(gamma)*offsets))
        b = np.concatenate((t,np.zeros_like(y)))
        lhs = z.T@z+np.eye(z.shape[1])
        rhs = z.T@b
        cols = np.linalg.solve(lhs,rhs)
        err = float(np.max(np.abs(lhs@cols-rhs)))
        require(err<1.e-9 and np.array_equal(got,q.quantize(cols.T)),"explicit row check")
        worst = max(worst,err)
    require(np.array_equal(models[1],q.solve(x,y,q.weights(files),1)),"previous gamma one")
    return worst


def fit(rows,template):
    require(all(r["split"]=="train" for r in rows),"training only")
    partition_manifest(rows)
    z = np.array([r["x"] for r in rows],dtype=np.float64)/8
    y = np.eye(3)[[r["label"] for r in rows]]-1/3
    files = np.array([r["file"] for r in rows])
    folds = np.array([q.fold(k) for k in files])
    require(set(folds)==set(range(5)),"inner coverage")
    targets = np.empty_like(y)
    errors,counts = [],[]
    verification = 0
    start = process_time_ns()
    for k in range(6):
        test = folds==k
        train = ~test
        x,v,f = z[train],y[train],files[train]
        experts,meta = bank(x,v,f)
        t = process_time_ns()
        errors.append(audit(x,v,f,experts,meta))
        verification += process_time_ns()-t
        if k<5:
            require(set(f).isdisjoint(files[test]),"file crossing")
            counts.append(dict(rows=int(test.sum()),files=len(set(files[test]))))
            for j,w in enumerate(experts):
                diff = z[test]@w.T/q.SCALE-y[test]
                targets[test,j] = -(diff**2).sum(1)
    targets -= targets.mean(axis=1,keepdims=True)
    router = q.solve(z,targets,q.weights(files),1)
    delta = experts-np.asarray(template["base"])
    require(np.max(np.abs(delta))<=32767,"delta range")
    candidate = load_model_bytes(canonical(dict(template,router=router.tolist(),deltas=delta.tolist())))
    require(candidate["deltas"][1]==template["deltas"][1],"same pooled control")
    clocks = dict(training_cpu_ns=process_time_ns()-start-verification,checks_cpu_ns=verification)
    detail = dict(gamma=list(GAMMA),folds=counts,fits=19,verification_fits=24,
                  parameters=5*3*q.DIM,artifact_bytes=len(canonical(candidate)),
                  max_explicit_residual=max(errors),quantization_checks=24)
    return candidate,experts[1].tolist(),detail,clocks
