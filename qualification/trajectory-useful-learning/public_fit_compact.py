"""Two fixed public estimators from five distinct heads. No evaluation observations."""
import zlib

import numpy as np

import public_fit_quality as q
import public_fit_withdraw as w
from public_native_fit import canonical,require
from model_contract import load_model_bytes

ORDER = ((0,1,2),(3,1,4))
STATS = (w.F,w.WIDTH+w.TRI)
FIVE = (w.F,5,3,w.N)


def file_moments(files):
    out = np.zeros((w.F,w.TRI),dtype=object)
    for k,d,x,_ in files:
        total = x.sum(axis=0)
        out[k] += np.outer(total,total)[w.UP].astype(object)*(d*d)
    return out


def exact(files):
    return np.column_stack([w.first(files),file_moments(files)])


def unpack_gram(a):
    gram,h = w.equation(a[:w.WIDTH])
    m = np.zeros_like(gram)
    m[w.UP] = a[w.WIDTH:].astype(float)/float(64*w.L*w.L)
    m[(w.UP[1],w.UP[0])] = m[w.UP]
    return gram,h,m


def banks(g,h,m):
    heads = [w.solution(g,h,lam) for lam in q.LAMBDAS]
    heads.extend([w.solution(m,h,1),w.solution(4*g-3*m,h,1)])
    return np.asarray(heads)


def from_integer(a):
    require(a.shape==STATS,"joint integer shape")
    total = a.sum(axis=0)
    all_matrices = unpack_gram(total)
    folds = np.stack([banks(*unpack_gram(total-row)) for row in a])
    return folds,banks(*all_matrices),all_matrices[0]


def compact_heads(models):
    encoded = models.astype("<i2")
    require(models.shape==FIVE and np.array_equal(encoded,models),"quantized bank")
    return zlib.compress(encoded.tobytes(),level=3)


def expanded_heads(packet):
    return np.frombuffer(zlib.decompress(packet),dtype="<i2").reshape(FIVE).astype(np.int64)


def targets(files,models):
    require(models.shape==FIVE and np.abs(models).max()<=32767 and models.dtype==np.int64,"head input")
    # Compute the five squared errors once. Bounds are checked before every narrower product.
    side = 3*w.N*8*32767+2*w.S
    require(18*side**2 < 2**63,"integer residual range")
    out = np.zeros((2,w.N,2),dtype=object)
    for k,d,x,y in files:
        r = 3*(x@models[k].transpose(0,2,1))-w.S*y
        costs = (r*r).sum(axis=2)
        for i,ids in enumerate(ORDER):
            loss = costs[list(ids)]
            v = loss.sum(axis=0)-3*loss[:2]
            if int(np.max(np.abs(v)))*8*len(x)<2**63:
                product = (x.T@v.T).astype(object)
            else:
                product = x.T.astype(object)@v.T.astype(object)
            out[i] += product*d
    return out


def restore(two):
    require(two.shape==(2,w.N,2),"route columns")
    return np.concatenate([two,-two.sum(axis=2,keepdims=True)],axis=2)


def export(template,gram,heads,rhs):
    require(rhs.shape==(2,w.N,3),"both routes")
    routers = [w.solution(gram,route,1) for route in rhs]
    result = []
    for idx,ids in enumerate(ORDER):
        delta = heads[list(ids)]-np.asarray(template["base"])
        require(np.max(np.abs(delta))<=32767,"model range")
        data = canonical(dict(template,router=routers[idx].tolist(),deltas=delta.tolist()))
        load_model_bytes(data)
        result.append(data)
    return tuple(result)


def fold_dense(files):
    """Floating cache used only on the one-time row-upload variants, checked against the integer payload."""
    out = np.zeros((w.F,w.N,2*w.N+3))
    for k in range(w.F):
        subset = [(x,y) for f,_,x,y in files if f==k]
        if not subset:
            continue
        x = np.concatenate([x for x,_ in subset])/8
        weights = np.concatenate([np.full(len(t),1/len(t)) for t,_ in subset])
        labels = np.concatenate([np.tile(y,(len(t),1)) for t,y in subset])/3
        means = np.stack([t.mean(axis=0) for t,_ in subset])/8
        out[k,:,:w.N] = (x.T*weights)@x
        out[k,:,w.N:w.N+3] = (x.T*weights)@labels
        out[k,:,w.N+3:] = means.T@means
    return out


def local_fit(files,template,cache=None):
    """Recompute held-out labels at every membership change. Use vectorized double precision locally."""
    moments = fold_dense(files) if cache is None else cache
    total = moments.sum(axis=0)
    def solve(t):
        return banks(t[:,:w.N],t[:,w.N:w.N+3],t[:,w.N+3:])
    rhs = np.zeros((2,w.N,3))
    for k in range(w.F):
        experts = solve(total-moments[k])
        subset = [(x,y) for f,_,x,y in files if f==k]
        require(subset,"empty fold")
        z = np.concatenate([x for x,_ in subset])/8
        y = np.concatenate([np.tile(v,(len(x),1)) for x,v in subset])/3
        weight = np.concatenate([np.full(len(x),1/len(x)) for x,_ in subset])
        residual = (z@experts.transpose(0,2,1))/q.SCALE-y
        costs = (residual**2).sum(axis=2)
        for i,ids in enumerate(ORDER):
            loss = costs[list(ids)]
            rhs[i] += (z.T*weight)@(loss.mean(axis=0)-loss).T
    return export(template,total[:,:w.N],solve(total),rhs)
