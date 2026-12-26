"""Rational checks on the two public call timing panels. No trainer or network dependency."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

from replay import check

COMMIT = "96d87a6927c0818514d38b317d91b5b4e2568f5a"
HASHES = {"dialogue_results":"c8e0fc25264f07f7499a4140921e33f1c008380be2a14303f809d9d5e748c71b",
          "quadratic_results":"3bbacbea18f5c6d4b1b0be1b1b8e62ccbc3dbe8c9e3674a4fbc720247941ec23"}
GROUPS = ("seen","unseen")
RECORDS = ("hit","miss","skip","false_call")
PANEL = {"all":(42297,13239),"seen":(10216,3570),"unseen":(32081,9669)}
SQUARE = ("direct","coefficients","weights")
SMALL = SQUARE+("bp","construct","shared")


def data(root,name):
    with (root/(name+".json")).open("rb") as f:
        b = f.read(32769)
    check(len(b)<=32768 and sha256(b).hexdigest()==HASHES[name],"version")
    return json.loads(b)["methods"]


def validate(r,k):
    n,pos = PANEL[k]
    check(all(type(r[t]) is int and r[t]>=0 for t in RECORDS),"counts")
    check(r["n"]==n and r["positive"]==pos and r["hit"]+r["miss"]==pos
          and r["skip"]+r["false_call"]==n-pos,"opportunities")
    correct = F(r["hit"]+r["skip"],n)
    balanced = (F(r["hit"],pos)+F(r["skip"],n-pos))/2
    check(abs(float(correct)-r["accuracy"])<1e-12 and
          abs(float(balanced)-r["balanced"])<1e-12,"rates")


def observations(root):
    a,b = [data(root,k) for k in HASHES]
    check(set(a)&set(b)=={"shared","construct","bp","wide"},"repeat arms")
    for k in set(a)&set(b):
        check(all(a[k][name]==v for name,v in b[k].items()),"repeated model")
    doc = a|b
    check(len(doc)==19,"coverage")
    for r in doc.values():
        for g in PANEL:
            validate(r[g],g)
        for f in RECORDS:
            check(sum(r[g][f] for g in GROUPS)==r["all"][f],"partition")
        d = r["dialogues"]
        check(d["total"]==4201 and 0<=d["perfect"]<=d["total"] and
              0<=d["missed_some"]<=min(d["total"]-d["perfect"],r["all"]["miss"])
              and abs(d["prefix_average"]-d["prefix_sum"]/d["total"])<1e-12,"dialogues")
    doc.pop("oracle")
    return doc


def interval(doc,which,others,groups):
    """Find every x>=0 where FP*x+FN is minimal in EACH requested group."""
    low,high = F(0),None
    for g in groups:
        a = doc[which][g]
        for k in others:
            b = doc[k][g]
            slope = a["false_call"]-b["false_call"]
            budget = b["miss"]-a["miss"]
            if slope>0:
                upper = F(budget,slope)
                high = upper if high is None else min(high,upper)
            elif slope<0:
                low = max(low,F(budget,slope))
            elif budget<0:
                return None
    return None if high is not None and high<low else (low,high)


def vectors(doc,keys):
    rows = {}
    for k in keys:
        a = doc[k]
        losses = []
        for g in GROUPS:
            r = a[g]
            losses.extend((F(r["false_call"],r["n"]-r["positive"]),F(r["miss"],r["positive"])))
        rows[k] = tuple(losses)
    return rows


def dot(x,y):
    return sum(a*b for a,b in zip(x,y,strict=True))


def solve(matrix):
    """Weights sum to one and all chosen column losses have the same value."""
    n = len(matrix)
    rows = [[F(1)]*n+[F(0),F(1)]]+[list(map(F,row))+[F(-1),F(0)] for row in matrix]
    for j in range(n+1):
        pivot = next((i for i in range(j,n+1) if rows[i][j]),None)
        if pivot is None:
            return None
        rows[j],rows[pivot] = rows[pivot],rows[j]
        rows[j] = [x/rows[j][j] for x in rows[j]]
        for i in range(n+1):
            if i!=j:
                z = rows[i][j]
                rows[i] = [x-z*y for x,y in zip(rows[i],rows[j],strict=True)]
    answer = [r[-1] for r in rows]
    return None if min(answer[:-1])<0 else (answer[:-1],answer[-1])


def saddle(loss):
    """Return equal constructive primal and dual values, with direct feasibility checks."""
    keys = sorted(loss)
    size = len(loss[keys[0]])
    active = [k for k in keys if not any(loss[k]!=v and
              all(x<=y for x,y in zip(v,loss[k],strict=True)) for v in loss.values())]
    for n in range(1,min(size,len(active))+1):
        for models in combinations(active,n):
            for cols in combinations(range(size),n):
                sub = [[loss[k][c] for c in cols] for k in models]
                primal,dual = solve(list(zip(*sub))),solve(sub)
                if primal is None or dual is None:
                    continue
                p,v = primal
                u,h = dual
                risks = [dot(p,[loss[k][j] for k in models]) for j in range(size)]
                floors = [dot(u,[loss[k][j] for j in cols]) for k in keys]
                if max(risks)==v==h==min(floors):
                    check(sum(p)==sum(u)==1 and min(p+u)>=0,"simplexes")
                    return dict(value=v,mixture=dict(zip(models,p)),risk=risks,
                                adversary=dict(zip(map(str,cols),u)))
    raise ValueError("no matching lower bound")


def summarize(doc,keys):
    d = {}
    for label,groups in (("observed",("all",)),("seen",("seen",)),("unseen",("unseen",)),
                         ("any_service_mix",GROUPS)):
        d[label] = {k:v for k in sorted(keys) if (v:=interval(doc,k,keys,groups)) is not None}
    loss = vectors(doc,keys)
    floor = [min(v[j] for v in loss.values()) for j in range(4)]
    regret = {k:tuple(x-y for x,y in zip(row,floor)) for k,row in loss.items()}
    return dict(prices=d,worst_rate=saddle(loss),worst_regret=saddle(regret),
                best_single=min((max(row),k) for k,row in loss.items()),
                best_single_regret=min((max(row),k) for k,row in regret.items()))


def report(root):
    doc = observations(root)
    price = interval(doc,"direct",("coefficients",),GROUPS)
    return dict(commit=COMMIT,hashes=HASHES,arms=len(doc),groups=PANEL,
                direct_vs_matched_all_mixes=price,
                direct_vs_matched={g:dict(delta_false=doc["direct"][g]["false_call"]-
                    doc["coefficients"][g]["false_call"],delta_miss=doc["direct"][g]["miss"]-
                    doc["coefficients"][g]["miss"],interval=interval(doc,"direct",("coefficients",),(g,)))
                    for g in PANEL},
                comparisons={g:summarize(doc,k) for g,k in (("all",sorted(doc)),
                             ("square",SQUARE),("six_heads",SMALL))},
                dialogue_perfect={k:doc[k]["dialogues"]["perfect"] for k in sorted(doc)},
                scope="Published timing counts only. No task rewards, unseen challenges or adoption.")


if __name__=="__main__":
    print(json.dumps(report(Path(sys.argv[1])),indent=2,sort_keys=True,default=str))
