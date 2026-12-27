"""Recheck two distinct native histories. Transfer uses stripped archived input features only."""
import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from bounds_net import compare

HERE=Path(__file__).resolve().parent
SIBLING=HERE.parent/"v10b_transfer_guard"
PINS={
    HERE/"DESIGN.md":"e8b1838ab063bfc95ea6b8132d2ec18f95003557e273aa5f5e5bea33d27d29cb",
    SIBLING/"replay_guard.py":"7db5ed8b715fbe242c670ae3ac60fa6878bc08bc887b3368c791b7edeefb7a12"
}
for path,h in PINS.items():
    if sha256(path.read_bytes()).hexdigest()!=h:
        raise ValueError(path.name)
sys.path.insert(0,str(SIBLING))
from replay_guard import target_input,encode
from fit_guard import BASIC,check,compact,digest,groups,np,default_repo
from fit_menu import Corpus

VECTORS="formal/pon-nakamoto-v1/vectors/"
INPUTS={
    "formal/pon-nakamoto-v1/model_evolution_oracle.py":"b0ae2c08ab1bf51b3b00879aed4929fbf8906fe8315a4e70f7344dfe37d2f5c8",
    VECTORS+"model-evolution-v5.json":"c572fea49b7ea4c1beee64623c499fe2565ab462bfe431747aeaea0dc27db1e5",
    VECTORS+"model-task-windows-v1.json":"9fa725df386ee99dfe9292afc10502a038f665204cb8bf6d6fd137a5fe2f0194",
    "config/pon/model-family-evolution-v3.json":"dd754c4ffaf863522da856cafa892cde0957fcbf7766205e6eb914c73f576923",
    "config/pon/model-evidence-v3.json":"d665b9aa8f48e0ac90055868e5716ec133f2546497c6fbb4128d6934dfcb5eb0"
}
ARCHIVE={"chain":"15d8d1f2a15942cf8f0aecb1ea8e0862b899a664",
         "retention":"47464f7a2a03a0e0c900c1a80b526d612b9ec7e6"}


def read(src,group,name):
    return json.loads(src.git("cat-file","blob",ARCHIVE[group]+":"+name+".json"))


def validate_history(src,vector):
    history=read(src,"chain","observations/history")
    summary=read(src,"chain","summary")
    check(history["network"]==vector["context"]["network"] and
          summary["per_run"]["distinct_confirmed_releases"]==2,"two confirmed transitions")
    for i,name in enumerate(("first","second")):
        r=history["rounds"][i]
        v=vector[name]
        check(r["current"]==v["release"] and r["contribution"]==v["contribution"]
              and r["evidence"][1:3]==[v["correct"],v["score"]],"release evidence")
        check(r["release_observations"][-1][-4:]==[6,12,12,True]
              and r["release_observations"][-1][0]==62+128*i,"observed confirmation")
    check(history["rounds"][1]["parent"]==vector["first"]["release"],"parent")
    blocks=history["blocks"]
    change=sum(row[1] for row in blocks[62:190])
    tx=sum(sum(row[2]) for row in history["rounds"][1]["events"])
    check(change==128*49508+12+tx,"encoded block accounting")
    return dict(network=history["network"],model_bytes=len(bytes.fromhex(vector["second"]["model"])),
                to_190_bytes=sum(row[1] for row in blocks[:190]),change_packet_bytes=change,
                change_signed_bytes=tx,payload_bytes=len(bytes.fromhex(vector["second"]["payload"])),
                prior_to_next_clock_ns=[r["checkpoints_ns"][1][1]-r["checkpoints_ns"][0][1]
                                        for r in summary["runs"]])


def restore_linear(evo,family,samples,visits):
    # Recreate the frozen operations without loading the original fixture generator.
    weights=np.zeros((3,257),dtype=np.int64)
    corrections=0
    for i in range(visits):
        row=samples[i%len(samples)]
        x=np.array(row["features"],dtype=np.int64)
        k=int((weights@x).argmax())
        if k!=row["label"]:
            corrections+=1
            weights[k]-=x
            weights[row["label"]]+=x
    return weights-weights[0],corrections


