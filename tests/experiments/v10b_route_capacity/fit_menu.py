"""Fix every model and selection using only fitting and calibration data."""
import argparse
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from itertools import permutations, product
import json
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
PREVIOUS=HERE.parent/"v10b_expert_coverage"
for path,stamp in {
    HERE/"DESIGN.md":"2b31be7c11ddd60e86a5467643919a849a8d1c5dfbb96b4e164377927e43ce74",
    PREVIOUS/"coverage_fit.py":"fc76c30e2bc3d7c0a31dc178b9ccb4c357c2cd0adad28769720a4fa9ff36a3ab",
    PREVIOUS/"fit.json":"51c44b07d6abe77430ca52b0aa0f5e671e59aada47ed0c69061a7b7ea0fa51b6",
    PREVIOUS/"replay_coverage.py":"bb952cd0d7733a13a0b4d23c886a8055cb26dd71dddcd04d55f8a54fdb9579a1"
}.items():
    if sha256(path.read_bytes()).hexdigest()!=stamp:
        raise ValueError(path.name)
sys.path.insert(0,str(PREVIOUS))
from coverage_fit import Corpus,check,compact,default_repo,digest,fit_trial,fold_ids,np,ratio
from source_rows import CANDIDATE,ORIGIN

OFFSETS=(0,-512,512,-1024,1024,-2048,2048,-4096,4096)
NARROW=len(OFFSETS)**2
WIDE=37*NARROW


def xy(rows):
    return (np.array([r["x"] for r in rows],dtype=np.int64),
            np.array([r["label"] for r in rows],dtype=np.int64))


def groups(rows):
    by_file={}
    for i,row in enumerate(rows):
        by_file.setdefault(row["file"],[]).append(i)
    return [by_file[k] for k in sorted(by_file)]


def exact_weights(rows):
    files=groups(rows)
    lcm=math.lcm(*map(len,files))
    den=lcm*len(files)
    weights=[0]*len(rows)
    for idx in files:
        for i in idx:
            weights[i]=lcm//len(idx)
    check(sum(weights)==den,"macro normalization")
    return np.array(weights,dtype=np.int64 if den<2**62 else object),den


