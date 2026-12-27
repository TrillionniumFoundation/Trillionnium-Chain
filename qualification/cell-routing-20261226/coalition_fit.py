"""Prove the decisions of the rational 64-column ridge fit, not just a floating replay."""
from hashlib import sha256
from math import isqrt
from pathlib import Path
import sys
import numpy as np

from coalition_data import N,TEST,body,guard,source,stream

K = 1<<47
LAMBDA = 4*31*31
PENALTY = 10**10


def ceilroot(n):
    s = isqrt(n)
    return s+int(s*s<n)


def certificate(a,b,x,u,best):
    # A is an integer Gram matrix plus LAMBDA I. Exact residuals use Python integers.
    guard(u.dtype==np.int64 and u.shape==(64,60) and x.dtype==np.int64 and
          x.shape[1]==64 and best.shape==(len(x),),"shape")
    guard(np.max(abs(x))<=124 and np.all(x[:,-1]==31) and np.min(u)>=-K and np.max(u)<=K,
          "coordinate or scale")
    guard(124*64*K*2<2**63,"dot overflow")
    residual = a.astype(object)@u.astype(object)-K*b.astype(object)
    radius = ceilroot(int(np.max((x*x).sum(axis=1))))
    eps = [(radius*ceilroot(int(s))+LAMBDA-1)//LAMBDA for s in (residual*residual).sum(axis=0)]
    guard(max(eps)<K,"large error")
    guard(len(best)>0 and np.min(best)>=0 and np.max(best)<60,"winner")
    margin = np.asarray(eps,dtype=np.int64)
    lower = x@u
    diff = lower[np.arange(len(best)),best,None]-lower
    diff -= margin[None,:]+margin[best,None]
    # Need diff > (winner-alternative)*K/PENALTY. Flooring is exact for integer diff.
    bound = (best[:,None]-np.arange(60)[None,:])*K//PENALTY
    slack = diff-bound
    slack[np.arange(len(best)),best] = 2**62
    bad = np.flatnonzero(slack.min(axis=1)<=0)
    return bad,dict(radius=radius,max_error=max(eps),min_slack=int(slack.min()),
                    active=int((b[-1]>0).sum()),observations=len(x))


def fraction_free(a,b):
    # Solve all right hand sides with one exact common denominator.
    n = len(a)
    m = np.column_stack([a,b]).astype(object)
    previous = 1
    for j in range(n):
        pivot = m[j,j]
        guard(pivot>0,"not positive definite")
        for i in range(n):
            if i==j:
                continue
            v = m[i,j]
            numerator = pivot*m[i]-v*m[j]
            quotient = numerator//previous
            guard((quotient*previous==numerator).all(),"nonintegral division")
            m[i] = quotient
        previous = pivot
    u = m[:,n:]
    guard(np.array_equal(a.astype(object)@u,b.astype(object)*previous),"exact solve")
    return u,previous


def solution(z,y,x):
    guard(z.shape==(len(y),64) and len(y)<=N and z.dtype==np.int64 and
          ((z>=-124)&(z<=124)).all() and np.all(z[:,-1]==31) and
          ((y>=0)&(y<60)).all(),"input")
    a = z.T@z+LAMBDA*np.eye(64,dtype=np.int64)
    b = z.T@np.eye(60,dtype=np.int64)[y]
    w = np.linalg.solve(a,b)
    guard(np.isfinite(w).all() and np.max(np.abs(w))<1,"solve")
    best = np.argmax(x@w-np.arange(60)/PENALTY,axis=1)
    u = np.rint(w*K).astype(np.int64)
    bad,stat = certificate(a,b,x,u,best)
    stat["refined"] = bad.tolist()
    stat["corrected"] = []
    if len(bad):
        exact,d = fraction_free(a,b)
        scores = x[bad].astype(object)@exact*PENALTY-np.arange(60,dtype=object)*d
        for j,t in zip(bad,np.argmax(scores,axis=1),strict=True):
            if t!=best[j]:
                stat["corrected"].append([int(j),int(best[j]),int(t)])
                best[j] = t
    return best,stat


def table(folder,key):
    root = Path(folder)
    accepted,test,support = source(root)
    base = np.asarray(stream(root,key,"features"),dtype=np.int64)
    x = np.column_stack([base,np.full(len(base),31,dtype=np.int64)])
    out = {}
    for mask in range(1,16):
        f = [(i,a) for i,p,a in accepted if p&mask]
        z = x[[i for i,_ in f]]
        y = np.array([a for _,a in f],dtype=int)
        pred,cert = solution(z,y,x[TEST:])
        counts = [[0]*4,[0]*4]
        for a,(peer,g,label) in zip(pred,test,strict=True):
            counts[g][peer]+=int(a==label)
        out[mask] = dict(n=len(f),cert=cert,choices=sha256(bytes(pred.tolist())).hexdigest(),
                         hits=counts)
    return dict(base=key,scale=K,regularizer=LAMBDA,profiles=out,
                approvals=np.bincount(support,minlength=8).tolist(),accepted=sha256(body(accepted)).hexdigest())


if __name__=="__main__":
    for key in sys.argv[3:]:
        result = table(sys.argv[1],key)
        b = body(result)+b"\n"
        with (Path(sys.argv[2])/("coalition_"+key+".json")).open("xb") as f:
            f.write(b)
        print(key,len(b),sha256(b).hexdigest())