def restore_retention(src,evo,family,panels,windows):
    meta=read(src,"retention","summary")
    h,a,b=panels.values()
    models={}
    receipts={}
    for name,rows in (("old72",a),("new72",b),("both72",a+b),("all185",h+a+b)):
        older=meta["models"][name]
        weights,c=restore_linear(evo,family,rows,older["visits"])
        check(c==older["corrections"],"frozen fit")
        if name in ("old72","new72"):
            check(weights.tolist()==windows[int(name=="new72")]["trained"],"retained matrix")
        if name=="old72":
            router=[0]*260
            router[1]=router[259]=1
            coeff=evo.derive([0]*3855,7,7,[dict(target=1,rank=1,factors=router),
                                            evo.rank_two(3,weights.tolist())])
            first=weights
        else:
            coeff=evo.derive(models["old72"][0],7,7,[evo.rank_two(0,(weights-first).tolist())])
        raw=evo.encode_model(family,coeff,7)
        check(len(raw)==7758 and evo.artifact(family,coeff,7).hex()==older["artifact"],"native model identity")
        models[name]=evo.decode_model(raw,family)
        receipts[name]=dict(artifact=older["artifact"],visits=older["visits"],corrections=c)
    visits={}
    runs=[]
    for i in range(6):
        current=read(src,"retention","observations/trial-"+str(i))
        n=current["strategy"]
        parent,child=current["rounds"]
        if i==0:
            network=current["network"]
        check(current["network"]==network,"one retention network")
        check(child["parent"]==parent["release"] and child["start_tip"]==parent["end_tip"] and
              parent["artifact"]==receipts["old72"]["artifact"] and child["artifact"]==receipts[n]["artifact"],
              "frozen V5 succession")
        check(parent["observations"][-1][-4:]==child["observations"][-1][-4:]==[6,12,12,True] and
              parent["observations"][-1][0]==62 and child["observations"][-1][0]==190 and
              child["evidence"][1:5]==[0,6,2,666666],"native evidence")
        visit=visits.setdefault(n,set())
        visit.add(current["producer"])
        check(child["release"]==receipts[n].setdefault("release",child["release"]),"paired release")
        runs.append(dict(strategy=n,producer=current["producer"],elapsed_ns=current["elapsed_ns"],
                         packet_bytes=current["packet_bytes"]))
    check(set(visits)=={"new72","both72","all185"} and
          all(v=={"legacy","authenticated_v1"} for v in visits.values()),
          "all native histories")
    return models,dict(artifacts=receipts,runs=runs,network=current["network"])


def prediction(evo,entry,rows):
    coeff,mask=entry
    answers=evo.predictions(coeff,mask,rows)
    w=np.array(coeff,dtype=np.int64).reshape(5,3,257)
    x=np.array(rows,dtype=np.int64)
    valid=[j for j in range(3) if mask&(1<<j)]
    route=np.array(valid)[(x@w[1,valid].T).argmax(axis=1)]
    logits=x@w[0].T+np.einsum("ik,ijk->ij",x,w[2+route])
    check(answers==logits.argmax(1).tolist(),"independent active expert and prediction")
    return answers


def retention(old,new,rows):
    prior=sum(r["label"]==a for a,r in zip(old,rows,strict=True))
    now=sum(r["label"]==b for b,r in zip(new,rows,strict=True))
    losses=sum(a==r["label"] and b!=a for a,b,r in zip(old,new,rows,strict=True))
    corrections=now-prior+losses
    changed=sum(a!=b for a,b in zip(old,new,strict=True))
    return [prior,now,corrections,losses,changed-corrections-losses]


