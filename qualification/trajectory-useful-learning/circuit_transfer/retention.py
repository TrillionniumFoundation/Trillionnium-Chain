"""Exact replay of calibration choices, price requirements and routing eligibility."""
from collections import Counter
from fractions import Fraction as Q
import json
from pathlib import Path
import sys

from growth_audit import pinned, require

PINS = {
    "bridge_lock.json": "c991210b4ce4bcabeca0023290034392f5b46bb91d643245abe2372520110113",
    "bridge_score.json": "ef10d049d8dba292a7d7935352a4bf781cd28fd0b648c02d4eab0895ffbfca50",
    "scout_lock.json": "8136435c015c77a774411eab8fceee31919b4d6408257cdc740bbdb08b1346a3",
    "scout_score.json": "c93d339154bb91cbd69ec29fed38e191a085319c486fcccf66bd36d0c092b574",
}
SCHEDULE = (0,8,32,128,512,"all")
POINTS = (Q(),Q(1,100),Q(1,10),Q(1,2),Q(1))
POLICIES = ("rollback","filter","new_only","long_rollback","long_filter","fixed","frozen")
CONTROLS = ("frozen","local","raw","reply","tool","role")


def recompute(ratings,method):
    require(method in POLICIES and tuple(n for n,*_ in ratings)==SCHEDULE,"budgets")
    if method in ("fixed","frozen"):
        n = 0 if method=="frozen" else 128
        return dict(retain=n,observed=n,scans=0)
    data = ratings if method.startswith("long_") else ratings[:4]
    require(all(0<=Q(z)<=1 for _,a,b in data for z in (a,b)),"calibration")
    admitted = [Q(v)>=Q(data[0][2]) or method=="new_only" for _,_,v in data]
    if method.endswith("rollback") and False in admitted:
        data = data[:admitted.index(False)+1]
    take = max((Q(a),-i) for i,(_,a,_) in enumerate(data) if admitted[i])
    return dict(retain=data[-take[1]][0],observed=data[-1][0],scans=len(data))


def region(edited, frozen, strongest):
    new,old = map(Q,edited)
    anchor,prior = map(Q,frozen)
    require(0<=anchor<=strongest<=1 and all(0<=x<=1 for x in (new,old,prior)), "scores")
    # A wrong path in a new task switches to the frozen head, which is also a control.
    cap = (new-strongest)/(new-anchor) if new>strongest else Q()
    # The maximal fraction of old positions correct before but incorrect after,
    # given only the marginal rates and allowing arbitrary dependence.
    return dict(new_upper_exclusive=cap, old_requires_zero=old<prior,
                worst_old_loss_mass=min(prior,1-old), guaranteed_old_loss_mass=max(Q(),prior-old))


def gates(fold,prior):
    means = prior["series"]["128"]
    threshold = max(Q(means[c][0]) for c in CONTROLS)
    raw,active = [tuple(map(Q,means[c])) for c in ("frozen","soft")]
    require(tuple(map(Q,fold["fixed"]))==active and tuple(map(Q,fold["frozen"]))==raw,"reference")
    bounds = region(active,raw,threshold)
    for p in POINTS:
        new,old = (1-p)*active[0]+p*raw[0], (1-p)*raw[1]+p*active[1]
        require(tuple(map(Q,fold["route_"+str(p)]))==(new,old),"routing formula")
        predicted = p<bounds["new_upper_exclusive"] and (p==0 or not bounds["old_requires_zero"])
        require(predicted==(new>threshold and old>=raw[1]),"domain test")
    status = {}
    for k,values in fold.items():
        a,b = map(Q,values)
        status[k] = dict(new=a>threshold,old=b>=raw[1],joint=a>threshold and b>=raw[1])
    return status,bounds


def audit(folder):
    parent, base, lock, scores = [json.loads(pinned(folder,n,p)) for n,p in PINS.items()]
    require(base["lock"]==lock["parent"]==PINS["bridge_lock.json"] and
            scores["lock"]==PINS["scout_lock.json"],"binding")
    for n,p in lock["files"].items():
        pinned(folder,n,p)
    folds = {}
    for k,h in base["files"].items():
        section = json.loads(pinned(folder,k,h))
        require(not set(section).intersection(folds) and len(section)==4,"disjoint folds")
        folds.update(section)
    require(set(folds)==set(scores["folds"])==set(base["gates"]) and len(folds)==20,"scope")
    decisions,bounds,seen = {},{},set()
    budget = {k:Counter() for k in POLICIES}
    for tag,fold in folds.items():
        status,limits = gates(scores["folds"][tag],fold)
        decisions[tag],bounds[tag] = status,limits
        held = int(tag[-1])
        for i in range(4):
            if i==held:
                continue
            name = tag+"_"+str(i)
            seen.add(name)
            case = lock["choices"][name]
            n = parent["training"][name]["new"]
            require(n==case["training"]>512 and case["old_rows"]>0 and case["new_rows"]>0,"label budget")
            require(set(case["picks"])==set(POLICIES),"methods")
            for k,v in case["picks"].items():
                require(recompute(case["ratings"],k)==v,"selection")
                bill = budget[k]
                for mode in ("retain","observed"):
                    bill[mode] += n if v[mode]=="all" else v[mode]
                bill["returned_to_frozen"] += v["retain"]==0
                for audience in ("old","new"):
                    bill["eval_"+audience] += v["scans"]*case[audience+"_rows"]
                bill["calibration_labels"] += (case["old_rows"]+case["new_rows"])*int(v["scans"]>0)
    require(seen==set(lock["choices"])==set(parent["training"]) and len(seen)==60,"assignments")
    wins = {}
    require(set(scores["means"]) == set(POLICIES)|{"route_"+str(p) for p in POINTS}, "policy count")
    for k,m in scores["means"].items():
        for j,q in enumerate(("full","old_full")):
            require(sum(Q(r[k][j]) for r in scores["folds"].values())==Q(m[q])*20,"average")
        wins[k]={q:sum(t[k][q] for t in decisions.values()) for q in ("new","old","joint")}
        if k in budget:
            delta = 60*(Q(m["hits"])-Q(scores["means"]["fixed"]["hits"]))
            require(delta.denominator==1,"pilot hits")
            bill = budget[k]
            bill["new_hit_delta"] = int(delta)
            bill["train_saved"] = budget["fixed"]["observed"]-bill["observed"]
    require(wins==scores["wins"] and scores["passed"]==(wins["rollback"]["joint"]==20),"claims")
    directional = {str(p):sum(p<v["new_upper_exclusive"] for v in bounds.values()) for p in POINTS}
    return dict(bills=budget,wins=wins,per_fold=bounds,new_only_error=directional,
                nonzero_old_admissible=sum(not t["old_requires_zero"] for t in bounds.values()),
                zero_old_certified_worst_case=sum(t["worst_old_loss_mass"]==0 for t in bounds.values()),
                inputs=PINS,payment=False)


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1])),indent=2,default=str,sort_keys=True))
