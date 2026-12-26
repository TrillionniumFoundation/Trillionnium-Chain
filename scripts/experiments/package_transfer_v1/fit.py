"""Class-balanced full batches. Consensus sees integer candidates, never floats."""
from fractions import Fraction
import struct
import sys

from corpus import HERE, canonical, digest, reference, require
import numpy as np

sys.path.insert(0,str(HERE.parent/"native_fork_cell_v1"))
import reference as wire

STEPS = 120
SELECT = np.array([[0,0],[1,0],[0,1]],dtype=np.int64)


def arrays(rows):
    x = np.asarray([r["x"] for r in rows],dtype=np.int64)
    y = np.asarray([r["label"] for r in rows],dtype=np.int64)
    require(x.shape==(len(rows),257) and np.all(np.abs(x)<=8),"feature range")
    require(set(y)=={0,1,2},"empty class")
    return x,y


def distributed(rows):
    """Simulate one shard per package, with globally balanced class weights."""
    names = sorted({r["package"] for r in rows})
    shards, counts = [], np.zeros(3,dtype=np.int64)
    for name in names:
        local = [r for r in rows if r["package"]==name]
        features = np.asarray([r["x"] for r in local],dtype=np.float64)/8
        labels = np.asarray([r["label"] for r in local],dtype=np.int64)
        counts += np.bincount(labels,minlength=3)
        shards.append((features,labels))
    require(np.min(counts)>0,"missing global class")
    w = np.zeros((3,257),dtype=np.float64)
    for _ in range(STEPS):
        total = np.zeros_like(w)
        for x,y in shards:
            z = x@w.T
            exp = np.exp(z-np.max(z,axis=1,keepdims=True))
            err = exp/np.sum(exp,axis=1,keepdims=True) - np.eye(3)[y]
            total += (err/(3*counts[y,None])).T@x
        w = (1-0.3*0.0005)*w - 0.3*total
    return w, len(names)


def integer(w):
    require(w.shape==(3,257) and np.isfinite(w).all(),"shape or finiteness")
    require(np.max(np.abs(np.rint(w*1024)))<=32767,"rint overflow")
    q = reference.quantize(w)
    normal = q-q[0]
    require(np.max(np.abs(normal))<=32767,"normalization overflow")
    return q,normal


def factors(source, target):
    change = target-source
    require(np.max(np.abs(change))<=32767 and np.any(change),"delta range or no change")
    a = change[1:]
    require(np.array_equal(SELECT@a,change),"selector")
    return np.concatenate((SELECT.ravel(),a.ravel())).tolist()


def family():
    cfg = wire.load("model-family-integer-factor-v2")
    cfg["native_admission_profile"] = wire.load("model-composition-v6")["profile"]
    return wire.wire(b"family",canonical(cfg))


def encode(normal):
    require(normal.shape==(3,257) and not np.any(normal[0]),"noncanonical slot")
    require(np.max(np.abs(normal))<=32767,"coefficient range")
    header = struct.pack("<4sH32s4H",b"ILM2",2,family(),1024,3,257,3)
    raw = header + bytes(3084) + struct.pack("<771h",*normal.ravel()) + bytes(3084)
    require(len(raw)==7756 and raw[46:3644]==bytes(3598),"ILM2")
    return raw


def fit(rows):
    x,y = arrays(rows)
    w = reference.train(x,y,STEPS)
    peer,k = distributed(rows)
    q,normal = integer(w)
    other,reordered = integer(peer)
    require(np.array_equal(q,other) and np.array_equal(normal,reordered),"export disagreement")
    require(encode(normal)==encode(reordered),"artifact disagreement")
    raw = encode(normal)
    return q, normal, dict(artifact=wire.wire(b"integer-linear-model-artifact-v2",raw).hex(),
        content_sha256=digest(raw),rows=len(rows),shards=k,
        dense_bytes=k*STEPS*2*3*257*8, exported_equal=True)


def controls(train, test):
    x,y = arrays(train)
    a = x/8
    b = test/8
    counts = np.bincount(y,minlength=3)
    majority = np.full(len(test),int(np.argmax(counts)))
    means = np.stack([a[y==k].mean(axis=0) for k in range(3)])
    means /= np.linalg.norm(means,axis=1,keepdims=True)
    cosine = (b/np.linalg.norm(b,axis=1,keepdims=True))@means.T
    # min sum_i ||X_i W - e_{y_i}||^2 / (3 n_{y_i}) + 0.01 ||W||_F^2
    scale = 1/np.sqrt(3*counts[y,None])
    u, t = scale*a, scale*np.eye(3)[y]
    w = u.T@np.linalg.solve(u@u.T + 0.01*np.eye(len(u)),t)
    ridge = b@w
    require(np.isfinite(ridge).all() and np.isfinite(cosine).all(),"controls")
    return dict(majority=majority, centroid=np.argmax(cosine,axis=1),ridge=np.argmax(ridge,axis=1))


def predict(x, model):
    q,n = model[:2]
    raw = x@q.T
    logits = x@n.T
    require(np.array_equal(logits,raw-raw[:,[0]]),"logit margins")
    p = logits.argmax(axis=1)
    require(np.array_equal(p,raw.argmax(axis=1)),"argmax")
    return p


def matrix(y,p):
    require(len(y)==len(p) and set(y)=={0,1,2} and set(p)<={0,1,2},"labels")
    return np.bincount(3*y+p,minlength=9).reshape(3,3).tolist()


def recall(cm):
    return [Fraction(row[i],sum(row)) for i,row in enumerate(cm)]


def macro(cm):
    return sum(recall(cm))/3


def choose(before,after):
    return (macro(after)-macro(before)>=Fraction(1,50) and
            all(v>=u for u,v in zip(recall(before),recall(after),strict=True)))
