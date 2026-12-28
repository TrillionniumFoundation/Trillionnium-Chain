"""Expected useful-work shortfall with a noisy binary class. Exact finite game."""
from fractions import Fraction as F
import json
import sys

from information_offer import ROOT,original,prepare,verify
from sunk_market import STATES,need

CLASSES=(25,102)
NOISE=(F(0),F(1,100),F(1,20),F(1,10),F(1,4),F(1,2))
PANEL=range(7)


def game(columns):
    """Minimize worst row. Return exact primal and dual distributions."""
    n=len(columns)
    m=len(columns[0])
    need(m>0 and all(len(t)==m and min(t)>=0 for t in columns))
    # Max sum x subject to (1+cost)x <= 1. Use the all-slack basis and
    # Bland's rule. RHS is last, the last row is the negated objective.
    tab=[[F(1+col[i]) for col in columns]+[F(j==i) for j in range(m)]+[F(1)]
         for i in range(m)]
    tab.append([F(-1)]*n+[F(0)]*(m+1))
    basis=list(range(n,n+m))
    while True:
        j=next((i for i,z in enumerate(tab[-1][:-1]) if z<0),None)
        if j is None:
            break
        _,_,r=min((row[-1]/row[j],basis[k],k) for k,row in enumerate(tab[:-1]) if row[j]>0)
        basis[r]=j
        v=tab[r][j]
        tab[r]=[z/v for z in tab[r]]
        for i,row in enumerate(tab):
            if i!=r and row[j]:
                tab[i]=[a-row[j]*b for a,b in zip(row,tab[r],strict=True)]
    scale=tab[-1][-1]
    x=[F(0)]*n
    for j,row in zip(basis,tab[:-1],strict=True):
        if j<n:
            x[j]=row[-1]/scale
    y=[z/scale for z in tab[-1][n:n+m]]
    need(min(x+y)>=0 and sum(x)==sum(y)==1)
    return 1/scale-1,x,y


def endpoints(eps):
    return [(j,q) for j in PANEL for q in sorted({F(0),eps})]


def outcome(loss,pair,points,mask):
    # A label in mask uses station zero, the others station one.
    a,b=[loss[g] for g in pair]
    return [((1-q)*a[j]+q*b[j] if mask>>j&1 else q*a[j]+(1-q)*b[j])
            for j,q in points]


def price(loss,points,y,mask):
    # Best response independently on the two received messages.
    w=[[F(0)]*7 for _ in range(2)]
    for (j,q),p in zip(points,y,strict=True):
        label=0 if mask>>j&1 else 1
        w[label][j]+=(1-q)*p
        w[1-label][j]+=q*p
    def choice(z):
        return min(loss,key=lambda g:(sum(t*r for t,r in zip(z,loss[g],strict=True)),g))
    return tuple(choice(z) for z in w)


def solve(loss,eps,mask=CLASSES[0]):
    need(0<=eps<=F(1,2) and 0<mask<127 and bool(loss))
    points=endpoints(eps)
    seed=min(loss,key=lambda g:(max(loss[g]),sum(loss[g]),g))
    pairs=[(seed,seed)]
    columns=[outcome(loss,pairs[0],points,mask)]
    while True:
        value,x,y=game(columns)
        pair=price(loss,points,y,mask)
        v=outcome(loss,pair,points,mask)
        low=sum(p*t for p,t in zip(y,v,strict=True))
        if low==value:
            break
        need(low<value and pair not in pairs)
        pairs.append(pair)
        columns.append(v)
    # Store marginals only. Joint randomization cannot affect one-message execution.
    plan=[]
    for b in [0,1]:
        row={}
        for p,pair in zip(x,pairs,strict=True):
            if p>0:
                row[pair[b]]=row.get(pair[b],F(0))+p
        plan.append([[g,str(p)] for g,p in sorted(row.items())])
    proof=[[j,str(q),str(p)] for (j,q),p in zip(points,y,strict=True) if p>0]
    peak=max(loss[g][j] for b,row in enumerate(plan) for g,p in row for j in PANEL
             if eps or (mask>>j&1)==1-b)
    return dict(value=str(value),plan=plan,dual=proof,peak=peak,columns=len(columns))


def rows(opt,choices,d,cap):
    all_values={g:tuple(a-b for a,b in zip(opt[d],z,strict=True)) for g,z in choices[d]}
    need(min(map(min,all_values.values()))>=0)
    return {g:y for g,y in all_values.items() if cap is None or max(y)<=cap}


def study(data,prior):
    results=[]
    for e in (0,1):
        opt,choices,_=prepare(data,prior,e)
        for cap in (None,30):
            tables=[rows(opt,choices,d,cap) for d in STATES]
            for eps in NOISE:
                records=[solve(t,eps) for t in tables]
                value=max(F(r["value"]) for r in records)
                results.append(dict(cost=e,cap=cap,error=str(eps),value=str(value),
                                    peak=max(r["peak"] for r in records),
                                    worst=[i for i,r in enumerate(records) if F(r["value"])==value],
                                    records=records))
                print(e,cap,eps,value,float(value),results[-1]["peak"],results[-1]["worst"],
                      file=sys.stderr,flush=True)
    return dict(order=list(data),classes=CLASSES,cases=results)


if __name__=="__main__":
    data=original()
    prior=json.loads((ROOT/"available_offer.json").read_bytes())
    verify(prior,data)
    sys.stdout.write(json.dumps(study(data,prior),sort_keys=True,separators=(",",":"))+"\n")
