"""Exact integer checks with independently weighted histograms of first predictions."""
import ast
from fractions import Fraction
import hashlib
from itertools import product
import json
from math import comb,prod
from pathlib import Path
HERE=Path(__file__).resolve().parent
BASE=HERE.parent/"v10b_prefix_shift"


def require(ok):
    if not ok:
        raise ValueError("population consistency")


def inputs():
    data=(BASE/"results.json").read_bytes()
    require(hashlib.sha256(data).hexdigest()=="9464fb07d20ec7413a71899a50eccddbd9d1a51c1ece2a44dae19bc75969633c")
    panels=json.loads(data)["trials"]
    fits=json.loads((BASE/"thresholds.json").read_bytes())
    require(fits["pilot"]==20)
    out=[]
    for name,p in sorted(panels.items()):
        index=int(name[-1])if name.startswith("outer")else 5
        a=fits["fits"][index]
        out.append([name,p["whole_counts"],a["center"],a["limit"]])
    module=ast.parse((HERE/"population.py").read_text())
    actual=next(ast.literal_eval(x.value) for x in module.body if isinstance(x,ast.Assign)
                and x.targets[0].id=="PANELS")
    require(actual==out)
    return panels,out


def weighted(hist,center,limit):
    mass=sum(center)
    threshold=Fraction(*limit)
    counts={}
    for v in product(*(range(k+1)for k in hist)):
        if sum(v)!=20:
            continue
        w=prod(comb(k,q)for k,q in zip(hist,v,strict=True))
        value=sum(abs(k*20-q*mass)for q,k in zip(v,center,strict=True))
        counts[value]=counts.get(value,0)+w
    require(sum(counts.values())==comb(sum(hist),20))
    def distance(k):
        return Fraction(k,40*mass)
    total=sum(counts.values())
    enabled=sum(w for k,w in counts.items()if distance(k)<=threshold)
    ties=sum(w for k,w in counts.items()if distance(k)==threshold)
    first=sum(k*w for k,w in counts.items())
    second=sum(k*k*w for k,w in counts.items())
    near=sum(w for k,w in counts.items()if threshold<distance(k)<=threshold+Fraction(1,20))
    return [total,enabled,ties,first,second,near,min(counts),max(counts)]


def check():
    panels,values=inputs()
    actual=json.loads((HERE/"population.json").read_bytes())
    expected={}
    for name,h,c,t in values:
        valueset=weighted(h,c,t)
        prev=panels[name]["orders"]
        require(valueset[:2]==[prev["sets"],prev["enabled"]])
        expected[name]=valueset
    require(expected==actual["results"])
    require(actual["elapsed"]>0)
    print("verified",len(expected),sum(v[0]for v in expected.values()),
          sum(v[1]for v in expected.values()),sum(v[2]for v in expected.values()),
          sum(v[5]for v in expected.values()))


if __name__=="__main__":
    check()
