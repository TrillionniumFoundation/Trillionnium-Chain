"""Offline file-weighted integer experts and a causal score-only comparison."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from math import comb

import numpy as np

from public_native_fit import require,canonical,SOURCE,CLASSES,FEATURE
from model_contract import FAMILY,DIM,SCALE,load_model_bytes
from evaluation import assess
from evaluation_bundle import partition_manifest


LAMBDAS = (1/64,1,64)
STEPS = 12
MODES = ("cold","native","prefix")


def fold(path):
    return int.from_bytes(sha256(path.encode("utf-8")).digest(),"big")%5


def weights(files):
    counts = Counter(files)
    return np.asarray([1.0/counts[name] for name in files],dtype=np.float64)


def quantize(matrix):
    rounded = np.rint(matrix*SCALE)
    require(np.isfinite(rounded).all() and np.max(np.abs(rounded))<=32767,"out of range")
    return rounded.astype(np.int64)


def solve(z,target,weight,penalty):
    require(penalty>0 and np.all(weight>0) and z.shape[0]==len(weight)==len(target),"ridge inputs")
    cross = z.T*weight
    lhs = cross@z + penalty*np.eye(z.shape[1])
    rhs = cross@target
    coeff = np.linalg.solve(lhs,rhs)
    require(np.allclose(lhs@coeff,rhs,rtol=1e-10,atol=1e-10),"solve residual")
    return quantize(coeff.T)


def fit(train,seed):
    """Validation labels and calibration rows are not part of this interface."""
    partition_manifest(train)
    require(all(row["split"]=="train" for row in train),"non-training row")
    require(len(seed)==3 and all(len(row)==DIM and all(type(c) is int and abs(c)<=32767 for c in row)
                                 for row in seed),"bad shared base")
    base = np.asarray(seed,dtype=np.int64)
    files = [row["file"] for row in train]
    folds = np.asarray([fold(name) for name in files])
    require(set(folds)==set(range(5)),"empty fold")
    z = np.asarray([row["x"] for row in train],dtype=np.float64)/8
    y = np.eye(3)[[row["label"] for row in train]]-1/3
    w = weights(files)
    targets = np.empty_like(y)
    fold_sizes = []
    for k in range(5):
        held = folds==k
        fold_sizes.append(dict(files=len({name for name in files if fold(name)==k}),rows=int(held.sum())))
        for expert,penalty in enumerate(LAMBDAS):
            coefficients = solve(z[~held],y[~held],w[~held],penalty)
            residual = z[held]@coefficients.T/SCALE-y[held]
            targets[held,expert] = -np.sum(residual*residual,axis=1)
    targets -= targets.mean(axis=1,keepdims=True)
    router = solve(z,targets,w,1)
    experts = np.stack([solve(z,y,w,penalty) for penalty in LAMBDAS])
    offsets = experts-base
    require(np.max(np.abs(offsets))<=32767,"delta out of range")
    value = dict(schema="hepta-source-owner-linear-256-v1",family=FAMILY.hex(),source=SOURCE,
                 classes=CLASSES.copy(),scale=SCALE,feature=FEATURE,base=seed,
                 router=router.tolist(),deltas=offsets.tolist())
    model = load_model_bytes(canonical(value))
    summary = dict(solves=len(LAMBDAS)*(len(fold_sizes)+1)+1,folds=fold_sizes,
                   experts=3,integer_parameters=5*3*DIM,artifact_bytes=len(canonical(model)))
    return model,experts[1].tolist(),summary


def choice(scores):
    return max(range(3),key=scores.__getitem__)


class Stream:
    """One opaque file segment. No access to identities, source data, targets or lookahead."""
    def __init__(self,model):
        self.model = model
        self.count = 0
        self.memory = [0]*3
        self.total = [0]*3

    def observe(self,x):
        require(self.count<STEPS and len(x)==DIM and x[-1]==8 and
                all(type(v) is int and abs(v)<=8 for v in x),"invalid observation or expired segment")
        def dot(v):
            return sum(a*b for a,b in zip(x,v,strict=True))
        route = choice([dot(row) for row in self.model["router"]])
        base = [dot(row) for row in self.model["base"]]
        logits = [[base[c]+dot(expert[c]) for c in range(3)] for expert in self.model["deltas"]]
        cold = logits[route]
        current = [a+b for a,b in zip(self.memory,cold,strict=True)]
        self.memory = [(3*a+8192*((b>0)-(b<0)))//4 for a,b in zip(self.memory,current,strict=True)]
        self.total = [a+b for a,b in zip(self.total,cold,strict=True)]
        self.count += 1
        return dict(cold=choice(cold),native=choice(current),prefix=choice(self.total),
                    route=route,experts=list(map(choice,logits)))


def positions(files):
    slices = {}
    for i,k in enumerate(files):
        slices.setdefault(k,[]).append(i)
    return [ids[j:j+STEPS] for ids in slices.values() for j in range(0,len(ids),STEPS)]


def observe(model,vectors,parts):
    """A caller isolates segments. The per-step predictor receives just one feature vector."""
    require(len(vectors)>0 and sorted(i for part in parts for i in part)==list(range(len(vectors))),
            "missing or repeated input")
    results = [None]*len(vectors)
    for part in parts:
        require(0<len(part)<=STEPS and sorted(part)==part,"bad order or length")
        stream = Stream(model)
        for i in part:
            results[i] = stream.observe(vectors[i])
    return results


def tail(n,k):
    return Fraction(sum(comb(n,j) for j in range(k,n+1)),1<<n)


def comparison(rows,left,right,expected=None):
    outcome = assess(rows,left,right)
    require(expected is None or outcome==expected,"disagreement with original gate")
    wins,losses = outcome["wins"],outcome["losses"]
    n = wins+losses
    p = tail(n,wins)
    required = next((k for k in range(n//2+1,n+1) if 80*tail(n,k)<=1),None)
    macro = Fraction(outcome["mean_gain_numerator"],outcome["mean_gain_denominator"])
    passed = outcome["clusters"]>=20 and macro>0 and required is not None and wins>=required
    require(outcome["comparisons"]==4 and passed==outcome["cluster_gate"] and
            not outcome["public_reward_eligible"],"gate scope")
    return dict(wins=wins,losses=losses,draws=outcome["clusters"]-n,
                required_wins_at_fixed_decisive=required,sign_tail=str(p),macro_delta=str(macro),
                cluster_gate=passed)


def oracle(rows,trace,reference):
    """This diagnostic sees labels after evaluation. Its bound is unavailable in operation."""
    agree = missed = routed = impossible = 0
    ceiling = []
    for row,record in zip(rows,trace,strict=True):
        y = row["label"]
        choices = record["experts"]
        cold = record["cold"]
        require(choices[record["route"]]==cold,"route")
        agree += len(set(choices))==1
        routed += cold==y
        missed += y in choices and cold!=y
        impossible += y not in choices
        ceiling.append(y if y in choices else cold)
    require(missed+routed+impossible==len(rows),"incomplete labels")
    return dict(all_agree=agree,routed_correct=routed,avoidable_miss=missed,none_correct=impossible,
                ceiling_correct=routed+missed,ceiling_comparison=comparison(rows,ceiling,reference))
