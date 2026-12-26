"""Exact two-stage fixed-trajectory feasibility region using homogeneous integer points."""
import argparse
from fractions import Fraction
from itertools import product
from math import gcd
from pathlib import Path
import sys

import service_mix as z
from service_mix import check

UNIT=((0,0,1),(1,0,1),(1,1,1),(0,1,1))


def cut(poly,a,b,c):
    # Preserve points (x/d,y/d) in a*x + b*y <= c*d.
    def slack(q):
        return c*q[2]-a*q[0]-b*q[1]
    if not poly:
        return []
    out=[]
    prev=poly[-1]
    r=slack(prev)
    for point in poly:
        t=slack(point)
        if (r<0<t) or (r>0>t):
            x,y,d=(r*u-t*v for u,v in zip(point,prev,strict=True))
            factor=gcd(x,y,d)*(1 if d>0 else -1)
            out.append((x//factor,y//factor,d//factor))
        if t>=0:
            out.append(point)
        prev,r=point,t
    return list(dict.fromkeys(out))


def contains(poly,point):
    if not poly:
        return False
    x,y,d=point
    if any(min(v[i]*d-q*v[2] for v in poly)>0 or max(v[i]*d-q*v[2] for v in poly)<0
           for i,q in enumerate((x,y))):
        return False
    prev=poly[-1]
    for u,v,w in poly:
        px,py,pd=prev
        if (u*pd-px*w)*(y*pd-py*d)<(v*pd-py*w)*(x*pd-px*d):
            return False
        prev=(u,v,w)
    return True


def inequalities(initial,ready,deadline,groups):
    for i,due in enumerate(deadline):
        a=b=m=0
        for j in range(i,-1,-1):
            x,y,fixed=groups[j]
            a+=x
            b+=y
            m+=fixed
            start=ready[j] if j else max(initial,ready[j])
            yield a,b,due-start-m,j,i


def solves(initial,ready,deadline,groups,point):
    x,y,d=point
    end=initial*d
    for (u,v,w),r,due in zip(groups,ready,deadline,strict=True):
        end=max(end,r*d)+u*x+v*y+w*d
        if end>due*d:
            return False
    return True


def region(initial,ready,deadline,groups):
    check(len(groups)==len(ready)==len(deadline)>0,"complete arrays")
    check(all(x>0 and y>0 and m>=0 for x,y,m in groups),"positive clocks")
    poly=list(UNIT)
    best=None
    for a,b,c,j,i in inequalities(initial,ready,deadline,groups):
        if best is None or c*(best[0]+best[1])<best[2]*(a+b):
            best=(a,b,c,j,i)
        if poly and c<a+b:
            poly=cut(poly,a,b,c)
    a,b,c,j,i=best
    q=Fraction(c,a+b)
    check(bool(poly)==(c>=0),"zero-cost feasibility")
    check(all(solves(initial,ready,deadline,groups,v) for v in poly),"every vertex replays")
    if poly:
        common=(min(q.numerator,q.denominator),)*2+(q.denominator,)
        check(contains(poly,common) and solves(initial,ready,deadline,groups,common),"common scale")
    check(contains(poly,(1,1,1))==(q>=1),"full observed feasibility")
    return dict(vertices=poly,common_scale=[q.numerator,q.denominator],
                witness=dict(i=i,j=j,x_ns=a,y_ns=b,free_ns=c))


def study(x):
    initial,ready,costs,items=z.intervals(x)
    due=[k[0]+z.prior.b.D for k,tick in x["tail"]["bookings"]]
    result={}
    for xaxis,yaxis in (("record","packet"),("delta","packet"),("commit","packet")):
        groups=[(t[xaxis],t[yaxis],w-t[xaxis]-t[yaxis]) for t,w in zip(items,costs,strict=True)]
        result[xaxis+"_"+yaxis]=region(initial,ready,due,groups)
    return result


def report(folder):
    _,x,_=z.prior.p.recover(z.PREVIOUS/"observations","dense_plain")
    data={"prior_dense":study(x)}
    for name,(x,m) in z.p.read(folder).items():
        data[name]=study(x)
    return z.compact(data)


def finite():
    cases=0
    choices=[(1,1,0),(3,1,1),(1,3,1)]
    for n in (1,2,3):
        for groups in product(choices,repeat=n):
            for gaps in product((0,2),repeat=n):
                ready=[sum(gaps[:j+1]) for j in range(n)]
                for initial,duration in product((0,2),(1,2,4,7)):
                    due=[r+duration for r in ready]
                    poly=region(initial,ready,due,groups)["vertices"]
                    for x,y in product(range(5),repeat=2):
                        q=(x,y,4)
                        check(contains(poly,q)==solves(initial,ready,due,groups,q),"grid and actual schedule")
                        cases+=1
    return cases


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path,nargs="?",default=z.HERE/"observations")
    args=parser.parse_args()
    sys.stdout.buffer.write(report(args.folder))
