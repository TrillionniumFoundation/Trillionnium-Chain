"""Independent accounting for a generated three-stage task. No deployment or transaction path."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from replay import check

COMMIT = "078f26e5dafe92e35c67dd57d46743694f9b4183"
PINS = {
    "circuit_lock":"7933cefc753d0ca15f5c7104243449a37e21ae5eb2df31ef98ace6737fe52c14",
    "circuit_scores/order2":"1b183a5a588d7afeb7f5e75ad2ee464a14bab262483e7b663e6af22cb3072bd5",
    "circuit_scores/order3":"f05c6152459983c0d570aa1cae6537268c9acb3a513bd684d80070d904bc7e4e",
    "circuit_scores/summary":"771186100ced5449526f6daf1d93ccd46b5d9a03d466fac8b1f4f430a13e1aeb",
}
NAMES = ("n1","n2","n4","n8","n16","normal","visited","balanced")
STRATEGIES = ("pick","random","single","pooled","alternative","privileged")
FIELDS = ("completed","steps","recovery","incorrect")


def load(root,name):
    with (root/(name+".json")).open("rb") as f:
        b = f.read(65537)
    check(len(b)<=65536 and sha256(b).hexdigest()==PINS[name],"source mismatch")
    return json.loads(b)


def natural(x):
    return type(x) is int and x>=0


def feasible(r,n,forced):
    check(len(r)==4 and all(natural(v) for v in r),"counts")
    completed,steps,recovery,wrong = r
    failed = n-completed
    ordinary = steps-recovery
    check(0<=failed<=n and n+2*completed <= ordinary <= 3*n,"stage mass")
    check(failed<=recovery<=ordinary and wrong<=steps,"repair mass")
    # Each uncompleted episode fails precisely once in a recovery state.
    misses = wrong-failed
    check(0<=misses<=recovery and recovery-misses<=(n if forced else 0),"forced recoveries")
    if forced:
        check(recovery>=n,"unreachable exit")  # Even an early failure must have entered recovery.


def validate(panels,source,reported,order):
    check(len(panels)==len(source)==32 and set(reported)==set(NAMES),"world coverage")
    totals = {k:[[0,0] if order==2 else [],[[0]*4 for _ in range(6)],
               [[0]*4 for _ in range(6)]] for k in NAMES}
    for p,m in zip(panels,source,strict=True):
        check(set(p)==set(NAMES),"arm coverage")
        q = m["asked"]
        check(len(q)==6 and all(natural(v) for v in q) and sum(q)==96,"feedback budget")
        work = m["rollout"]
        check(work["tasks"]==96,"exploration")
        feasible([work[f] for f in FIELDS],96,True)
        for k,(edges,clean,fault) in p.items():
            check(len(edges)==(2 if order==2 else 0) and
                  all(natural(v) and v<=3 for v in edges),"discovery")
            for i,v in enumerate(edges):
                totals[k][0][i] += v
            for j,block in enumerate((clean,fault),1):
                check(len(block)==6,"strategies")
                for i,row in enumerate(block):
                    feasible(row,512,j==2)
                    for c,v in enumerate(row):
                        totals[k][j][i][c] += v
    check(totals==reported,"aggregate mismatch")
    return totals


def metrics(panels,source):
    gap = []
    visited = []
    for p,r in zip(panels,source,strict=True):
        base = p["n8"][1]
        gap.append([base[0][0]-b[0] for b in base[1:5]])
        a,b = p["visited"][2][0],p["normal"][2][0]
        visited.append((a[0]-b[0],a[1]-b[1],r["rollout"]["steps"]))
    delta = [sum(col) for col in zip(*gap,strict=True)]
    gain,service,explore = map(sum,zip(*visited,strict=True))
    wins = sum(min(row)>0 for row in gap)
    better = sum(s>0 for s,_,_ in visited)
    primary = dict(route_sum=delta,wins_all=wins,route_pass=min(delta)>0 and wins>=28,
                   feedback_sum=gain,feedback_wins=better,feedback_pass=gain>0 and better>=24)
    cost = {"extra_completed":gain,"extra_service_steps":service,"exploration_steps":explore,
            "min_completed_increment":min(row[0] for row in visited)}
    if gain>0 and service>0 and all(s>0 and d+e>0 for s,d,e in visited):
        cost.update({"pooled_common_price_limit":str(F(gain,service+explore)),
                    "per_world_common_price_limit":str(min(F(s,d+e) for s,d,e in visited)),
                    "service_only_price_limit":str(F(gain,service))})
    return primary,cost


def experiment(root):
    models = load(root,"circuit_lock")
    summary = load(root,"circuit_scores/summary")
    check(summary["registry"]==PINS["circuit_lock"] and tuple(summary["metrics"])==FIELDS
          and tuple(summary["order"])==STRATEGIES and summary["reads"]==[1,1,8,28,1,1],
          "study")
    report = {"commit":COMMIT,"external_benefit_established":False,"reward_eligible":False}
    for n in ("2","3"):
        key = "circuit_scores/order"+n
        check(summary[n]["digest"]==PINS[key],"commitment")
        panels = load(root,key)
        totals = validate(panels,models[n],summary[n]["scores"],int(n))
        primary,price = metrics(panels,models[n])
        if n=="2":
            check(primary==summary["primary"],"primary")
        contrasts = {k:[totals[k][s][0][0] for s in (1,2)] for k in NAMES}
        report[n] = {"totals":contrasts,"comparisons":primary,"feedback":price}
    report["two_input_limit_on_three_input_world"] = {
        "ordinary":str(F(7,16)**3),"forced":str(F(1,4)*F(7,16)**2)}
    return report


if __name__=="__main__":
    print(json.dumps(experiment(Path(sys.argv[1])),sort_keys=True,indent=2))
