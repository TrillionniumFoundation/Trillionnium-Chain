"""Independent replay of menu decisions, including the norm term in the regularizer."""
from base64 import b64decode
from hashlib import sha256
import json
from math import isqrt
from pathlib import Path
import sys
import zlib
import numpy as np

from coalition_data import N,PANEL,body,get,guard,source,stream

K = 1<<47
LAM = 64*31*31
PENALTY = 10**10
SECOND = "3acffd12676f8a90230e1f0f5fbc288903d57c47156819fe789133000f870265"
THIRD = "4435b35e877f056168c54bdcd41535dbacb23593ed129f1dc3d07e778e0d5f1a"
# The fourth block is an optional additional input with its own version record.
PANELS = dict(v=(SECOND,"second"),t=(THIRD,"third"))


def decode(folder,key,pin,part):
    name = "massive_"+key
    doc = get(folder/(name+".json"),pin)
    guard(doc["key"]==key and doc["panel"]==PANEL,"origin")
    if key!="v":
        guard(doc["prior"]==SECOND,"prior")
    desc = doc[part]
    spec = doc["streams"]["features"]
    values = bytearray()
    n = spec["stored_bytes"]
    for j,o in enumerate(range(0,n,33000)):
        offset,chunk,encoded = json.loads((folder/(name+"_features_%02d.json"%j)).read_bytes())
        data = b64decode(encoded,validate=True)
        guard(o==offset==len(values) and len(data)==min(33000,n-o)
              and sha256(data).hexdigest()==chunk,"chunk")
        values.extend(data)
    guard(len(values)==n and sha256(values).hexdigest()==spec["stored_sha256"],"package")
    raw = zlib.decompress(values)
    count = desc["count"]
    m = count+(60 if key=="v" else 0)
    guard(sha256(raw).hexdigest()==spec["unpacked_sha256"] and len(raw)==63*m and
          spec["shape"]==[m,63],"stream")
    ids = [i for i,j in desc["selection"]]
    labels = [j for i,j in desc["selection"]]
    guard(count==len(ids)*10 and len(set(ids))==len(ids) and min(labels)>=0 and max(labels)<60,"ids")
    codes = np.frombuffer(raw,dtype=np.int8).astype(np.int64).reshape(m,63)
    guard(np.max(abs(codes))<=124,"codes")
    return ids,labels,codes[:count],codes[count:]


def matrix(x):
    return np.column_stack((x,np.full(len(x),31,dtype=np.int64)))


def problem(folder,panels=PANELS):
    accepted,_,present = source(folder)
    labels = np.full(N,-1,dtype=np.int64)
    for i,_,a in accepted:
        labels[i] = a
    guard(len(accepted)==114 and np.array_equal(labels>=0,np.array(present)>0),"labels")
    x = matrix(np.array(stream(folder,"e","features")[:N],dtype=np.int64))
    base = get(folder/"massive_panel.json",PANEL)
    used = {i for records in base["ids"].values() for i,_ in records}
    tasks = {}
    terms = None
    for k,(pin,part) in panels.items():
        ids,y,u,h = decode(folder,k,pin,part)
        guard(not used.intersection(ids),"repeated source")
        used.update(ids)
        tasks[k] = matrix(u),np.repeat(y,10)
        if k=="v":
            terms = np.vstack((h.T,np.zeros(60,dtype=np.int64)))
    guard(terms is not None and terms.shape==(64,60),"terms")
    return x,labels,np.array(present),terms,tasks


def upsqrt(t):
    s = isqrt(t)
    return s+int(s*s<t)