def examine(evo,models,panels,inputs,meta,observe,service):
    names=list(models)
    answers={name:[prediction(evo,m,[r["features"] for r in rows]) for rows in panels.values()]
             for name,m in models.items()}
    prior={name:[retention(a,b,rows) for a,b,rows in zip(answers[names[0]],answers[name],panels.values(),
                                                         strict=True)] for name in names[1:]}
    fs=groups(inputs)
    n=[len(rows) for rows in fs]
    check(len(fs)==sum(meta["by_class"]) and sum(n)==sum(meta["votes"]) and
          meta["by_class"]==[20,0,9] and meta["votes"]==[267,0,123],"public class margins")
    predictions={name:prediction(evo,m,[r["x"] for r in inputs]) for name,m in models.items()}
    outcomes={}
    for key in ("minimum","full"):
        groups_used=[[min(rows,key=lambda i:inputs[i]["id"])] for rows in fs] if key=="minimum" else fs
        tables={name:[[F(sum(vector[i]==c for i in group),len(group)) for c in range(3)]
                      for group in groups_used] for name,vector in predictions.items()}
        outcomes[key]=compare(n,tables,meta["by_class"][2],meta["votes"][2])
        if observe is not None:
            observe(key,n,tables)
        if service is not None:
            service(evo,models,inputs,key,groups_used,predictions)
        outcomes[key]["rows"]=sum(map(len,groups_used))
        outcomes[key]["disagreements"]={name:sum(vector[j]!=predictions[names[0]][j] for ix in groups_used for j in ix)
                                          for name,vector in list(predictions.items())[1:]}
    return dict(old=prior,target=outcomes,predictions={k:digest(compact(v)) for k,v in predictions.items()})


def run(repo,observe=None,service=None):
    for path,h in INPUTS.items():
        check(digest((repo/path).read_bytes())==h,"fixed "+path)
    src=Corpus(repo)
    import model_evolution_oracle as evo
    vector=json.loads((repo/VECTORS/"model-evolution-v5.json").read_bytes())
    oracle=json.loads((repo/VECTORS/"model-task-windows-v1.json").read_bytes())
    family=bytes.fromhex(vector["context"]["family"])
    check(oracle["family"]==family.hex(),"family")
    config=json.loads((repo/"config/pon/model-family-evolution-v3.json").read_bytes())
    check(config["feature"]=="signed-token-hash-256-clipped8-plus-bias-v1" and
          config["classes"]==["M00","M04","M10"],"same feature contract")
    panels=dict(H=evo.EMPIRICAL["tasks"],A=oracle["windows"][0]["rows"],B=oracle["windows"][1]["rows"])
    evaluation=json.loads(src._read("model","evaluation_a"))
    chosen=[min((evaluation[i] for i in indices),key=lambda r:r["id"]) for indices in groups(evaluation)]
    selected={r["id"]:r for r in chosen}
    check(len(chosen)==len(selected)==len(panels["H"])==25 and
          selected.keys()=={r["id"] for r in panels["H"]},"minimum task by source group")
    for row in panels["H"]:
        source=selected[row["id"]]
        check(source["x"]==row["features"] and source["label"]==row["label"] and
              source["file"]==row["source_path"] and source["source_content_sha256"]==row["source_content_sha256"],
              "historical features and provenance")
    direct={}
    for key in ("first","second"):
        ref=vector[key]
        direct[key]=evo.decode_model(bytes.fromhex(ref["model"]),family)
        check(evo.artifact(family,*direct[key]).hex()==ref["artifact"] and
              len(bytes.fromhex(ref["model"]))==7758,"fixed retained artifact")
    historical=validate_history(src,vector)
    historical["artifacts"]={k:vector[k]["artifact"] for k in direct}
    variants,records=restore_retention(src,evo,family,panels,oracle["windows"])
    check(historical["network"]!=records["network"],"separate histories")
    inputs=target_input(src)
    check(all(set(r)=={"id","file","x"} for r in inputs),"no target labels")
    check(digest(compact(inputs))=="27102d753cf6e53e0135b458918128ab962327496bd736f11d39f9010c2b6721",
          "frozen transfer inputs")
    meta=json.loads((BASIC/"outcomes.json").read_bytes())["transfer"]
    first=examine(evo,direct,panels,inputs,meta,observe,service)
    second=examine(evo,variants,panels,inputs,meta,observe,service)
    check(first["old"]["second"][0][:2]==[24,25],"historical score")
    prior=read(src,"retention","summary")
    for n,values in second["old"].items():
        check([v[0] for v in values]==prior["models"]["old72"]["correct"] and
              [v[1] for v in values]==prior["models"][n]["correct"],"old panel match")
    return encode(dict(source=INPUTS,archive=ARCHIVE,features=digest(compact(inputs)),files=29,rows=390,
                       chain=dict(receipts=historical,observed=first),
                       windows=dict(receipts=records,observed=second),release=False,independent=False))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,default=default_repo())
    opts=p.parse_args()
    sys.stdout.buffer.write(compact(run(opts.repo.resolve())))
