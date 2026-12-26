"""Efficient dense allocation and robustness to bounded report replacement."""
import json
from fractions import Fraction as F

import trim_bound as t
from trim_bound import N,PILOT,D,SCALE,check


def geometry(m,r,n,L=t.CAP):
    # Each of the two segments restarts at the same point in the cycle.
    R = t.limit(m,r,L)
    blocks = (PILOT,N-PILOT) if n==N else (PILOT,)
    windows = pairs = largest = area = count = 0
    for b in blocks:
        full,rest = divmod(m*b,R)
        for size,number in ((R,full),(rest,int(rest>0))):
            if not number:
                continue
            a,c = divmod(size,m)
            windows += number
            area += number*size*size
            pairs += number*(a*(a-1)*m//2+c*a)
            largest = max(largest,a+int(c>0))
            count += number*size
    check(count==m*n)
    return dict(windows=windows,area=area,pairs=pairs,largest=largest,count=count)


def second(u,d):
    # Maximum relative second difference, times an upper bound for a change of measure.
    if d<=1:
        return F()
    h = (d-2)*D*u
    check(0<=h<1)
    return D**2*max(u,u*u)/(1-h)


def terms(i,v,c,m,r,g,f):
    n,p,h = t.EVENTS[i]
    check(p+D<1)
    mgf,step = t.exponential(i,v,c)
    u = F(c,1000)
    extra = D**2*u**2*g["area"]/2+g["pairs"]*second(u,g["largest"])
    gap = N-t.KNOBS[f][0][0]-t.KNOBS[f][1][0]
    penalty = gap if i<2 else n-v
    check(h>v and penalty>0)
    return m*mgf+extra,r*(h-v),penalty,step


def failure(form,a):
    log,need,penalty,step = form
    net = need-a*penalty
    return SCALE if net<=0 else t.prob(log-net*step)


def costs(forms,a):
    values = [failure(x,a) for x in forms]
    false = min(SCALE,2*values[0])
    miss = min(SCALE,values[1]+values[2])
    return dict(replaced=a,false=false,miss=miss,advance=min(SCALE,2*values[3]),
                sufficient=bool(false*1000<=SCALE and miss*20<=SCALE))


def certify(m,f):
    r = t.ceil(m*f.numerator,f.denominator)
    a,b = [geometry(m,r,n) for n in (N,PILOT)]
    params = t.KNOBS[f]
    forms = [terms(i,v,c,m,r,a if i<2 else b,f) for i,(v,c) in enumerate(params)]
    lo,hi = -1,r
    check(not costs(forms,hi)["sufficient"])
    while hi-lo>1:
        mid = (hi+lo)//2
        if costs(forms,mid)["sufficient"]:
            lo = mid
        else:
            hi = mid
    return dict(fraction=str(f),m=m,r=r,full=a,pilot=b,base=costs(forms,0),
                accepted=costs(forms,lo) if lo>=0 else None,first_unproven=costs(forms,hi),
                clip=[params[0][0],N-params[1][0]])


def run():
    return dict(scale=SCALE,rows=[certify(m,f) for f in t.KNOBS for m in t.SIZES],production=False)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
