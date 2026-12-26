"""Independent optimizer implementation. Only train and calibration JSON in, fitted models out."""
import sys,json,hashlib
from pathlib import Path
from collections import Counter
from fractions import Fraction
import numpy as np
def check(ok):
    if not ok: raise ValueError('independent fit')
def quant(x): return np.clip(np.rint(x*1024),-32767,32767).astype('int64')
def mat(x,a): return np.einsum('ij,kj->ik',x,a,optimize=False)
def probabilities(z):
    e=np.exp(z-z.max(axis=1,keepdims=True))
    return e/e.sum(axis=1,keepdims=True)
def encode(a):
    return hashlib.sha256(a.astype('<i8').tobytes(order='C')).hexdigest()
def macro(pred,rows):
    counts=Counter(r['file'] for r in rows)
    return sum((Fraction(int(y==r['label']),counts[r['file']]) for y,r in zip(pred,rows,strict=True)),Fraction(0))/len(counts)
def main():
    tr,cal=[json.loads(Path(name+'.json').read_bytes()) for name in ['train','calibration']]
    x,y=np.array([r['x'] for r in tr]),np.array([r['label'] for r in tr])
    xc,yc=np.array([r['x'] for r in cal]),np.array([r['label'] for r in cal])
    require=lambda rows,role:all(r['split']==role for r in rows)
    check(require(tr,'train') and require(cal,'calibration'))
    trace={}
    def fit(name,features,labels,base=None,goal=120):
        norm=features.astype('float64')/8
        frequencies=Counter(map(int,labels))
        mass=np.array([1/(len(frequencies)*frequencies[int(k)]) for k in labels])
        one_hot=np.eye(3)[labels]
        w=np.zeros((3,257)) if base is None else base.astype('float64')/1024
        variants={}
        for step in range(1,goal+2):
            errors=probabilities(mat(norm,w))-one_hot
            deriv=np.einsum('ij,ik->jk',errors*mass[:,None],norm,optimize=False)
            w=(1-0.3*0.0005)*w-0.3*deriv
            if step>=goal-1:
                u=quant(w)
                variants[step]=u if base is None or name=='pooled' else np.clip(u-base,-32767,32767)
                if step==goal:
                    half_gap=float(np.min(np.abs((w*1024-np.floor(w*1024))-0.5)))
        q=variants[goal]
        trace[name]=dict(n=len(labels),classes=np.bincount(labels,minlength=3).tolist(),step=goal,
            coefficients=q.size,at_limit=int(np.sum(np.abs(q)==32767)),abs_max=int(np.max(np.abs(q))),
            nonzero=int(np.count_nonzero(q)),min_distance_to_half=round(half_gap,10),
            sha256_le_i64=encode(q),before=int(np.sum(variants[goal-1]!=q)),
            after=int(np.sum(variants[goal+1]!=q)))
        return q
    prefix=np.concatenate([np.where(y==k)[0][:20] for k in range(3)])
    seed=fit('base',x[prefix],y[prefix],goal=8)
    shard=np.array([int(row['id'][:8],16)%3 for row in tr])
    memberships=np.vstack([(y==i)|(shard==i) for i in range(3)])
    parts=[fit('node_'+str(i),x[m],y[m],seed) for i,m in enumerate(memberships)]
    # For fixed true label, rank its log probability independently via logaddexp.
    logits=[mat(xc,seed+delta)/(8*1024) for delta in parts]
    posterior=np.stack([z[np.arange(len(yc)),yc]-np.logaddexp.reduce(z,axis=1) for z in logits],axis=1)
    targets=posterior.argmax(axis=1)
    sep=np.sort(posterior,axis=1)[:,-1]-np.sort(posterior,axis=1)[:,-2]
    router=fit('router',xc,targets)
    pooled=fit('pooled',x,y,seed)
    best=max(range(3),key=lambda i:macro(logits[i].argmax(axis=1),cal))
    flat=np.zeros((3,257),dtype=np.int64)
    deployed=dict(current=seed,best_single=seed+parts[best],
               mean_merge=seed+np.rint(np.sum(parts,axis=0)/3).astype('int64'),pooled=pooled)
    scores={k:macro(mat(xc,w).argmax(axis=1),cal) for k,w in deployed.items()}
    selected=max(scores,key=scores.get)
    weights={k:v.tolist() for k,v in {'base':seed,'router':router,'deltas':np.stack(parts),'pooled':pooled}.items()}
    controls={k:v.tolist() for k,v in deployed.items()}
    info=dict(trace=trace,calibration_best_single=best,selected=selected,
        equal_file_control_scores={k:str(v) for k,v in scores.items()},
        target_counts=np.bincount(targets,minlength=3).tolist(),target_ties=int(sum(sep==0)),
        smallest_positive_log_gap=round(float(min(sep[sep>0])),12),train_rows_used_once=int(sum(memberships.sum(axis=0)==1)),
        train_rows_used_twice=int(sum(memberships.sum(axis=0)==2)))
    print(json.dumps(dict(info=info,weights=weights,control_weights=controls),sort_keys=True))
if __name__=='__main__':main()
