"""Restore every source-only cutoff, then replay the unlabeled file openings."""
import argparse
from fractions import Fraction as F
from pathlib import Path
import sys
import json

from fit_prefix import (HERE,GUARD,Corpus,fold_ids,train,groups,decide,np,check,compact,digest,default_repo)
from fit_guard import STREAM,BASIC
from replay_guard import strip_labels,target_input,encode
from pilot_order import apply,permutations,decisive


def summarize(rows,owner,materials,table,heads,pilot,history):
    w,p,_,_=materials
    indexed=groups(rows)
    check(len(indexed)==len(table),"same files")
    files=[]
    for ix,ids in sorted(enumerate(indexed),key=lambda pair:pair[1][0]):
        sid=history[-1][0]+1 if history else 0
        first=rows[ids[0]]
        cell=decide(np.array(first["x"]),w,p)
        for t,i in enumerate(ids):
            check(set(rows[i])=={"x","file","id"},"stripped input")
            history.append([sid,t,owner,rows[i]["id"],rows[i]["x"]])
        n=table[ix][0]
        check(n==len(ids) and ids==list(range(ids[0],ids[0]+n)),"chronological file boundary")
        files.append([cell,n,*[F(table[ix][k],n) for k in (8,12,1,10)]])
    q=heads["center"]
    radius=F(*heads["limit"])
    output=apply(files,q,radius,pilot)
    output["active_file_count"]=len(files)-pilot if output["enabled"] else 0
    output["files"]=len(files)
    output["rows"]=len(rows)
    output["running"]=sum(t[2] for t in files)/len(files)
    output["orders"]=permutations(files,q,radius,pilot)
    output["decision"]=decisive(files,q,radius,pilot)
    check(output["decision"]["enabled"]==output["enabled"],"same pilot answer")
    return output


def run(repo):
    for item,h in {
        "fit_prefix.py":"959202b025dacc2332fabde439d4f0511a578bb6cc525dab3105b4238e3e6035",
        "thresholds.json":"cd07fc432ebb2612cdd80100edb3165fc66662eab21ff8bf23f45f608c2418b3",
        "LOCK.md":"0316e62de82cf9f134de523fde6f66b3a5ec4e9d8d57a35f0b0a58678030e297"
    }.items():
        check(digest((HERE/item).read_bytes())==h,"source lock")
    fitted,models=train(repo)
    check(compact(fitted)==(HERE/"thresholds.json").read_bytes(),"retrain before scoring")
    src=Corpus(repo)
    archive=json.loads((STREAM/"readback.json").read_bytes())
    previous=json.loads((GUARD/"evidence.json").read_bytes())
    base=json.loads((BASIC/"outcomes.json").read_bytes())
    original=src.rows("model","train")
    ids=fold_ids(original).tolist()
    groups_to_read=[]
    for k in range(5):
        view=strip_labels(r for i,r in zip(ids,original,strict=True) if i==k)
        groups_to_read.append(("outer-"+str(k),view,archive["folds"][k]))
    for tag in ("evaluation_a","evaluation_b","consumer"):
        view=strip_labels(json.loads(src._read("model",tag)))
        groups_to_read.append((tag,view,archive["historical"][tag]))
    groups_to_read.append(("transfer",target_input(src),archive["transfer"]))
    result={}
    paired=[]
    sequence=[]
    for k,(tag,rows,old) in enumerate(groups_to_read):
        index=min(k,5)
        record=fitted["fits"][index]
        materials=models[record["name"]]
        if len(paired)==index:
            paired.append(list(materials[2:]))
        report=summarize(rows,index,materials,old["files"],record,fitted["pilot"],sequence)
        before=previous["panels"][tag]
        check([v[0] for v in before["cells"]]==report["whole_counts"],"same exposures")
        check(report["running"]==F(*before["run"]),"same prior cumulative output")
        check([v["fallback"] for v in report["actual"]]==
              [F(*before["broader"][j]) for j in ("matched","locked","average_reference")],
              "identical fallback predictions by file mass")
        result[tag]=report
    signature=digest(compact(dict(history=sequence,models=paired)))
    check(signature==base["inputs"],"exact archive order")
    held=[result["outer-"+str(k)] for k in range(5)]
    overall=[{entry:sum(v["actual"][j][entry]*v["files"] for v in held)/150
              for entry in ("fallback","stream","buffered","whole")} for j in range(3)]
    return encode(dict(source=signature,trials=result,held=overall,release=False,blind=False))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,default=default_repo())
    args=p.parse_args()
    sys.stdout.buffer.write(compact(run(args.repo.resolve())))
