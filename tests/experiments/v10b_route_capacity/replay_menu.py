"""Score decisions only after the exact selection record has been reproduced."""
import argparse
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from fit_menu import (Corpus,HERE,NARROW,ORIGIN,PREVIOUS,WIDE,check,compact,default_repo,digest,
                      fold_ids,generate,groups,np,predict_grid,ratio,xy)
from bounds import capacities,eligibility,minimum_edits,per_file
from replay_coverage import direct_score
import transfer


def restored(repo):
    for file,stamp in {
        "fit_menu.py":"4716c977fec473843738b4e0b5d207e4b768d2c1165339036982c62669f62070",
        "selection.json":"f4bcd2e923cb997a7b2f8929503231ac262c53ba67d395a1c2812b814023de4d",
        "LOCK.md":"5f7f34cac8ec16142825e121f0bd8c01b43ca27385baa55535ec09451afe4e3e"
    }.items():
        check(digest((HERE/file).read_bytes())==stamp,"selection lock")
    summary,parts=generate(repo)
    check(compact(summary)==(HERE/"selection.json").read_bytes(),"exact locks before scoring")
    return summary,parts


def eligibility_masks(rows,y,routes,out,reference,base):
    hit=(out==y).astype(np.int8)
    primary=eligibility(rows,hit-(reference==y))
    marginal=[eligibility(rows,(hit-(base==y))*(routes==k)) for k in range(3)]
    return primary,np.stack(marginal)


def trial(record,parts,panels,transfer_only=False):
    import evaluation_bundle as e
    from evaluation import assess
    from experiments.model_loop import predict
    from model_contract import load_model_bytes
    parent,model,refs,long,train,calib=parts
    reference=refs[record["reference"]]
    frozen=[]
    routers=None
    prepared={}
    for tag,rows in panels.items():
        routers,votes,routes,out,scores,den=predict_grid(model,rows)
        prepared[tag]=(votes,routes,out,scores,den)
    for arm in record["arms"]:
        actual=dict(model,router=routers[arm["index"]].tolist())
        load_model_bytes(e.canonical(actual))
        check(e.artifact_id(actual)==arm["artifact"],"candidate binding")
        raw=key=None
        if not transfer_only:
            raw,key=e.freeze_bundle(source_commit=ORIGIN,round_number=1,parent_release="00"*32,
                           current=parent,candidate=actual,controls=refs,
                           partitions=dict(train=train,calibration=calib,**panels))
            b=e.verify_bundle(raw,key,expected_parent=record["parent"])
            check(b["selected"]==record["reference"] and b["control_artifacts"]==record["controls"],
                  "reference binding")
        frozen.append((actual,raw,key))
    results={}
    masks={}
    for tag,rows in panels.items():
        x,y=xy(rows)
        votes,routes,out,scores,den=prepared[tag]
        ref=np.array(e.predict_rows(reference,rows))
        base=np.array(e.predict_rows(parent,rows))
        single=e.macro_accuracy(rows,e.predict_rows(long,rows))
        pr,marg=eligibility_masks(rows,y,routes,out,ref,base)
        masks[tag]=(pr,marg)
        upper=capacities(rows,votes,y)
        narrow=F(int(max(scores[:NARROW])),den)
        wide=F(int(max(scores)),den)
        check(narrow<=wide<=F(*upper["x"][0]),"nested menus")
        controls={k:ratio(e.macro_accuracy(rows,e.predict_rows(v,rows))) for k,v in refs.items()}
        arms=[]
        evaluator_rows=0
        for info,(actual,raw,key) in zip(record["arms"],frozen,strict=True):
            j=info["index"]
            labels=e.predict_rows(actual,rows)
            check(labels==out[j].tolist()==predict(actual,x).tolist(),"three prediction paths")
            primary=direct_score(assess(rows,labels,ref.tolist()))
            margins=[direct_score(assess(rows,labels,predict(actual,x,removed=i).tolist())) for i in range(3)]
            check(pr[j]==(primary[-1]>0) and marg[:,j].tolist()==[r[-1]>0 for r in margins],
                  "positive score parity")
            if not transfer_only:
                read=e.evaluate_bundle(raw,key,rows,tag,calibration_rows=calib,expected_parent=record["parent"])
                check(read["predictions"]==labels and direct_score(read["primary"])==primary
                      and [direct_score(m) for m in read["marginal"]]==margins,"official readback")
                check(not any(read[k] for k in ("independent_accepted","ordinary_hepta_entry",
                                               "public_reward_eligible")),"development only")
                bill=read["value_claim"]["verification"]
                evaluator_rows+=bill["evaluation_prediction_rows"]+bill["calibration_prediction_rows"]
            files=per_file(rows,y,votes,ref,out[j])
            edits=[minimum_edits(files,by_row) for by_row in (False,True)]
            value=e.macro_accuracy(rows,labels)
            check(value==F(int(scores[j]),den),"exact menu score")
            arms.append(dict(accuracy=ratio(value),primary=primary,marginal=margins,
                             predictions=digest(compact(labels)),edits=edits,
                             occupancy=np.bincount(routes[j],minlength=3).tolist()))
        check(evaluator_rows==(0 if transfer_only else 3*(8*len(rows)+4*len(calib))),"prediction bill")
        a,b,c=[v["index"] for v in record["arms"]]
        aa,bb,cc=[F(*v["accuracy"]) for v in arms]
        file_counts=[]
        for indices in groups(rows):
            file_counts.append([len(indices),int((ref[indices]==y[indices]).sum()),
                                int((votes[:,indices]==y[indices]).any(0).sum()),
                                int((votes[:,indices]==y[indices]).sum(1).max()),
                                *[int((out[j,indices]==y[indices]).sum()) for j in (a,b,c)]])
        results[tag]=dict(rows=len(rows),files=len(file_counts),outcomes=file_counts,
                          control_accuracy=controls,matched_single=ratio(single),evaluator_rows=evaluator_rows,
                          arms=arms,capacity=upper,narrow=ratio(narrow),wide=ratio(wide),
                          menu_digest=digest(compact(scores.tolist())),primary_positive=[int(pr[:NARROW].sum()),
                                                                                     int(pr.sum())],
                          decomposition=list(map(ratio,[narrow-aa,wide-narrow,wide-cc,
                                                          F(*upper["x"][0])-wide,
                                                          F(*upper["row"][0])-F(*upper["x"][0])])))
    joint=None
    if {"evaluation_a","evaluation_b"}<=set(masks):
        a,ma=masks["evaluation_a"]
        b,mb=masks["evaluation_b"]
        either=a & b
        both=either & (ma&mb).any(axis=0)
        joint=dict(primary=[int(either[:NARROW].sum()),int(either.sum())],
                   shared=[int(both[:NARROW].sum()),int(both.sum())],
                   selected=[bool(both[v["index"]]) for v in record["arms"]])
    return dict(name=record["name"],panels=results,bundles=[v[2] for v in frozen],joint=joint)


