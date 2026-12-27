"""Fit the follow-up on training and calibration only, then lock conditional assignment."""
import argparse
from collections import Counter
from fractions import Fraction
from itertools import product
import math
from pathlib import Path
import sys

from fit import train_all, ratio, np
from source_rows import HERE, Corpus, check, compact, default_repo, digest

LOCKS = {
    "DESIGN.md":"70406e0e71383c4fc231eaeb8256c994a1d62072990fe2cd54156c4bcb658179",
    "source_rows.py":"04e06bcfd677d608a5c6c9ce3f635651e766fffc1653eaf80c4f0c23a1cac1d5",
    "fit.py":"5ccb82e930e2cf13b3339a5628ec9f061b2d915c46d66162098b907f46ef33c2",
    "fit.json":"f8605642e40b92dc952e89470bf2f8e1362fc390ef4463b2eb99bc2a67518b2c",
    "FOLLOWUP.md":"214b15ae10a3c84bdcb9497031cdbf1f0a6ef87d2068d1a17ec43c0c3db81da6",
}


def mapping(rows,predictions,routes):
    """All columns share one denominator, including the file denominator of split routes."""
    files = Counter(row["file"] for row in rows)
    multiple = math.lcm(*files.values())
    mass = multiple*len(files)
    check(len(rows)==len(routes) and all(len(z)==len(rows) for z in predictions),"paired predictions")
    grid = [[0]*len(predictions) for _ in range(3)]
    for i,row in enumerate(rows):
        weight = multiple//files[row["file"]]
        for k,p in enumerate(predictions):
            if p[i]==row["label"]:
                grid[routes[i]][k] += weight
    overall = [sum(v) for v in zip(*grid)]
    choice = [max(range(len(overall)),key=lambda k:(part[k],overall[k])) for part in grid]
    achieved = sum(v[k] for v,k in zip(grid,choice,strict=True))
    # Independent traversal of all assignment triples, including inactive routes.
    count = 0
    top = -1
    ties = 0
    for i,j,k in product(range(len(overall)),repeat=3):
        v = grid[0][i]+grid[1][j]+grid[2][k]
        if v>top:
            top,ties = v,0
        count += 1
        ties += v==top
    check(achieved==top and top>=max(overall),"exact optimum")
    used = {choice[k] for k in set(routes)}
    return dict(assign=choice,routes=[routes.count(k) for k in range(3)],active_experts=len(used),
                accuracy=ratio(Fraction(top,mass)),best_fixed=overall.index(max(overall)),
                best_score=ratio(Fraction(max(overall),mass)),ties=ties,tried=count)


def trial(parts):
    import evaluation_bundle as e
    from evaluation import CONTROL_ORDER
    from experiments.model_loop import train,quantize
    parent,fit,calib,pooled,arms = parts
    base = np.array(parent["base"],dtype=np.int64)
    pool = [d for candidate,_ in arms for d in candidate["deltas"]]
    pool += [(np.array(pooled[k]["base"],dtype=np.int64)-base).tolist() for k in (1,8,23)]
    check(len(pool)==21 and all(abs(x)<=32767 for d in pool for row in d for x in row),
          "all deltas fit exactly")
    individuals = [dict(parent,deltas=[d]*3) for d in pool]
    predictions = [e.predict_rows(m,calib) for m in individuals]
    records = []
    routers = []
    xc = np.array([r["x"] for r in calib],dtype=np.int64)
    for checkpoint in (1,8,23):
        for sign in (-1,1):
            router = sign*np.array(pooled[checkpoint]["base"],dtype=np.int64)
            routes = np.argmax(xc@router.T,axis=1).tolist()
            records.append(dict(checkpoint=checkpoint,sign=sign,**mapping(calib,predictions,routes)))
            routers.append(router.tolist())
    pick = max(range(6),key=lambda k:Fraction(*records[k]["accuracy"]))
    win = records[pick]
    final = dict(parent,deltas=[pool[i] for i in win["assign"]],router=routers[pick])
    controls = e.control_models(parent,final,calib,pooled[1]["base"])

    def value(m):
        return e.macro_accuracy(calib,e.predict_rows(m,calib))

    values = {k:value(controls[k]) for k in CONTROL_ORDER}
    attained = Fraction(*win["accuracy"])
    check(attained==value(final) and max(e.macro_accuracy(calib,p) for p in predictions)==
          Fraction(*win["best_score"]),"model realizes the route optimum")
    long_weights = train([row["x"] for row in fit],[row["label"] for row in fit],
                         45*120,initial=base/1024)
    long_model = dict(parent,base=quantize(long_weights).tolist())
    long_value = value(long_model)
    recommend = (win["active_experts"]>=2 and
                 attained>max(max(values.values()),Fraction(*win["best_score"]),long_value))
    report = dict(plans=records,pick=pick,artifact=e.artifact_id(final),bytes=len(e.canonical(final)),
                  controls={k:ratio(v) for k,v in values.items()},
                  control_artifacts={k:e.artifact_id(v) for k,v in controls.items()},
                  selected=max(CONTROL_ORDER,key=values.get),long_artifact=e.artifact_id(long_model),
                  long_accuracy=ratio(long_value),held_back_steps=len(fit)*45*120,
                  development_choice=recommend)
    return report,(final,controls,individuals,long_model)


def refit(src):
    for file,h in LOCKS.items():
        check(digest((HERE/file).read_bytes())==h,"frozen first stage "+file)
    record,parts = train_all(src)
    check(compact(record)==(HERE/"fit.json").read_bytes(),"exact first stage fit")
    out = []
    expanded = {}
    for info in record["trials"]:
        name = info["name"]
        report,expanded[name] = trial(parts[name])
        out.append(dict(name=name,**report))
    check(src.inventory()==record["inputs"],"no extra observations")
    return record,parts,dict(locks=LOCKS,trials=out),expanded


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,default=default_repo())
    p.add_argument("--candidate",choices=("model","cycle-1","cycle-2","cycle-3"))
    args = p.parse_args()
    _,_,out,fitted = refit(Corpus(args.repo.resolve()))
    if args.candidate:
        from contract_wire import canonical
        sys.stdout.buffer.write(canonical(fitted[args.candidate][0]))
    else:
        sys.stdout.buffer.write(compact(out))
