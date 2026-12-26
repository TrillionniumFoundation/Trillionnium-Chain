"""Exact attainable prices and regret of choosing with teacher history."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations,product
import json
from math import gcd
from pathlib import Path
import sys

from edit_game import dot
from replay import check

HEPTA = "9d9267b88d85a5db28fdd06f2970a32127df477a"
PINS = {
    "method_eval1":"02bfdb4dd2ab8cd33d8eda065f9d6eb58e2154ecc8b23ef926cdda21ecd9d3b3",
    "method_eval2":"20eb9940a78d036b6334d6dbd4c2280ca83b88a04ce3b5a649610865bc25ab19",
    "method_fit1":"efc3ce55477bd79df12463f246cfa78590616277d301de72d80c670d32cc9df8",
    "method_fit2":"d16901bfc18fff3395a10bfe66b2c1aa34dbe7c81a98c0d180751e7d902772d7"}
GATES = ("bp","logistic512","scaled_spectral_relu_joint")
HEADS = ("bp","direct","lexical","no_action","no_overlap","softmax")
STATES = ("logged","self")
NAMES = tuple(f"{g}/{h}" for g,h in product(GATES,HEADS))
P,Q,N = 13239,29058,4201


def locked(folder,name):
    with (folder/(name+".json")).open("rb") as stream:
        b = stream.read(65537)
    check(len(b)<=65536 and sha256(b).hexdigest()==PINS[name],"inputs")
    doc = json.loads(b,parse_float=F)
    doc.pop("ns")
    return doc


def load(folder):
    a,b,t,u = [locked(folder,k) for k in PINS]
    check(a==b and t==u and a["fits"]==[PINS["method_fit1"],PINS["method_fit2"]],"repetition")
    check(set(t["methods"])==set(HEADS),"heads")
    for method in t["methods"].values():
        check(method["selected"]==max(method["history"],key=lambda d:d["correct"]),"development")
    return a


def counts(doc):
    f = doc["features"]
    check([f[k] for k in ("n","groups","calls","m","outside","multi")]==[P+Q,N,P,38,0,0],"panel")
    data = doc["results"]
    check(set(data)=={f"{k}/{s}" for k,s in product(NAMES,STATES)},"population")
    losses = {s:{"never":[0,P,0,N]} for s in STATES}
    timing = {}
    for key in NAMES:
        gate,head = key.split("/")
        for state in STATES:
            r = data[f"{key}/{state}"]
            check((r["n"],r["skip"],r["groups"])==(P+Q,Q,N),"sizes")
            raw = r["raw"]
            for section in raw.values():
                n = section["n"]
                check(all(type(x) is int and 0<=x<=n for x in section.values()),"count")
                check(section["joint"]<=section["first"]<=min(section[k] for k in
                      ("method","service","three")) and
                      abs(section["first"]-section["reverse"])<=section["ties"],"order")
            check(raw["first"]["n"]==N and raw["all"]["n"]==P,"all dialogues invoke")
            for x,y in (("first","later"),("seen","unseen")):
                check(all(raw[x][k]+raw[y][k]==v for k,v in raw["all"].items()),"strata")
            fp,fn,w,z,c,e = [r[k] for k in ("fp","fn","wrong","perfect","correct","exact")]
            check(all(type(v) is int and v>=0 for v in (fp,fn,w,z,c,e)) and z<=N and fp<=Q and
                  e==raw["all"]["joint"] and fn+w+e==P and Q-fp+e==c and
                  (N-z<=fp+fn+w<=P+Q-z) and (z==N)==(c==P+Q),"decomposition")
            check(abs(r["balanced"]-(F(Q-fp,Q)+F(e,P))/2)<F(1,10**13),"balance")
            check(timing.setdefault(gate,(fp,fn))==(fp,fn),"same gate")
            if state=="logged":
                check(r["prior_disagreement"]==0,"teacher")
            if head in ("lexical","no_action"):
                check(r["choices"]==data[f"{key}/self"]["choices"],"action independent")
            losses[state][key] = [fp,fn,w,N-z]
        check(losses["logged"][key][-1]==losses["self"][key][-1],"first error")
    return losses


def det(x):
    if len(x)==1:
        return x[0][0]
    if len(x)==2:
        (a,b),(c,d) = x
        return a*d-b*c
    (a,b,c),(d,e,f),(g,h,i) = x
    return a*(e*i-f*h)-b*(d*i-f*g)+c*(d*h-e*g)


def primitive(x):
    common = gcd(*x)
    return tuple(v//common for v in x) if common else ()


def normals(losses,key):
    v = losses[key]
    n = len(v)
    check(n in (3,4),"axes")
    return [tuple(int(i==j) for j in range(n)) for i in range(n)]+[
        tuple(a-b for a,b in zip(row,v,strict=True)) for k,row in losses.items() if k!=key]


def rays(u):
    n = len(u[0])
    extremes = set()
    for active in combinations(u,n-1):
        p = [(-1)**j*det([a[:j]+a[j+1:] for a in active]) for j in range(n)]
        if max(p)<=0:
            p = [-v for v in p]
        if min(p)<0 or not any(p):
            continue
        t = primitive(p)
        if t not in extremes and all(dot(t,s)>=0 for s in u):
            extremes.add(t)
    return sorted(extremes)


def strict(u,points):
    if not points:
        return None
    v = primitive([sum(t) for t in zip(*points,strict=True)])
    return v if all(dot(s,v)>0 for s in u) else None


def collapse(data,coupled):
    return {key:[a+c,b+c,d] if coupled else [a,b,c,d] for key,(a,b,c,d) in data.items()}


def evaluate(pricing,real):
    labels = {}
    worst = (F(-1),"","",())
    strict_worst = worst
    for key in pricing:
        u = normals(pricing,key)
        points = rays(u)
        interior = strict(u,points)
        labels[key] = {"vertices":len(points),"interior":interior}
        for p in points:
            v,other = min((dot(p,s),k) for k,s in real.items())
            regret = (F(dot(p,real[key])-v,sum(p)),key,other,p)
            worst = max(worst,regret)
            if interior:
                strict_worst = max(strict_worst,regret)
    def record(entry):
        value,selected,opt,p = entry
        check(value>=0,"nonnegative regret")
        return dict(supremum=str(value),selected=selected,optimum=opt,price=p)
    strict_keys = [k for k,r in labels.items() if r["interior"]]
    check(strict_keys,"strict decisions")
    return dict(cells=labels,worst=record(worst),strict_limit=record(strict_worst))


def scenarios(data):
    outcome = {}
    for coupled in (False,True):
        a,b = [collapse(data[s],coupled) for s in STATES]
        options = dict(logged=evaluate(a,b),student=evaluate(b,b))
        for k in ("worst","strict_limit"):
            check(options["student"][k]["supremum"]=="0","self regret")
        outcome["coupled" if coupled else "independent"] = options
    return outcome


if __name__=="__main__":
    rows = counts(load(Path(sys.argv[1])))
    print(json.dumps(dict(hepta=HEPTA,pins=PINS,losses=rows,cases=scenarios(rows)),sort_keys=True,indent=2))
