"""Two exact integer reductions for the fixed public file-balanced ridge problem."""
from collections import defaultdict
from hashlib import sha256
import zlib

import numpy as np

from public_native_fit import require,canonical
import public_fit_quality as q
from model_contract import load_model_bytes

N = q.DIM
F = 5
CELLS = 7
L = 2395400112705600
S = 8*q.SCALE
UP = np.triu_indices(N)
TRI = len(UP[0])
WIDTH = TRI+3*N


def owner(path):
    return int.from_bytes(sha256(("cell7/"+path).encode()).digest(),"big")%CELLS


def packet(a):
    raw = b"".join(int(v).to_bytes(16,"little",signed=True) for v in a.flat)
    return zlib.compress(raw,level=3)


def unpack(encoded,shape):
    raw = zlib.decompress(encoded)
    require(len(raw)==16*np.prod(shape),"dimension mismatch")
    v = [int.from_bytes(raw[j:j+16],"little",signed=True) for j in range(0,len(raw),16)]
    return np.array(v,dtype=object).reshape(shape)


def group(rows):
    files = defaultdict(list)
    for r in rows:
        require(r["split"]=="train","training only")
        files[r["file"]].append(r)
    result = []
    for name,items in sorted(files.items()):
        x = np.array([r["x"] for r in items])
        k = items[0]["label"]
        require(x.shape==(len(items),N) and x.dtype==np.int64 and x.min()>=-8 and x.max()<=8,"features")
        require(0<=k<=2 and all(r["label"]==k for r in items),"file label")
        require(0<len(items)<=156 and L%len(items)==0,"file length")
        y = 3*np.eye(3,dtype=np.int64)[k]-1
        result.append((q.fold(name),L//len(items),x,y))
    return result


def first(files):
    a = np.zeros((F,WIDTH),dtype=object)
    for k,w,x,y in files:
        a[k,:TRI] += (x.T@x)[UP].astype(object)*w
        a[k,TRI:] += np.outer(x.sum(0),y).ravel().astype(object)*w
    return a


def equation(a):
    gram = np.zeros((N,N))
    gram[UP] = a[:TRI].astype(float)/(64*L)
    gram[(UP[1],UP[0])] = gram[UP]
    h = a[TRI:].reshape(N,3).astype(float)/(24*L)
    return gram,h


def solution(g,h,lam):
    lhs = g+np.eye(N)*lam
    w = np.linalg.solve(lhs,h)
    require(np.allclose(lhs@w,h,rtol=1.e-10,atol=1.e-10),"residual")
    return q.quantize(w.T)


def heads(aggregate):
    whole = aggregate.sum(axis=0)
    def bank(a):
        g,h = equation(a)
        return np.stack([solution(g,h,l) for l in q.LAMBDAS])
    return np.stack([bank(whole-row) for row in aggregate]),bank(whole)


def targets(files,models):
    require(models.shape==(F,3,3,N) and models.dtype==np.int64 and np.max(np.abs(models))<=32767,
            "fold experts")
    out = np.zeros((N,3),dtype=object)
    for k,w,x,y in files:
        # S*(3 * error), then three times the centered negative squared norm.
        r = 3*(x@models[k].transpose(0,2,1))-S*y
        squared = (r*r).sum(2)
        target = squared.sum(0)[None,:]-3*squared
        require(not np.any(target.sum(0)),"centered objectives")
        out += (x.T.astype(object)@target.T.astype(object))*w
    return out


def combine(aggregate,rhs,experts,base):
    gram,_ = equation(aggregate.sum(0))
    h = rhs.astype(float)/float(8*27*S*S*L)
    router = solution(gram,h,1)
    offsets = experts-np.array(base["base"])
    require(np.max(np.abs(offsets))<=32767,"offsets")
    return load_model_bytes(canonical(dict(base,router=router.tolist(),deltas=offsets.tolist())))


def tree(items):
    work = list(items)
    require(len(work)>0,"empty tree")
    while len(work)>1:
        work = [work[j]+work[j+1] if j+1<len(work) else work[j] for j in range(0,len(work),2)]
    return work[0]


def checked_sum(parts):
    answer = sum(parts)
    require(np.array_equal(answer,sum(reversed(parts))) and np.array_equal(answer,tree(parts)),"merge order")
    return answer
