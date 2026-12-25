"""Synthetic utility comparisons on previously fitted adapters. No model installation."""
from base64 import b64decode
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

import numpy as np

from dp_checker import verify, require
from factor_train import D, R, inputs, signs, SEED
from mean_guard import parameters, test_path

HERE = Path(__file__).resolve().parent
CAP, N, BATCH = 0.25, 256, 8
PRICE = 640
RATES = (0.25, 0.50, 0.75, 0.90, 0.99)
HOLDOUT_SEED = 8100391
PINS = {
    "../projection.json": "14afa8fe5318086af335140d536580ce49cb1dbb1afb3b613aba48711e006531",
    "../factor_train.py": "3314bd0b15f74a7ed5cdccba282a6b1d3454a629af1902e3c6966404ec796aa4",
    "result.json": "c7b8a678cb713a79766ca95998c5221a234fe9970b5b62c4d603d6de3fb84d81",
}


def load(relative):
    raw = (HERE / relative).read_bytes()
    require(sha256(raw).hexdigest() == PINS[relative], "input pin")
    return raw


def allocation(wins, cuts):
    count = 0
    for j in range(1, len(cuts)):
        count += sum(wins[BATCH*(j-1):BATCH*j])
        lo, hi = cuts[j]
        if count < lo or count >= hi:
            return int(count >= hi), j*BATCH
    raise ValueError("cap")


def evidence(pairs):
    levels = [1.0]*len(RATES)
    for i, (p,c) in enumerate(pairs, 1):
        bounded = (0.95*min(p,CAP)-min(c,CAP))/CAP
        require(-1 <= bounded <= 1, "range")
        for j, bet in enumerate(RATES):
            levels[j] *= 1+bet*bounded
        if i % BATCH == 0 and sum(levels) >= PRICE*len(levels):
            return True, i
    return False, N


def rows(g, teacher, estimate, condition):
    x = signs(g,(N,D)).astype(np.float64)
    noise = signs(g,(N,D),16).astype(np.float64)
    reverse = g.integers(0,5,N)==0 if condition=="mixture" else np.zeros(N,dtype=bool)
    scales = np.where(reverse,-3.0,1.0)
    y = scales[:,None]*(x@teacher)+noise
    prediction = x@estimate
    p = np.square(y).mean(axis=1)
    c = np.square(prediction-y).mean(axis=1)
    return p, c, int(reverse.sum())


def losses(teacher, estimate, probability):
    # E[x x^T] = I. The sampled teacher is multiplied by 1 or -3.
    energy = float(np.sum(teacher*teacher))/D
    inner = float(np.sum(teacher*estimate))/D
    size = float(np.sum(estimate*estimate))/D
    parent = (1+8*probability)*energy+1/256
    return parent, parent+size-2*(1-4*probability)*inner


def case(idx, row, condition, run):
    seed = SEED+idx//2
    label = ("shift","stationary")[idx%2]
    require((row["seed"],row["condition"])==(seed,label), "candidate roster")
    raw = b64decode(row["factors"],validate=True)
    require(len(raw)==16384, "layout")
    arr = np.frombuffer(raw,dtype="<f4").astype(np.float64)
    estimate = arr[:D*R].reshape(D,R) @ arr[D*R:].reshape(R,D)
    _, a, b, _, _ = inputs(seed)
    teacher = a.astype(np.float64)@b
    if label=="stationary":
        teacher.fill(0)
    g = np.random.Generator(np.random.PCG64(HOLDOUT_SEED+idx+1000*(condition=="mixture")))
    p,c,switched = rows(g,teacher,estimate,condition)
    wins = (c<0.95*p).tolist()
    branches = [allocation(wins,cuts) for cuts in run["policies"]]
    w = [Fraction(*pair) for pair in run["weights"]]
    adopt,draws = [sum(q*k for q,k in zip(w,column,strict=True)) for column in zip(*branches,strict=True)]
    ep,ec = losses(teacher,estimate,0.2 if condition=="mixture" else 0.0)
    adopt_bounded, used = evidence(zip(p,c,strict=True))
    params = parameters(teacher,estimate)
    guard, length, peak = test_path(0.95*p-c,params,BATCH,PRICE)
    return dict(guard=guard,guard_rows=length,guard_peak=peak,moments=params,index=idx, seed=seed, condition=condition, alternate_rows=switched,
                factor_sha256=sha256(raw).hexdigest(), wins=sum(wins),
                win_mixture_adopt=float(adopt), win_mixture_rows=float(draws),
                branches=branches, parent_expected=ep, candidate_expected=ec,
                expected_mse_decision=bool(ec<0.95*ep),
                sampled_mse_decision=bool(c.mean()<0.95*p.mean()),
                sample_mse=[float(p.mean()),float(c.mean())],
                bounded_adopt=adopt_bounded, bounded_rows=used,
                rows_over_cap=int(((p>CAP)|(c>CAP)).sum()))


def replay():
    load("../factor_train.py")
    roster = json.loads(load("../projection.json"))["rows"]
    require(len(roster)==32, "size")
    run = json.loads(load("result.json"))["runs"][3]
    verify(run)
    require(run["batch"]==BATCH, "batch")
    data = [case(i,r,r["condition"],run) for i,r in enumerate(roster)]
    data += [case(i,roster[i],"mixture",run) for i in range(0,len(roster),2)]
    return dict(schema="utility-replay-v1", distinct_candidates=32, live_operators=0,
                hepta_execution=False, production_activation=False, rows=data)


def summarize(data):
    result = []
    for label in ("shift","stationary","mixture"):
        group = [r for r in data["rows"] if r["condition"]==label]
        require(len(group)==16, "group count")
        result.append(dict(label=label, cases=len(group),
                           mean_adopts=sum(r["guard"] for r in group),
                           median_guard_rows=median(r["guard_rows"] for r in group),
                           win_adopts=sum(r["win_mixture_adopt"] for r in group),
                           median_wins=median(r["wins"] for r in group),
                           median_rows=median(r["win_mixture_rows"] for r in group),
                           observed=sum(r["sampled_mse_decision"] for r in group),
                           expected=sum(r["expected_mse_decision"] for r in group),
                           clipped_adopts=sum(r["bounded_adopt"] for r in group),
                           median_clipped_rows=median(r["bounded_rows"] for r in group),
                           clipped=sum(r["rows_over_cap"] for r in group),
                           median_ratio=median(r["candidate_expected"]/r["parent_expected"] for r in group)))
    return result


if __name__ == "__main__":
    data = replay()
    print(json.dumps(summarize(data), indent=2))
    with Path("replay.json").open("x") as out:
        json.dump(data, out, separators=(",",":"), allow_nan=False)
        out.write("\n")
