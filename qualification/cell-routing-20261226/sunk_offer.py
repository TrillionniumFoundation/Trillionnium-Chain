"""Search schedules measurable by contracted deliveries and observed aggregate score."""
from fractions import Fraction as F
import json
import sys

import numpy as np
from scipy.optimize import linprog

from sunk_market import STATES,aggregate,need,ranks,realized,submasks,suppliers,BITS


def optimize(data,g,w,effort,bonus,signal,reserve=None):
    offers=suppliers(g)
    states=[d for d in STATES if d|offers==15]
    labels={}
    index={}
    for k,p in data.items():
        for d in states:
            y=realized(p,g,d,effort)
            key=(d,k if signal=="panel" else y if signal=="total" else None)
            index[k,d]=labels.setdefault(key,len(labels))
    n=4*len(labels)+1
    obj=np.zeros(n)
    obj[-1]=1 if reserve is None else -1
    vec={}
    def subset(k,d,s):
        key=index[k,d],s
        if key not in vec:
            u=np.zeros(n)
            u[4*key[0]:4*key[0]+4]=[int(bool(s&i)) for i in BITS]
            vec[key]=u
        return vec[key]
    tags=[]
    lhs=[]
    rhs=[]
    for k,p in data.items():
        for d in states:
            for s in range(1,16):
                tags.append([k,d,"right",s])
                lhs.append(-subset(k,d,s))
                rhs.append(-w[k][d][s])
            for l in submasks(d&offers):
                for s in range(1,16):
                    if l&~s:
                        continue
                    v=subset(k,d^l,s)-subset(k,d,s)
                    if reserve is not None:
                        v[-1]=l.bit_count()
                    tags.append([k,d,"deliver",s,l])
                    lhs.append(v)
                    rhs.append(0 if reserve is not None else -bonus*l.bit_count())
            cap=subset(k,d,15).copy()
            if reserve is None:
                cap[-1]=-1
            tags.append([k,d,"cap"])
            lhs.append(cap)
            rhs.append(realized(p,g,d,effort)+(reserve or 0))
    result=linprog(obj,A_ub=lhs,b_ub=rhs,bounds=(None,None),method="highs-ds")
    if not result.success:
        raise ValueError(result.message)
    def fraction(x):
        return str(F(float(x)).limit_denominator(100000))
    dual=[[*tag,fraction(-z)] for tag,z in zip(tags,result.ineqlin.marginals,strict=True)
          if z< -1e-8]
    rows=[[d,t,[fraction(x) for x in result.x[4*i:4*i+4]]] for (d,t),i in labels.items()]
    return F(fraction(result.x[-1])),rows,dual


def build(data):
    output=[]
    for effort in [0,1]:
        choices,w=ranks(data,effort)
        for signal in ("panel","total","mask"):
            best=None
            for bound,g,_,_ in choices:
                if best is not None and bound>=best:
                    break
                reserve,_,_=optimize(data,g,w,effort,1,signal)
                if best is None or reserve<best:
                    best,pick=reserve,g
            bonus,allocation,bonus_dual=optimize(data,pick,w,effort,1,signal,best)
            need(bonus>=1)
            certificates=[]
            for bound,g,_,_ in choices:
                if bound>=best:
                    break
                c=suppliers(g)
                simple=max(w[k][d][15]-realized(panel,g,d,effort)
                    for d in STATES if d|c==15 for k in data for j,panel in data.items()
                    if (k==j or signal=="mask" or (signal=="total" and
                        realized(panel,g,d,effort)==realized(data[k],g,d,effort))))
                if simple>=best:
                    continue
                minimum,_,dual=optimize(data,g,w,effort,1,signal)
                need(minimum>=best)
                certificates.append(dict(network=g,bound=str(minimum),combination=dual))
            output.append(dict(effort=effort,signal=signal,reserve=str(best),network=pick,
                               bonus=str(bonus),allocation=allocation,ceiling=bonus_dual,
                               exceptions=certificates))
    return dict(gross=data,results=output)


if __name__=="__main__":
    sys.stdout.buffer.write(json.dumps(build(aggregate(sys.argv[1])),sort_keys=True,separators=(",",":")).encode()+b"\n")
