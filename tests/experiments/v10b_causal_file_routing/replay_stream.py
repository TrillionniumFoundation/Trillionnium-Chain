"""Two independent readbacks of stateful decisions plus unchanged stateless evaluation."""
import argparse
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from fit_stream import (HERE,PREVIOUS,check,compact,default_repo,digest,generate,groups,np,ratio,xy)
from fit_menu import Corpus,ORIGIN,fold_ids
from replay_coverage import direct_score,gate
from stream import Stream
import transfer

COLUMNS=("ordinary","prior_router","prior_teacher","causal_output","causal_single",
         "causal_pooled","causal_reference","whole_document","static_single")


def run_stream(models,rows,interleaved):
    states={}
    results=[None]*len(rows)
    if interleaved:
        ids=groups(rows)
        order=[g[k] for k in range(max(map(len,ids))) for g in ids if k<len(g)]
    else:
        order=range(len(rows))
    for i in order:
        key=rows[i]["file"]
        if key not in states:
            states[key]=Stream(models)
        results[i]=states[key].push(rows[i]["x"])
    check(sum(s.count for s in states.values())==len(rows),"all service inputs")
    return results


def vector_check(models,rows,records):
    """Independent per-file replay from prefix features, rather than prefix logits."""
    x,y=xy(rows)
    core=models.core
    z=np.array(core["base"])+np.array(core["deltas"])
    applied=z@x.T
    choices=applied.argmax(axis=1)
    R=np.array(core["router"])
    ordinary=(R@x.T).argmax(0)
    pooled=np.array(models.teacher)
    fixed=np.array(models.reference)
    matched=np.array(models.long)
    indices=np.arange(len(rows))
    fused=applied[ordinary,:,indices]
    answer=np.zeros((len(rows),len(COLUMNS)),dtype=np.int64)
    singleton=0
    tied=[0,0]
    maximum=0
    switched=[0,0]
    for idx in groups(rows):
        now=x[idx].cumsum(axis=0)
        past=now-x[idx]
        fresh=ordinary[idx]
        slots=[fresh]
        cells=[]
        for k,w in enumerate((R,pooled)):
            table=past@w.T
            best=table.argmax(1)
            clear=(table==table.max(axis=1,keepdims=True)).sum(axis=1)==1
            cells.append(np.where(clear,best,-1))
            option=best if k==0 else np.array(models.actions)[best]
            slots.append(np.where(clear&(option>=0),option,fresh))
            tied[k]+=int((~clear).sum())-1
            switched[k]+=int((slots[-1]!=fresh).sum())
        for p,j in enumerate(idx):
            check(tuple(int(v[p]) for v in slots)==records[j]["slots"],"causal slots")
            for k,name in enumerate(("router_cell","teacher_cell")):
                val=int(cells[k][p])
                check(records[j][name]==(None if val<0 else val),"prefix classification")
        for k,a in enumerate(slots):
            answer[idx,k]=choices[a,idx]
        scores=[fused[idx].cumsum(axis=0),now@matched.T,now@pooled.T,now@fixed.T]
        maximum=max([maximum]+[int(abs(a).max()) for a in scores+[now@R.T]])
        for k,s in enumerate(scores,3):
            answer[idx,k]=s.argmax(axis=1)
        answer[idx,7]=choices[(R@now[-1]).argmax(),idx]
        answer[idx,8]=(x[idx]@matched.T).argmax(axis=1)
        check(len(set(answer[idx[0],:4]))==1,"same starting prediction")
        singleton+=len(idx)==1
    check(answer[:,:7].tolist()==[list(r["predictions"]) for r in records],"independent streams")
    check(answer[:,8].tolist()==[r["matched"] for r in records],"matched single")
    upper=(choices==y).any(axis=0)
    prefix=upper.copy()
    for g in groups(rows):
        prefix[g[0]]=answer[g[0],0]==y[g[0]]
    check(maximum<=32768*2*257*8*32767,"bounded cumulative scores")
    return answer,choices,upper,prefix,dict(singletons=singleton,additional_ties=tied,
                                            changed_slots=switched,max_abs=maximum)


def outcomes(files,index,reference):
    vals=[F(r[index]-r[reference],r[0]) for r in files]
    w=sum(v>0 for v in vals)
    l=sum(v<0 for v in vals)
    gain=sum(vals)/len(vals)
    return [w,l,ratio(gain),*gate(w,l,len(files),gain)]


def pooled(files):
    n=len(files)
    return [ratio(sum(F(row[i],row[0]) for row in files)/n) for i in range(1,len(files[0]))]


def compare_rows(files):
    rows=[]
    for column in range(4,len(files[0])):
        diff=[r[column]-r[4] for r in files]
        rows.append([sum(v>0 for v in diff),sum(v<0 for v in diff),sum(diff)])
    return rows

