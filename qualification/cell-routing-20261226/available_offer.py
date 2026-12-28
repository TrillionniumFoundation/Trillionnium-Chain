"""Offline dispatch after supply declaration. No identity inference or payment."""
import json
from fractions import Fraction as F
from math import ceil
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import LinearConstraint,milp
from scipy.sparse import coo_matrix

from sunk_market import BITS,STATES,networks,need,realized,rights,suppliers

ROOT=Path(__file__).resolve().parent


def graphs(data,w,e,signal):
    # For each information set construct a witness. Optimality of the reserve
    # is verified separately over all 240 graphs, independent of tie breaking.
    plans=[]
    for d in STATES:
        choices=[(g,tuple(realized(p,g,d,e) for p in data.values()))
                 for g in networks() if not suppliers(g)&~d]
        best=[w[k][d][15] for k in data]
        if signal=="known":
            row=[min(g for g,v in choices if v[j]==a) for j,a in enumerate(best)]
        elif signal=="mask":
            row=[min(choices,key=lambda t:(-min(t[1]),t[0]))[0]]
        else:
            # Protect the grand coalition at all predecessor states. Among
            # remaining graphs prefer those with fewer costly score collisions.
            need(signal=="total")
            floor=[max(w[k][b][15]+(d^b).bit_count() for b in STATES if b&d==b)
                   for k in data]
            candidates=[]
            for g,v in choices:
                if max(a-y for a,y in zip(floor,v,strict=True))>30:
                    continue
                gap=sum(max(a for a,b in zip(best,v,strict=True) if b==y)-z
                        for z,y in zip(best,v,strict=True))
                regret=max(a-b for a,b in zip(best,v,strict=True))
                candidates.append((gap,-len(set(v)),regret,-sum(v),g))
            row=[min(candidates)[-1]]
        plans.append(row)
    return plans


def allocation(data,w,e,signal,mode,unit,rate,minimum,reserve):
    plans=graphs(data,w,e,signal)
    observed={}
    states={}
    for j,(k,p) in enumerate(data.items()):
        for d,plan in enumerate(plans):
            g=plan[j if signal=="known" else 0]
            value=realized(p,g,d,e)
            z=(d,{"known":k,"total":value,"mask":None}[signal])
            states[k,d]=observed.setdefault(z,len(observed)),value
    rows=[]
    col=[]
    entries=[]
    rhs=[]
    def add(k,d,s,scale):
        for i,bit in enumerate(BITS):
            if s&bit:
                rows.append(len(rhs))
                col.append(4*states[k,d][0]+i)
                entries.append(scale)

    for k,t in w.items():
        for d in STATES:
            for s in range(1,16):
                add(k,d,s,-1)
                rhs.append(-unit*t[d][s])
                for bit in BITS:
                    if not d&s&bit:
                        continue
                    add(k,d,s,-1)
                    add(k,d^bit,s,1)
                    marginal=t[d][15]-t[d^bit][15]
                    amount=F(1) if mode=="standby" else max(rate*marginal,
                                                             F(minimum if marginal else 0))
                    rhs.append(-ceil(amount*unit))
            add(k,d,15,1)
            rhs.append(unit*(states[k,d][1]+reserve))
    variables=4*len(observed)
    constraint=coo_matrix((entries,(rows,col)),shape=(len(rhs),variables)).tocsr()
    # Minimize total integer payout over distinct entries only as a tie breaker.
    result=milp(np.ones(variables),integrality=1,
                constraints=LinearConstraint(constraint,-np.inf,rhs),options={"mip_rel_gap":0.})
    need(result.success)
    solution=np.rint(result.x).astype(np.int64)
    need((solution>=0).all() and (constraint@solution<=rhs).all())
    pay=[[d,t,solution[4*i:4*i+4].tolist()] for (d,t),i in observed.items()]
    return dict(cost=e,signal=signal,mode=mode,denominator=unit,rate=str(rate),
                minimum=minimum,reserve=reserve,plans=plans,pay=pay)


def run(data):
    records=[]
    for e in (0,1):
        w={k:rights(p,e) for k,p in data.items()}
        for signal,reserve in (("known",1+e),("total",30),("mask",46)):
            records.append(allocation(data,w,e,signal,"standby",1,F(0),0,reserve))
        records.append(allocation(data,w,e,"known","useful",1,F(1,2) if e else F(3,5),1,0))
        if e==0:
            records.append(allocation(data,w,e,"known","useful",3,F(2,3),0,0))
    return dict(order=list(data),records=records)


if __name__=="__main__":
    data=json.loads((ROOT/"sunk_offer.json").read_bytes())["gross"]
    sys.stdout.buffer.write(json.dumps(run(data),sort_keys=True,separators=(",",":")).encode()+b"\n")