def union(trials):
    scored=[t["panels"]["evaluation"] for t in trials]
    files=[f for s in scored for f in s["outcomes"]]
    check(len(files)==150 and sum(r[0] for r in files)==1005,"exact union")
    scores=[sum(F(row[j],row[0]) for row in files)/len(files) for j in range(1,7)]
    long=sum(F(*v["matched_single"])*v["files"] for v in scored)/len(files)
    shifted=[row[6]-row[4] for row in files]
    return dict(union=list(map(ratio,scores)),single=ratio(long),
                paired_gain=ratio(scores[-1]-scores[-3]),wins=sum(v>0 for v in shifted),
                losses=sum(v<0 for v in shifted),raw_change=sum(shifted))


def run(repo,include_transfer=False):
    summary,parts=restored(repo)
    src=Corpus(repo)
    original=src.rows("model","train")
    ids=fold_ids(original).tolist()
    trials=[]
    held=set()
    for k,record in enumerate(summary["trials"][:-1]):
        rows=[r for i,r in zip(ids,original,strict=True) if i==k]
        fresh={r["file"] for r in rows}
        check(held.isdisjoint(fresh),"one holdout per file")
        held.update(fresh)
        trials.append(trial(record,parts[record["name"]],dict(evaluation=rows)))
    joint=union(trials)
    fixed=summary["trials"][-1]
    historical={k:json.loads(src._read("model",k)) for k in ("evaluation_a","evaluation_b","consumer")}
    main=trial(fixed,parts["model"],historical)
    prior=json.loads((PREVIOUS/"coverage.json").read_bytes())["trials"][0]
    check(prior["bundle"]==main["bundles"][0],"same main bundle")
    for tag,s in main["panels"].items():
        for key in ("accuracy","primary","marginal","predictions"):
            check(s["arms"][0][key]==prior["panels"][tag][key],"same historical outcome")
    out=dict(outer=trials,pooled_outer=joint,main=main,original_evaluator_rows=sum(
             x["evaluator_rows"] for t in trials+[main] for x in t["panels"].values()),
             release=False,public_reward=False,blind=False)
    if include_transfer:
        rows,info=transfer.panel(src)
        out["transfer"]=dict(inventory=info,diagnostic=trial(fixed,parts["model"],
                                                             dict(transfer=rows),True))
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,default=default_repo())
    p.add_argument("--transfer",action="store_true")
    args=p.parse_args()
    sys.stdout.buffer.write(compact(run(args.repo.resolve(),args.transfer)))