def evaluate(models,record,parts,panels,previous,transfer_only=False):
    import evaluation_bundle as e
    parent,core,refs,long,train,calib=parts
    reference=refs[record["reference"]]
    frozen=key=None
    if not transfer_only:
        frozen,key=e.freeze_bundle(source_commit=ORIGIN,round_number=1,parent_release="00"*32,
                                   current=parent,candidate=core,controls=refs,
                                   partitions=dict(train=train,calibration=calib,**panels))
        check(key==previous["bundles"][0],"unmodified bundle")
    summary={}
    for kind,rows in panels.items():
        old=previous["panels"][kind]
        records=run_stream(models,rows,False)
        interleaved=run_stream(models,rows,True)
        check(records==interleaved,"document state independence")
        output,votes,upper,prefix,meta=vector_check(models,rows,records)
        ref=e.predict_rows(reference,rows)
        check(ref==[r["reference"] for r in records],"static reference")
        check(e.predict_rows(core,rows)==output[:,0].tolist() and
              e.predict_rows(long,rows)==output[:,8].tolist(),"ordinary predictions")
        for k,d in enumerate(core["deltas"]):
            singleton=dict(core,deltas=[d]*3)
            check(e.predict_rows(singleton,rows)==votes[k].tolist(),"constant expert")
        label=np.array([r["label"] for r in rows])
        correct=(output==label[:,None])
        initial=correct[:,0]
        files=[]
        for ids in groups(rows):
            n=len(ids)
            files.append([n,int((np.array(ref)[ids]==label[ids]).sum()),
                          int(upper[ids].sum()),int(prefix[ids].sum()),
                          *correct[ids].sum(axis=0).tolist()])
        check([f[:3]+f[4:5] for f in files]==[f[:3]+f[4:5] for f in old["outcomes"]],"prior outcomes")
        gates=[outcomes(files,i,1) for i in range(2,len(files[0]))]
        check(gates[2]==old["arms"][0]["primary"],"primary unchanged")
        bill=0
        if not transfer_only:
            result=e.evaluate_bundle(frozen,key,rows,kind,calibration_rows=calib,
                                     expected_parent=record["parent"])
            check(result["predictions"]==output[:,0].tolist() and
                  direct_score(result["primary"])==gates[2] and
                  [direct_score(v) for v in result["marginal"]]==old["arms"][0]["marginal"],
                  "ordinary original evaluation")
            charge=result["value_claim"]["verification"]
            bill=charge["evaluation_prediction_rows"]+charge["calibration_prediction_rows"]
            check(bill==8*len(rows)+4*len(calib),"original model-row count")
        changes=[[int((~initial&col).sum()),int((initial&~col).sum())] for col in correct.T]
        summary[kind]=dict(rows=len(rows),files=files,accuracy=pooled(files),gates=gates,
                           comparisons=compare_rows(files),edits=changes,
                           baseline_model_rows=bill,constant_and_baseline_checks=len(rows)*6,
                           measured_stream_calls=len(rows)*2,projection_count=len(rows)*2*8,
                           predictions=digest(compact(output.tolist())),**meta)
    return summary


def run(repo,include_transfer=False):
    for name,stamp in {
        "fit_stream.py":"a10200a5ff453147bc4883f2898f71147abad8e2597a9cc7f2b5d50aa2e33aec",
        "stream.py":"eb4786594b87b4f7c084bd7901a239adccef619140a2ae2698780d536d2e745b",
        "decisions.json":"8301a46013728707de36b1fd9b4eaca1be744228878a8e4c6c1ec71eab519e76",
        "LOCK.md":"b653f85d0e637588232643c5562ab6cdaf6f52b2e988c71dd7db29ef162c8e10"
    }.items():
        check(digest((HERE/name).read_bytes())==stamp,"locked "+name)
    decisions,instances,summary,parts=generate(repo)
    check(compact(decisions)==(HERE/"decisions.json").read_bytes(),"fit-only decisions")
    prior=json.loads((PREVIOUS/"readback.json").read_bytes())
    src=Corpus(repo)
    train=src.rows("model","train")
    assign=fold_ids(train).tolist()
    folds=[]
    for k,record in enumerate(summary["trials"][:-1]):
        name=record["name"]
        rows=[r for i,r in zip(assign,train,strict=True) if i==k]
        result=evaluate(instances[name],record,parts[name],dict(evaluation=rows),prior["outer"][k])
        folds.append(result["evaluation"])
    files=[r for t in folds for r in t["files"]]
    check(len(files)==150 and sum(r[0] for r in files)==1005,"paired union")
    aggregate=dict(accuracy=pooled(files),comparisons=compare_rows(files),
                   edits=np.sum([f["edits"] for f in folds],axis=0).tolist())
    main={k:json.loads(src._read("model",k)) for k in ("evaluation_a","evaluation_b","consumer")}
    historical=evaluate(instances["model"],summary["trials"][-1],parts["model"],main,prior["main"])
    out=dict(folds=folds,held=aggregate,historical=historical,labels=list(COLUMNS),
             activation=False,blind=False,stream_accepted=False)
    if include_transfer:
        rows,info=transfer.panel(src)
        check(info==prior["transfer"]["inventory"],"identical transfer cases")
        cross=evaluate(instances["model"],summary["trials"][-1],parts["model"],
                       dict(transfer=rows),prior["transfer"]["diagnostic"],True)
        out["transfer"]=cross["transfer"]
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,default=default_repo())
    p.add_argument("--transfer",action="store_true")
    opts=p.parse_args()
    sys.stdout.buffer.write(compact(run(opts.repo.resolve(),opts.transfer)))
