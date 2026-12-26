"""Exact minimax regret when a paid binary signal describes a whole history regime."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations,product
import json
from pathlib import Path
import sys


PIN="674a03b3917bd1cc62fcb13db9f67268e722b64d7116223294955f25b7f316ec"


def require(ok):
    if not ok:
        raise ValueError("inconsistent endpoint or game")


def points(losses,w):
    require(set(losses)=={"logged","self"} and w in (1,2))
    left,right=losses["logged"],losses["self"]
    require(left and set(left)==set(right))
    def price(row):
        require(len(row)==4 and all(type(i) is int and i>=0 for i in row))
        return sum(row)+(w-1)*row[2]
    raw={k:(price(left[k]),price(right[k])) for k in left}
    minima=list(map(min,zip(*raw.values())))
    return minima,{k:(F(x-minima[0]),F(y-minima[1])) for k,(x,y) in raw.items()}


def dot(p,xy):
    return p*xy[0]+(1-p)*xy[1]


def mix(u,v,t):
    return tuple(t*x+(1-t)*y for x,y in zip(u,v))


def cross(x,y):
    return x/(x-y) if x!=y else F(-1)


def lines(points):
    yield from ({k:F(1)} for k in points)
    for i,j in combinations(points,2):
        a,b=points[i]
        c,d=points[j]
        t=cross(c-d,a-b)
        if 0<t<1:
            yield {i:t,j:1-t}


def risk(menu,policy):
    return tuple(sum(z*menu[k][i] for k,z in policy.items()) for i in range(2))


def check_lower(points,p,target,q,r,c,d):
    # Fix one allowed pair of sensor qualities. Include every purchase and
    # response map, even constant, reversed and dominated maps.
    below=[]
    pair=list(points.values())
    for x in pair:
        below.append(dot(p,x))
    for u,v in product(pair,repeat=2):
        xy=c+q*u[0]+(1-q)*v[0],d+(1-r)*u[1]+r*v[1]
        below.append(dot(p,xy))
    require(0<=p<=1 and min(below)==target)
    return len(below)


def solve(costs,q,r,c=0,d=0):
    q,r,c,d=map(F,(q,r,c,d))
    require(min(q,r)>=0 and max(q,r)<=1 and q+r>=1 and min(c,d)>=0)
    require(all(len(v)==2 and all(type(n) in (F,int) and n>=0 for n in v)
                for v in costs.values()))
    l,x=min(((k,v) for k,v in costs.items() if v[0]==0),key=lambda z:z[1][1])
    s,y=min(((k,v) for k,v in costs.items() if v[1]==0),key=lambda z:z[1][0])
    a,b=F(y[0]),F(x[1])
    require(a*b>0 and all(u>=a or v>=b for u,v in costs.values()))
    menu={"logged":(F(0),b),"self":(a,F(0)),"buy":(a*(1-q)+c,b*(1-r)+d)}
    z=min(lines(menu),key=lambda v:(max(risk(menu,v)),v.get("buy",0)))
    worst=risk(menu,z)
    value=max(worst)
    prior={F(0),F(1)}
    for u,v in combinations(menu.values(),2):
        t=cross(v[1]-u[1],v[0]-u[0])
        if 0<t<1:
            prior.add(t)
    p=max(sorted(prior),key=lambda t:min(dot(t,v) for v in menu.values()))
    count=check_lower(costs,p,value,q,r,c,d)
    base=a*b/(a+b)
    threshold=base*(q+r-1)
    fee=dot(b/(a+b),(c,d))
    require((value<base)==(fee<threshold))
    require(sum(z.values())==1 and min(z.values())>=0 and value<=base)
    return dict(value=value,prior_logged=p,endpoint_risks=worst,mix=z,quality=[q,r],
                costs=[c,d],no_observation=base,deterministic=min(a,b),compared=count,
                fee_cap=threshold,weighted_fee=fee,labels=[l,s],gaps=[a,b])


def run(raw):
    require(sha256(raw).hexdigest()==PIN)
    data=json.loads(raw)
    results={}
    for w in (1,2):
        baseline,rows=points(data["losses"],w)
        require(len(rows)==19)
        panel={}
        for k,u,v,c,d in (("none",5,5,0,0),("perfect",10,10,0,0),
                          ("nine",9,9,0,0),("paid",9,9,80,80),
                          ("high",9,9,150,150),("unequal",8,9,100,50)):
            panel[k]=solve(rows,F(u,10),F(v,10),c,d)
        results[str(w)]=dict(minima=baseline,panel=panel)
    return dict(input_sha256=PIN,simulated_signal=True,payment=False,results=results)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]).read_bytes()),default=str,sort_keys=True,indent=2))
