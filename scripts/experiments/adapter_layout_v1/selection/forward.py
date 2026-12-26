"""Frozen forward comparison. Run from an empty directory with the adapter package on PYTHONPATH."""
from base64 import b64decode
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

import numpy as np

from mean_guard import parameters, test_path
from utility_replay import HERE, D, R, BATCH, N, PRICE, SEED, evidence, inputs, load, require, signs

COUNT = 128
GRAIN = 8
ROOT_SEED = 27419031
PLAN = "558d78aad13441be24d7fd0b8dcf0bfe94a612003e8ec33c4a650b0c932b9833"
GUARD = "e3abaf2444643d14fbca1c7cb1f55b318d5d473fefcb2ec27010fc5c3af4b13f"
LAWS = ("ordinary","half","boundary","near","reverse")


def direction_rule(n, events, q0):
    log_ratio = events*math.log(0.5)+(n-events)*math.log1p(q0/(2*(1-q0)))
    if log_ratio >= math.log(PRICE):
        return "adopt"
    if log_ratio <= -math.log(20):
        return "retain"
    return "unresolved"


def label_path(labels, q0):
    count = 0
    for n in range(BATCH,N+1,BATCH):
        count += int(labels[n-BATCH:n].sum())
        action = direction_rule(n,count,q0)
        if action!="unresolved":
            return action,n
    return "unresolved",N


def reference(q,q0):
    """Propagate counts of ordered prefixes. Convert to probabilities only on absorption."""
    live = {0:1}
    totals = dict(adopt=0.0,retain=0.0,unresolved=0.0,rows=0.0)
    for n in range(BATCH,N+1,BATCH):
        possible = {}
        for k, count in live.items():
            for d in range(BATCH+1):
                possible[k+d] = possible.get(k+d,0)+count*math.comb(BATCH,d)
        live = {}
        for k,count in possible.items():
            how = direction_rule(n,k,q0)
            if how == "unresolved" and n<N:
                live[k] = count
            else:
                prob = count * (q**k) * ((1-q)**(n-k))
                totals[how] += prob
                totals["rows"] += n*prob
    require(abs(totals["adopt"]+totals["retain"]+totals["unresolved"]-1)<1.e-11, "mass")
    return totals


def material(index,record):
    seed = SEED+index//2
    label = ("shift","stationary")[index%2]
    require((record["seed"],record["condition"])==(seed,label), "roster")
    raw = b64decode(record["factors"],validate=True)
    require(len(raw)==16384, "adapter size")
    v = np.frombuffer(raw,dtype="<f4").astype(np.float64)
    a,b = v[:D*R].reshape(D,R),v[D*R:].reshape(R,D)
    _,u,w,_,_ = inputs(seed)
    u,w = u.astype(np.float64),w.astype(np.float64)
    if label=="stationary":
        u.fill(0)
    return u,w,a,b


def group(i,j,name,q,q0,conf,matrices):
    u,w,a,b = matrices
    g = np.random.Generator(np.random.PCG64(np.random.SeedSequence([ROOT_SEED,i,j])))
    switched = g.random((COUNT,N)) < q
    rows = []
    error = 0.
    for start in range(0,COUNT,GRAIN):
        x = signs(g,(GRAIN*N,D)).astype(np.float64)
        noise = signs(g,(GRAIN*N,D),16).astype(np.float64)
        c = np.where(switched[start:start+GRAIN].reshape(-1,1),-3.,1.)
        y = c*((x@u)@w)+noise
        z = (x@a)@b
        if start==0:
            expected = c[:N]*(x[:N]@(u@w))+noise[:N]
            error = max(float(np.max(np.abs(expected-y[:N]))),
                        float(np.max(np.abs(z[:N]-x[:N]@(a@b)))))
            require(error<=1.e-10,"dense output")
        p = np.square(y).mean(axis=1).reshape(GRAIN,N)
        t = np.square(y-z).mean(axis=1).reshape(GRAIN,N)
        for h,(parent,candidate) in enumerate(zip(p,t,strict=True)):
            gain = .95*parent-candidate
            take,cost,_ = test_path(gain,conf,BATCH,PRICE)
            clipped,charged = evidence(zip(parent,candidate,strict=True))
            item = [int(take),cost,int(clipped),charged,int(gain.mean()>0)]
            if q0 is not None:
                action,draws = label_path(switched[start+h],q0)
                item.extend([{"adopt":1,"retain":-1,"unresolved":0}[action],draws])
            rows.append(item)
    require(len(rows)==COUNT,"stream count")
    return dict(index=i,setting=j,name=name,q=q,q0=q0,dense_error=error,streams=rows,
                direction_reference=None if q0 is None else reference(q,q0))


def study():
    require(sha256((HERE/"FORWARD.md").read_bytes()).hexdigest()==PLAN,"plan drift")
    require(sha256((HERE/"mean_guard.py").read_bytes()).hexdigest()==GUARD,"rule drift")
    load("../factor_train.py")
    roster = json.loads(load("../projection.json"))["rows"]
    require(len(roster)==32 and (N,BATCH,PRICE)==(256,8,640),"grid")
    results = []
    for i,record in enumerate(roster):
        u,w,a,b = arrays = material(i,record)
        conf = parameters(u@w,a@b)
        hi,lo = conf["positive"][0],conf["negative"][0]
        if i%2==0:
            q0 = hi/(hi-lo)
            require(hi>0 and lo<0 and 0<q0<.19,"boundary")
            laws = list(zip(LAWS,(0.,q0/2,q0,q0+.01,.20),strict=True))
        else:
            require(hi==lo and hi<0,"stationary")
            q0,laws = None,[("stationary",0.)]
        for j,(label,q) in enumerate(laws):
            results.append(group(i,j,label,q,q0,conf,arrays))
        print(i,len(results),flush=True)
    return dict(schema="forward-comparison-v1", plan=PLAN, guard=GUARD, generator=ROOT_SEED,
                operator_evaluation=False, hepta_execution=False, production_activation=False,
                cases=results)


if __name__ == "__main__":
    with Path("forward.json").open("x") as out:
        json.dump(study(),out,allow_nan=False,separators=(",",":"))
        out.write("\n")
