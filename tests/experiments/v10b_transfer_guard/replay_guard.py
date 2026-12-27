"""Use the previously scored file-level counts. The target view has no task labels."""
import argparse
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from fit_guard import (HERE,BASIC,STREAM,CAP,check,compact,digest,fit,default_repo,groups,np,
                       decide,ratio)
from fit_menu import Corpus,fold_ids,ORIGIN,CANDIDATE
import os
from limits import paired,conditional


def encode(x):
    if isinstance(x,F):
        return ratio(x)
    if isinstance(x,(tuple,list)):
        return [encode(v) for v in x]
    if isinstance(x,dict):
        return {k:encode(v) for k,v in x.items()}
    return x


def strip_labels(rows):
    return [{k:r[k] for k in ("file","id","x")} for r in rows]


def read(rows,w,p,policies,observed,ordered,owner):
    index=groups(rows)
    records=[None]*len(index)
    check(len(index)==len(observed),"all files")
    for slot,ids in sorted(enumerate(index),key=lambda item:item[1][0]):
        counts=observed[slot]
        n,first,raw,run=counts[:4]
        check(n==len(ids) and ids==list(range(ids[0],ids[0]+n)),"file order")
        first_x=np.array(rows[ids[0]]["x"])
        cell=decide(first_x,w,p)
        actions=[policy[cell] for policy in policies]
        sid=0 if not ordered else ordered[-1][0]+1
        for j,i in enumerate(ids):
            check(set(rows[i])=={"id","file","x"},"scoring view")
            ordered.append([sid,j,owner,rows[i]["id"],rows[i]["x"]])
        x=np.array([rows[i]["x"] for i in ids],dtype=np.int64)
        logits=x@w.T
        current=logits.argmax(1)
        cumulative=logits.cumsum(0).argmax(1)
        reverse=logits[::-1].cumsum(0).argmax(1)[::-1]
        check(current[0]==cumulative[0] and cell//2==current[0],"first answer")
        histogram=lambda v:np.bincount(v,minlength=3).tolist()
        records[slot]=dict(size=n,cell=cell,raw=raw,run=run,first=first,policies=actions,
                       raw_labels=histogram(current),sum_labels=histogram(cumulative),
                       reversed=histogram(reverse),changed=int((reverse!=cumulative).sum()))
    return records


def avg(rows,fn):
    return sum((fn(r) for r in rows),F())/len(rows) if rows else None


def report(rows):
    raw=lambda r:F(r["raw"],r["size"])
    run=lambda r:F(r["run"],r["size"])
    diff=lambda r:run(r)-raw(r)
    total=len(rows)
    r0=avg(rows,raw)
    r1=avg(rows,run)
    conditional=[]
    for first in (0,1):
        part=[r for r in rows if r["first"]==first and r["size"]>1]
        conditional.append([len(part),sum(r["size"]-1 for r in part),
                      sum(r["raw"]-first for r in part),sum(r["run"]-first for r in part),
                      sum(map(diff,part),F())/total])
    grouped=[]
    for cell in range(6):
        selected=[r for r in rows if r["cell"]==cell]
        grouped.append([len(selected),sum(map(diff,selected),F())/total])
    best=r0+sum(max(F(),v[1]) for v in grouped)
    global_best=max(r0,r1)
    results=[]
    for idx in range(3):
        active=[r for r in rows if r["policies"][idx]]
        omitted=[r for r in rows if not r["policies"][idx]]
        d=[diff(r) for r in active]
        saved=sum((max(F(),-diff(r)) for r in omitted),F())/total
        missed=sum((max(F(),diff(r)) for r in omitted),F())/total
        gain=sum(d,F())/total
        value=r0+gain
        check(value==r1+saved-missed,"all files retained")
        results.append(dict(used=len(d),used_rows=sum(r["size"] for r in active),
                           changed=sum(r["run"]-r["raw"] for r in active),
                           wins=sum(v>0 for v in d),losses=sum(v<0 for v in d),
                           protected=sum(diff(r)<0 for r in omitted),
                           forgone=sum(diff(r)>0 for r in omitted),value=value,gain=gain,
                           avoided=saved,missed=missed))
    pair_scores={k:paired([r[k] for r in rows]) for k in ("raw_labels","sum_labels")}
    for k in ("raw","run"):
        pair_scores[k+"_errors"]=paired([[r["size"]-r[k],r[k]] for r in rows],first_only=True)
    predicted={k:[avg(rows,lambda r:F(r[k][i],r["size"])) for i in range(3)]
               for k in ("raw_labels","sum_labels","reversed")}
    return dict(files=total,rows=sum(r["size"] for r in rows),first_hits=sum(r["first"] for r in rows),
                sizes=[sum(r["size"]==1 for r in rows),sum(r["size"]>1 for r in rows)],
                raw=r0,run=r1,gain=r1-r0,uniform=global_best,best_cell=best,
                best_file=avg(rows,lambda r:max(raw(r),run(r))),conditioned=conditional,
                predicted=predicted,cells=grouped,policies=results,
                reverse_change=avg(rows,lambda r:F(r["changed"],r["size"])),pairs=pair_scores)


def target_input(src):
    from experiments import model_loop
    check(model_loop.ROOT.resolve()==src.repo.resolve(),"bound corpus")
    paths=set(src.git("ls-tree","-r","--name-only",ORIGIN).decode().splitlines())
    old=[]
    for tag in ("train","calibration","evaluation_a","evaluation_b","consumer"):
        old.extend(json.loads(src._read("model",tag)))
    for i in range(1,4):
        for tag in ("train","calibration","evaluation"):
            old.extend(json.loads(src._read("cycles","cycle-"+str(i)+"/"+tag)))
    ids={r["id"] for r in old}
    content={r["source_content_sha256"] for r in old}
    vectors={tuple(r["x"]) for r in old}
    env=dict(GIT_NO_LAZY_FETCH="1",GIT_ALLOW_PROTOCOL="",GIT_OPTIONAL_LOCKS="0")
    saved={k:os.environ.get(k) for k in env}
    try:
        os.environ.update(env)
        return strip_labels(r for r in model_loop.corpus(CANDIDATE) if r["file"] not in paths
                            and r["id"] not in ids and r["source_content_sha256"] not in content
                            and tuple(r["x"]) not in vectors)
    finally:
        for k,v in saved.items():
            if v is None:
                os.environ.pop(k,None)
            else:
                os.environ[k]=v


def competitors(streams,panels):
    group=[r for trial in streams for r in trial["files"]]
    # Static reference and previously executable rules. Exclude file-wide lookahead and label maxima.
    out={k:avg(group,lambda row:F(row[i],row[0])) for k,i in
         (("locked",1),("ordinary",4),("prior_router",5),("prior_teacher",6),("average_candidate",7),
          ("average_single",8),("average_pooled",9),("average_reference",10),("matched",12))}
    for key in ("current","best_single","mean_merge","pooled"):
        out[key]=sum(F(*p["control_accuracy"][key])*p["files"] for p in panels)/len(group)
    return out


def run(repo):
    for name,h in {
        "fit_guard.py":"c11dc619e8397142c8dff4200d4b5ba05c2970bbd5c3a31256460c5a2f9ff2a0",
        "calibration.json":"06be84be712bbf1fd17236e582b87f0a1e41ede84feb5fb49663d26faf66f237",
        "LOCK.md":"00c27b03811a4bde69b87425d1c8eb8ef2bc239031710b2acba7afce863d42fd"
    }.items():
        check(digest((HERE/name).read_bytes())==h,"lock")
    calibration,models=fit(repo)
    check(compact(calibration)==(HERE/"calibration.json").read_bytes(),"full fitting replay")
    previous=json.loads((BASIC/"outcomes.json").read_bytes())
    stream=json.loads((STREAM/"readback.json").read_bytes())
    cap=json.loads((CAP/"readback.json").read_bytes())
    tags=("evaluation_a","evaluation_b","consumer")
    older=stream["folds"]+[stream["historical"][k] for k in tags]+[stream["transfer"]]
    variants=[p["panels"]["evaluation"] for p in cap["outer"]]+[cap["main"]["panels"][k] for k in tags]
    variants.append(cap["transfer"]["diagnostic"]["panels"]["transfer"])
    src=Corpus(repo)
    train=src.rows("model","train")
    assign=fold_ids(train).tolist()
    fragments=[]
    classes=[]
    for i in range(5):
        cluster=[r for j,r in zip(assign,train,strict=True) if i==j]
        classes.extend(cluster[idx[0]]["label"] for idx in groups(cluster))
        fragments.append(("outer-"+str(i),strip_labels(cluster)))
    fragments.extend((tag,strip_labels(json.loads(src._read("model",tag)))) for tag in tags)
    fragments.append(("transfer",target_input(src)))
    stored=[]
    ordered=[]
    retained=[]
    reports={}
    for i,(name,rows) in enumerate(fragments):
        owner=min(5,i)
        trial=calibration["trials"][owner]
        w,p,single,pooled=models[trial["name"]]
        if owner==len(stored):
            stored.append([single,pooled])
        records=read(rows,w,p,trial["policies"],previous["files"][name],ordered,owner)
        retained.append(records)
    signature=digest(compact(dict(models=stored,history=ordered)))
    check(signature==previous["inputs"],"identical unlabeled sequence and models")
    held=sum(retained[:5],[])
    for i,(name,_) in enumerate(fragments):
        observed=report(retained[i])
        observed["broader"]=competitors([older[i]],[variants[i]])
        reports[name]=observed
    reports["held"]=report(held)
    reports["held"]["broader"]=competitors(older[:5],variants[:5])
    reports["held"]["per_fit_oracle"]=sum(r["files"]*r["best_cell"]
                                          for k,r in reports.items() if k.startswith("outer-"))/len(held)
    for rec in reports.values():
        check(rec["raw"]==rec["broader"]["matched"] and rec["run"]==rec["broader"]["average_single"],
              "archived scores")
    transfer=previous["transfer"]
    population=conditional(held,retained[-1],classes,transfer["by_class"],transfer["votes"])
    check(population["scenarios"][0]==[reports["held"][k] for k in ("raw","run","gain")],
          "source totals")
    return encode(dict(inputs=signature,panels=reports,accounting=population,
                       blind=False,authority=False,release=False))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--repo",type=Path,default=default_repo())
    args=cli.parse_args()
    sys.stdout.buffer.write(compact(run(args.repo.resolve())))