def menu(model):
    expert=np.array(model["deltas"],dtype=np.int64)+np.array(model["base"],dtype=np.int64)
    roots=[np.array(model["router"],dtype=np.int64)]
    for matrix,sign,perm in product(expert,(1,-1),permutations(range(3))):
        roots.append(sign*matrix[list(perm)])
    bias=np.array([[0,a//8,b//8] for a,b in product(OFFSETS,repeat=2)],dtype=np.int64)
    out=np.repeat(roots,NARROW,axis=0)
    out[:,:,-1]+=np.tile(bias,(len(roots),1))
    check(out.shape==(WIDE,3,257) and np.max(np.abs(out))<=32767,"router limit")
    check(out[0].tolist()==model["router"] and all(k%8==0 for k in OFFSETS),"bias units")
    return out,expert


def predict_grid(model,rows):
    x,y=xy(rows)
    routers,experts=menu(model)
    check(np.all(x[:,-1]==8),"bias feature")
    votes=(experts@x.T).argmax(axis=1)
    # Reuse each full matrix product for all of its bias variants.
    routes=np.empty((WIDE,len(y)),dtype=np.int8)
    for start in range(0,WIDE,NARROW):
        scores=routers[start]@x.T
        shifts=routers[start:start+NARROW,:,-1]-routers[start,:,-1]
        routes[start:start+NARROW]=(scores[None,:,:]+8*shifts[:,:,None]).argmax(1)
    output=votes[routes,np.arange(len(y))]
    weights,den=exact_weights(rows)
    scores=(output==y)@weights
    return routers,votes,routes,output,scores,den


def isolated(parts):
    keys=(lambda r:r["id"],lambda r:r["file"],lambda r:r["source_content_sha256"],
          lambda r:tuple(r["x"]))
    for key in keys:
        seen=set()
        for rows in parts:
            new={key(r) for r in rows}
            check(new.isdisjoint(seen),"fold separation")
            seen.update(new)


class Fold:
    def __init__(self,all_rows,assign,k):
        from experiments.model_loop import train,quantize
        from ledger import FAMILY
        self.name="outer-"+str(k)
        self.fit=[r for r,i in zip(all_rows,assign,strict=True) if i not in (k,(k+1)%5)]
        self.calib=[r for r,i in zip(all_rows,assign,strict=True) if i==(k+1)%5]
        held=[r for r,i in zip(all_rows,assign,strict=True) if i==k]
        isolated([self.fit,self.calib,held])
        seed=[r for y in range(3) for r in [q for q in self.fit if q["label"]==y][:20]]
        self.seed_steps=8*len(seed)
        base=quantize(train(*xy(seed),8))
        zeros=[[0]*257 for _ in range(3)]
        self.initial=dict(schema="hepta-source-owner-linear-256-v1",family=FAMILY.hex(),
                          feature="signed-token-hash-256-clipped8-plus-bias-v1",classes=["M00","M04","M10"],
                          source=ORIGIN,scale=1024,base=base.tolist(),router=zeros,deltas=[zeros]*3)

    def parent(self,name):
        check(name==self.name,"parent binding")
        return self.initial

    def rows(self,name,tag):
        check(name==self.name and tag in ("train","calibration"),"fitting interface")
        return self.fit if tag=="train" else self.calib


def fit(corpus,name,seed_steps):
    import evaluation_bundle as e
    r,parts=fit_trial(corpus,name)
    parent,model,controls,long,bank,train,calib=parts
    if name=="model":
        old=json.loads((PREVIOUS/"fit.json").read_bytes())["trials"][0]
        check(r==old,"restore archived fit")
    routers,votes,routes,output,scores,den=predict_grid(model,calib)
    picks=[0,int(scores[:NARROW].argmax()),int(scores.argmax())]
    arms=[]
    for index in picks:
        m=dict(model,router=routers[index].tolist())
        check(e.control_models(parent,m,calib,bank[1].tolist())==controls,"common controls")
        preds=e.predict_rows(m,calib)
        check(preds==output[index].tolist(),"integer calibration")
        value=F(int(scores[index]),den)
        check(e.macro_accuracy(calib,preds)==value,"file weighting")
        arms.append(dict(index=index,calibration=ratio(value),artifact=e.artifact_id(m),
                         bytes=len(e.canonical(m)),occupancy=np.bincount(routes[index],minlength=3).tolist()))
    group=dict(name=name,train=len(train),calibration=len(calib),train_files=len(groups(train)),
               calibration_files=len(groups(calib)),parent=r["parent"],experts=r["group"],
               previous_fit=digest(compact(r)),reference=r["selected_control"],controls=r["control_artifacts"],
               train_manifest=e.partition_manifest(train)["tasks_digest"],
               calibration_manifest=e.partition_manifest(calib)["tasks_digest"],seed_steps=seed_steps,
               held_fit_steps=r["examples_each"],single_steps=r["examples_each"],
               menu_rows=WIDE*len(calib),tried=digest(compact(scores.tolist())),arms=arms)
    return group,(parent,model,controls,long,train,calib)


def generate(repo):
    src=Corpus(repo)
    rows=src.rows("model","train")
    check(len(rows)==1005 and len({tuple(r["x"]) for r in rows})==1005,"training sample")
    assign=fold_ids(rows).tolist()
    details=[]
    fitted={}
    for k in range(5):
        fold=Fold(rows,assign,k)
        report,parts=fit(fold,fold.name,fold.seed_steps)
        details.append(report)
        fitted[fold.name]=parts
    record,main=fit(src,"model",0)
    details.append(record)
    fitted["model"]=main
    check(len(src.inventory())==3,"fit input boundary")
    return dict(inputs=src.inventory(),fold_ids=digest(compact(assign)),trials=details),fitted


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,default=default_repo())
    args=p.parse_args()
    summary,_=generate(args.repo.resolve())
    sys.stdout.buffer.write(compact(summary))
