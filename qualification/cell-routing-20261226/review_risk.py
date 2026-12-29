"""Sharp conditional risks for fixed deterministic reviewer thresholds on the public panel."""
from fractions import Fraction as F
from itertools import product
import json
from math import comb, lcm
import sys

from information_offer import ROOT,original,prepare,verify
from signal_budget import search

MODES = ("marginal","pair","product")
CAPS = tuple(map(F,("0","1/100","1/50","1/20","1/10")))
P = F(1,10)
SECOND = 32


def event(n,lo,hi,mode):
    if lo>hi:
        return F()
    if mode=="product":
        return sum(comb(n,k)*P**k*(1-P)**(n-k) for k in range(lo,hi+1))
    bound = min(F(1),n*P/lo)
    if mode=="pair" and lo>=2:
        bound = min(bound,n*(n-1)*P*P/(lo*(lo-1)))
    return bound


def risks(n,t,m,mode):
    # To withhold a recommendation, split wrong answers among m-1 alternatives.
    k = n-t+1
    wrong = event(n,t,n,mode)
    hold = event(n,k,min((t-1)*(m-1),n),mode)
    incomplete = event(n,k,n,mode)
    return wrong,hold,incomplete


def offer(m,mode,cap):
    if m==1:
        return (F(),F(),F(),0,0,F())
    choices = [(F(SECOND),F(),F(1),0,0,F(1))]
    for n in range(1,10,2):
        for t in range((n+1)//2,n+1):
            wrong,hold,incomplete = risks(n,t,m,mode)
            if wrong<=cap:
                choices.append((n+SECOND*hold,wrong,incomplete,n,t,hold))
    return min(choices)


def item(option):
    fee,wrong,incomplete,n,t,hold = option
    return dict(n=n,t=t,fee=str(fee),wrong=str(wrong),no_correct_vote=str(incomplete),
                escalate=str(hold))


def market(data,prior,e):
    targets,menus,paid = prepare(data,prior,e)
    base = []
    losses = []
    for d,options in enumerate(menus):
        state = {}
        for g,scores in options:
            paid_sets = [{p for p,s in zip(paid[d],scores,strict=True) if s==value}
                         for value in scores]
            if max(map(len,paid_sets))>4:
                continue
            state[g] = tuple((v-z,len(a)) for v,z,a in zip(targets[d],scores,paid_sets,strict=True))
            worst = max((sum(max(0,x-y) for x,y in zip(paid[d][j],other,strict=True)),j,other)
                        for j,a in enumerate(paid_sets) for other in a)
            losses.append([d,g,*worst])
        if not state:
            raise ValueError("no dispatch")
        base.append(state)
    return base,losses


def funded(base,fees):
    scale = lcm(*(x.denominator for x in fees))
    cost = [int(x*scale) for x in fees]
    tables = [{g:tuple(a*scale+cost[m-1] for a,m in row)
               for g,row in state.items()} for state in base]
    return scale,tables


def run(e):
    if e not in (0,1):
        raise ValueError("cost")
    data = original()
    prior = json.loads((ROOT/"available_offer.json").read_bytes())
    verify(prior,data)
    tables,losses = market(data,prior,e)
    results = []
    games = []
    bank = {}
    for mode,cap in product(MODES,CAPS):
        plans = [offer(m,mode,cap) for m in range(1,5)]
        fees = tuple(x[0] for x in plans)
        if fees not in bank:
            index = len(games)
            bank[fees] = index
            scale,cash = funded(tables,fees)
            proof = search(cash)
            games.append(dict(scale=scale,prices=list(map(str,fees)),proof=proof,
                              target=str(F(proof["value"])/scale)))
            print(e,index,mode,cap,fees,games[-1]["target"],file=sys.stderr,flush=True)
        results.append(dict(model=mode,limit=str(cap),options=list(map(item,plans)),game=bank[fees]))
    return dict(cost=e,order=list(data),losses=losses,cases=results,games=games)


if __name__=="__main__":
    print(json.dumps(run(int(sys.argv[1])),sort_keys=True,separators=(",",":")))
