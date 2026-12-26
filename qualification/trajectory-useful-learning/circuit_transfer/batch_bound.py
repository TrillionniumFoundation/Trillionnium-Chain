"""Convex hinge bounds for independent batches with arbitrary bounded rate mixing."""
from fractions import Fraction as F
from itertools import accumulate
from math import comb
import json
import sys

import cluster as c
from cluster import UNIT,check

CUT = 101475
WIDTH = (26,34)
COUNT = 8192
D = F(1,250)


def excess(x,y,n,k,width,right):
    # Sum the hinge numerator on a product of two subprobability vectors.
    start,a = x
    offset,b = y
    mass = (0,*accumulate(b))
    moment = (0,*accumulate(i*v for i,v in enumerate(b)))
    low = 0
    for i,w in enumerate(a,start):
        t = k-i-offset
        if right:
            z = t-width
            j = min(len(b),max(0,z+1))
            term = moment[-1]-moment[j]-z*(mass[-1]-mass[j])
        else:
            z = t+width-1
            j = min(len(b),max(0,z))
            term = z*mass[j]-moment[j]
        low += w*term
    # Charge all omitted mass at the largest hinge, including all rounding.
    cap = (n-k+width) if right else (k-1+width)
    upper = low+(UNIT**2-sum(a)*mass[-1])*cap
    check(0<=low<=upper<=UNIT**2*cap)
    return low,upper


def envelope(g,b,p,d,k,width,right):
    check(all(type(v) is int and v>0 for v in (g,b,k,width)))
    check(type(right) is bool and k<=g*b and 0<=d<min(p,1-p))
    n = g*b
    low,high = 0,0
    for j in range(g+1):
        x = c.mass(j*b,p+d)
        y = c.mass((g-j)*b,p-d)
        a,z = excess(x,y,n,k,width,right)
        w = comb(g,j)
        low += w*a
        high += w*z
    den = width*(1<<g)*UNIT**2
    return F(low,den),F(high,den)


def certify(batches):
    check(type(batches) is int and batches>0 and COUNT%batches==0)
    g = (c.M-1)*batches
    size = COUNT//batches
    a = envelope(g,size,c.Q,D,CUT,WIDTH[0],True)
    b = envelope(g,size,c.P,D,CUT,WIDTH[1],False)
    false = 2*c.M*a[1]
    miss = c.M*b[1]
    full = -(-CUT*c.M//(c.M-1))
    out = dict(groups=batches,size=size,per_version=g*size,raw_count=c.M*COUNT,cut=CUT,full=full,
               delta=str(D),width=list(WIDTH),false_hinge=list(map(str,a)),miss_hinge=list(map(str,b)),
               false=str(min(F(1),false)),miss=str(min(F(1),miss)),
               sufficient=bool(false<=F(1,1000) and miss<=F(1,20)))
    print(batches,float(false),float(miss),out["sufficient"],file=sys.stderr,flush=True)
    return out


def run():
    x = c.tail(c.M-1,COUNT,c.Q,D,CUT)
    y = c.tail(c.M-1,COUNT,c.P,D,CUT)
    return dict(primary=certify(16),control=certify(1),production=False,
                control_fixed=dict(false=list(map(str,x)),power=list(map(str,y))))


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