def residual_bounds(a,b,terms,u):
    # A U - K B - K LAM h/(62 sqrt(h'h)) is bracketed using only integer arithmetic.
    guard(all(m.dtype==np.int64 for m in (a,b,terms,u)),"integer input")
    diff = a.astype(object)@u.astype(object)-K*b.astype(object)
    worst = []
    for j in range(60):
        col = terms[:,j].astype(object)
        n = col@col
        guard(n>0,"zero length")
        lo = isqrt((K*LAM)**2//(62**2*n))
        hi = lo+1
        guard(lo**2*62**2*n<=(K*LAM)**2<hi**2*62**2*n,"root")
        r = np.maximum(abs(diff[:,j]-lo*col),abs(diff[:,j]-hi*col))
        worst.append(upsqrt(r@r))
    return worst


def certify(a,b,terms,u,x):
    guard(u.shape==(64,60) and x.dtype==np.int64 and x.shape[1]==64
          and np.max(abs(x))<=124 and np.max(u)<=K and np.min(u)>=-K,"range")
    guard(124*64*K*2+4*K<2**63,"product width")
    res = residual_bounds(a,b,terms,u)
    radius = upsqrt(int(np.max((x*x).sum(axis=1))))
    err = [(e*radius+LAM-1)//LAM for e in res]
    guard(max(err)<K,"residual too large")
    margin = np.asarray(err,dtype=np.int64)
    q = x@u
    best = (q.astype(float)/K-np.arange(60)[None,:]/PENALTY).argmax(axis=1)
    delta = q[np.arange(len(best)),best,None]-q
    guard(np.max(abs(best))<60,"actions")
    floor = ((best[:,None]-np.arange(60)[None,:])*K)//PENALTY
    lower = delta-floor-margin[best,None]-margin[None,:]
    lower[np.arange(len(best)),best] = 2**62
    guard(lower.min()>0,"ambiguous winner")
    return best,dict(radius=radius,worst=max(err),slack=int(lower.min()),rows=len(best))


def solve(x,y,h,queries):
    guard(x.shape==(len(y),64) and len(y)<=N and x.dtype==np.int64 and
          (abs(x)<=124).all() and (x[:,-1]==31).all() and ((0<=y)&(y<60)).all(),"examples")
    a = x.T@x+LAM*np.eye(64,dtype=np.int64)
    b = x.T@np.eye(60,dtype=np.int64)[y]
    roots = np.linalg.norm(h.astype(float),axis=0)
    guard(np.min(roots)>0,"name")
    approximate = np.linalg.solve(a,b+(LAM/62)*h/roots[None,:])
    guard(np.max(abs(approximate))<1,"solution")
    u = np.rint(approximate*K).astype(np.int64)
    return certify(a,b,h,u,queries)


def grade(choices,truth):
    ok = (choices==truth).reshape(-1,10)
    return dict(digest=sha256(choices.astype(np.uint8).tobytes()).hexdigest(),
                language=ok.sum(axis=0).tolist())


def observe(folder,panels=PANELS):
    x,y,bits,h,tasks = problem(folder,panels)
    all_queries = np.vstack([q for q,t in tasks.values()])
    models = {}
    details = {key:{"direct":{},"guarded":{}} for key in panels}
    for mask in range(8):
        active = (bits&mask)!=0
        supported = np.unique(y[active])
        pred,receipt = solve(x[active],y[active],h,all_queries)
        if mask==0:
            prior = pred
        gated = np.where(np.isin(prior,supported)&np.isin(pred,supported),pred,prior)
        models[str(mask)] = dict(terms=len(supported),size=int(active.sum()),proof=receipt)
        pos = 0
        for k,(q,t) in tasks.items():
            rows = slice(pos,pos+len(t))
            outside = ~np.isin(t,supported)
            guard(np.array_equal((gated[rows]==t)[outside],(prior[rows]==t)[outside]),"retention")
            details[k]["direct"][str(mask)] = grade(pred[rows],t)
            details[k]["guarded"][str(mask)] = grade(gated[rows],t)
            pos+=len(t)
        guard(pos==len(all_queries),"extent")
    return dict(versions=panels,models=models,outcomes=details)


if __name__=="__main__":
    sys.stdout.buffer.write(body(observe(Path(sys.argv[1])))+b"\n")
