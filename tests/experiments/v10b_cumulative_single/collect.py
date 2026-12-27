"""Collect original, unchanged static artifacts and an unlabeled service fixture."""
import argparse
from collections import Counter
from fractions import Fraction as F
import json
from hashlib import sha256
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
EARLY=HERE.parent/"v10b_causal_file_routing"
for item,h in {
    HERE/"DESIGN.md":"9cec8e4a59421560a94d88a9f1eed5a7b8000dfc376b71b660fdb8d33262a5f0",
    EARLY/"fit_stream.py":"a10200a5ff453147bc4883f2898f71147abad8e2597a9cc7f2b5d50aa2e33aec",
    EARLY/"stream.py":"eb4786594b87b4f7c084bd7901a239adccef619140a2ae2698780d536d2e745b",
    EARLY/"readback.json":"06e8f8ee0fa082585c0823042b1c130a41bfb9d472a16220321e92ae789470e8"
}.items():
    if sha256(item.read_bytes()).hexdigest()!=h:
        raise ValueError(item.name)
sys.path.insert(0,str(EARLY))
from fit_stream import check,compact,default_repo,digest,generate,np,ratio,xy
from fit_menu import Corpus,fold_ids,groups
from stream import static
import transfer

WINDOWS=[0,1,2,4,8,16,32,64,128,None]
ARMS=["raw","run","carry","alternate","reset","scan","sum"]


def collect(repo):
    locked,_,details,parts=generate(repo)
    check(digest(compact(locked))=="8301a46013728707de36b1fd9b4eaca1be744228878a8e4c6c1ec71eab519e76",
          "previous decisions")
    import evaluation_bundle as e
    previous=json.loads((EARLY/"readback.json").read_bytes())
    src=Corpus(repo)
    data=src.rows("model","train")
    assign=fold_ids(data).tolist()
    studies={r["name"]:[x for x,i in zip(data,assign,strict=True) if i==k]
             for k,r in enumerate(details["trials"][:-1])}
    studies.update({k:json.loads(src._read("model",k)) for k in ("evaluation_a","evaluation_b","consumer")})
    studies["transfer"],inventory=transfer.panel(src)
    earlier=previous["folds"]+[previous["historical"][k] for k in ("evaluation_a","evaluation_b","consumer")]
    earlier.append(previous["transfer"])
    materials=[]
    files=[]
    history=[]
    expected=[[] for _ in ARMS]
    panels={}
    for k,((name,rows),old) in enumerate(zip(studies.items(),earlier,strict=True)):
        owner=min(k,5)
        tag=details["trials"][owner]["name"]
        _,_,controls,long,_,_=parts[tag]
        pair=[long,controls["pooled"]]
        if owner==len(materials):
            materials.append(pair)
        check(pair==materials[owner],"same model")
        w=np.array([static(a) for a in pair],dtype=np.int64)
        indices=groups(rows)
        held=[]
        x,y=xy(rows)
        for j,m in enumerate(pair):
            check(e.predict_rows(m,rows)==(x@w[j].T).argmax(axis=1).tolist(),"original predictions")
        groups_seen=[]
        for i,ids in enumerate(indices):
            groups_seen.append((ids,i))
        by_file=[None]*len(indices)
        for ids,i in sorted(groups_seen):
            sid=len(files)
            n=len(ids)
            check(ids==list(range(ids[0],ids[0]+n)),"contiguous file")
            local=x[ids]
            now=local.cumsum(axis=0)
            prefix=np.vstack((np.zeros((1,257),dtype=np.int64),now))
            offsets=np.arange(n)
            prefix_at=(offsets//8)*8
            models=offsets//8%2
            gen=offsets//8
            matrices=w[models]
            dynamic=lambda vectors:(matrices@vectors[:,:,None]).squeeze(-1).argmax(1)
            labels=y[ids]
            raw=(local@w[0].T).argmax(axis=1)
            running=(now@w[0].T).argmax(axis=1)
            pooled=(now@w[1].T).argmax(axis=1)
            epoch=dynamic(now-prefix[prefix_at])
            rebuilt=dynamic(now)
            batch=[raw,running,running,dynamic(local),epoch,rebuilt,rebuilt]
            correct=[int((a==labels).sum()) for a in batch]
            prior=old["files"][i]
            check([n,correct[0],correct[1],int((pooled==labels).sum())]==
                  [prior[0],prior[12],prior[8],prior[9]],"prior paired counts")
            for t,j in enumerate(ids):
                r=rows[j]
                history.append([sid,t,owner,r["id"],r["x"]])
                for a,scores in enumerate(batch):
                    expected[a].append([sid,t,r["id"],int(gen[t]) if a>=3 else 0,
                                        int(batch[3 if a>=3 else 0][t]),int(scores[t])])
            curve=[]
            for limit in WINDOWS:
                start=0 if limit is None else np.maximum(0,offsets-limit)
                predictions=((now-prefix[start])@w[0].T).argmax(1)
                curve.append(int((predictions==labels).sum()))
            check(curve[0]==correct[0] and curve[-1]==correct[1],"history endpoints")
            by_file[i]=[n,int(raw[0]==labels[0]),*correct,*curve[1:-1]]
            files.append(sid)
        panels[name]=by_file
    fixture=dict(models=materials,history=history)
    check(len(history)==1962 and len(files)==258,"campaign population")
    return fixture,dict(arms=ARMS,windows=WINDOWS,inputs=digest(compact(fixture)),
                      outcomes=[digest(compact(a)) for a in expected],files=panels,
                      model_artifacts=[[e.artifact_id(m) for m in pair] for pair in materials],
                      transfer=inventory,early=digest(compact(locked)))


def metrics(files):
    n=len(files)
    means=[sum(F(r[j],r[0]) for r in files)/n for j in range(2,17)]
    compare=[]
    for a,b in ((1,0),(3,0),(4,3),(5,3),(5,4),(5,1)):
        diff=[r[2+a]-r[2+b] for r in files]
        compare.append([a,b,sum(x>0 for x in diff),sum(x<0 for x in diff),sum(diff),
                        ratio(means[a]-means[b])])
    windows=[means[0],*means[7:],means[1]]
    denominator=sum(r[0] for r in files)
    return dict(files=n,rows=denominator,first_hits=sum(r[1] for r in files),
                singletons=sum(r[0]==1 for r in files),paired=compare,
                macro=list(map(ratio,means[:7])),curve=list(map(ratio,windows)),
                prior_eligible=[sum(r[0]>k for r in files) for k in WINDOWS[:-1]],
                after_first=[sum(r[k]-r[1] for r in files) for k in (2,3)])


def build(repo):
    fixture,report=collect(repo)
    panels=report["files"]
    folds=sum([panels["outer-"+str(i)] for i in range(5)],[])
    report["metrics"]={k:metrics(v) for k,v in dict(held=folds,**panels).items()}
    return fixture,report


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,default=default_repo())
    p.add_argument("--fixture",type=Path)
    opts=p.parse_args()
    data,summary=build(opts.repo.resolve())
    if opts.fixture:
        with opts.fixture.open("xb") as f:
            f.write(compact(data))
    sys.stdout.buffer.write(compact(summary))
