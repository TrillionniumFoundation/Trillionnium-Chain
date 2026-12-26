"""File-balanced spherical partition and three shrinkage specialists, one hard route at inference."""
from time import process_time_ns

import numpy as np

import public_fit_quality as q
from public_native_fit import canonical,require
from model_contract import load_model_bytes
from evaluation_bundle import partition_manifest

GLOBAL = 1/8
LOCAL = 1/2
ROUNDS = 24
TEMPERATURE_INVERSE = 8


def unit(x):
    norm = np.linalg.norm(x,axis=-1,keepdims=True)
    require(np.all(norm>0),"zero direction")
    return x/norm


def directions(x,weights):
    scale = np.sqrt(weights@(x*x)/weights.sum()+1/16)
    z = unit(x/scale)
    centers = [unit(weights@z)]
    for _ in range(2):
        centers.append(z[(z@np.asarray(centers).T).max(axis=1).argmin()])
    centers = np.stack(centers)
    for _ in range(ROUNDS):
        group = (z@centers.T).argmax(axis=1)
        for j in range(3):
            members = group==j
            if members.any():
                centers[j] = unit(weights[members]@z[members])
    route = q.quantize(centers/scale)
    # The pre-normalization score is proportional to the deployed integer inner product.
    affinity = z@(route*scale).T/q.SCALE
    raw = np.exp((affinity-affinity.max(axis=1,keepdims=True))*TEMPERATURE_INVERSE)
    return scale,z,route,raw/raw.sum(axis=1,keepdims=True)


def equations(z,y,d,r):
    n = z.shape[1]
    I = np.eye(n)
    lhs,rhs = [],[]
    for j in range(3):
        cross = z.T*(d*r[:,j])
        lhs.append(cross@z+LOCAL*I)
        rhs.append(cross@y)
    return np.asarray(lhs),np.asarray(rhs)


def specialists(z,y,d,r):
    """Eliminate local blocks and solve a single Schur complement for the global center."""
    lhs,rhs = equations(z,y,d,r)
    I = np.eye(z.shape[1])
    local_solutions = np.array([np.linalg.solve(g,np.column_stack([h,LOCAL*I]))
                                for g,h in zip(lhs,rhs,strict=True)])
    a,b = local_solutions[:,:,:3],local_solutions[:,:,3:]
    center = np.linalg.solve((GLOBAL+3*LOCAL)*I-LOCAL*b.sum(axis=0),LOCAL*a.sum(axis=0))
    experts = a+b@center
    err = max(float(np.max(np.abs(lhs@experts-rhs-LOCAL*center))),
              float(np.max(np.abs((GLOBAL+3*LOCAL)*center-LOCAL*experts.sum(axis=0)))))
    require(err<1.e-9,"coupled residual")
    pooled = np.linalg.solve((z.T*d)@z+GLOBAL*I,(z.T*d)@y)
    return experts,center,pooled,err


def fit(rows,template):
    require(rows and all(row["split"]=="train" for row in rows),"train split only")
    partition_manifest(rows)
    x = np.asarray([row["x"] for row in rows],dtype=np.float64)/8
    y = np.eye(3)[[row["label"] for row in rows]]-1/3
    files = [row["file"] for row in rows]
    d = q.weights(files)
    before = process_time_ns()
    scale,z,route,r = directions(x,d)
    experts,_,pooled,error = specialists(z,y,d,r)
    coeff = q.quantize(experts.transpose(0,2,1)/scale)
    single = q.quantize(pooled.T/scale)
    delta = coeff-np.asarray(template["base"])
    require(np.abs(delta).max()<=32767,"delta limit")
    result = load_model_bytes(canonical(dict(template,router=route.tolist(),deltas=delta.tolist())))
    cost = process_time_ns()-before
    require(np.array_equal((x@route.T).argmax(axis=1),r.argmax(axis=1)),"training route mismatch")
    usage = np.bincount((x@route.T).argmax(axis=1),minlength=3).tolist()
    info = dict(files=len(set(files)),rows=len(files),iterations=ROUNDS,penalties=[GLOBAL,LOCAL],
                inverse_temperature=TEMPERATURE_INVERSE,parameters=5*3*q.DIM,training_routes=usage,
                bytes=len(canonical(result)),equations_checked=4)
    timing = dict(training_cpu_ns=cost,max_residual=error)
    return result,single.tolist(),info,timing
