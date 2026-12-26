"""Honest binary observations with fresh latent epochs. No service/chain operations."""
from fractions import Fraction as F
import json
from math import comb
import sys

from cluster import Q,P,UNIT,mass,check


D = F(1,250)
K = 5
ALPHA = F(1,1000)
LIMIT = F(1,20)
G = P-Q
A,B,M = P-D,Q+D,P+D
Z = A+2*D/K
GRID = 1<<34
POOLED = ((2097152,1855634),(2162688,1913609),(2621440,2319429),(4194304,3710765))
SEPARATE = ((838860,742998),(5000000,4424787))


def hard(k):
    # Under the null all k have rate B with probability 2**-k. Under the
    # alternative that same event has probability (D/G)**k.
    w = D/G
    check(0<w<1 and A<B<M and w*B+(1-w)*M==P and (B+(Q-D))/2==Q)
    return w**k*max(F(),1-(1<<k)*ALPHA)


def envelope(n,cut,x):
    # C(x)=P(Bin(n,x)<cut), -C'(x)=cut*P(Bin(n,x)=cut)/x.
    i,word = mass(n,x,compact=True)
    missing = UNIT-sum(word)
    lower = sum(word[:max(0,cut-i)])
    at = word[cut-i] if i<=cut<i+len(word) else 0
    return (F(lower,UNIT),F(lower+missing,UNIT),
            F(cut*at,UNIT)/x,F(cut*(at+missing),UNIT)/x)


def line(n,t,z):
    hinge = F(t-1,n-1)
    check(B<hinge<z<=M)
    top = envelope(n,t,z)[1]
    l = A*GRID//1
    h = hinge*GRID//1
    while h-l>1:
        j = (l+h)//2
        x = F(j,GRID)
        _,c,d,_ = envelope(n,t,x)
        if c-d*(z-x)<=top:
            h = j
        else:
            l = j
    x = F(h,GRID)
    check(A<x<=hinge)
    a,c,d,s = envelope(n,t,x)
    eps = max(top,c-d*(z-x))
    check(s>=d>=0 and 0<=eps<=1)
    return dict(anchor=x,intercept=eps,slope=s,endpoint=top,anchor_low=a)


def one(n,t,pooled):
    # The probability assigned to the weaker direction is never above 1/2.
    remote = 1-envelope(n,t,F(1,2)+D)[0]
    if pooled:
        false = sum(comb(K,j)*(1-envelope(n,t,Q-D+2*D*F(j,K))[0])
                    for j in range(K+1))/(1<<K)
        fit = line(n,t,Z)
        miss = fit["intercept"]+fit["slope"]*(Z-A)/(1<<K)
        beta_floor = hard(K)
    else:
        false = K*(1-envelope(n,t,B)[0])
        fit = line(n,t,M)
        miss = (fit["intercept"]+fit["slope"]*D)**K
        remote *= K
        # An actual two-point law at the anchor and M.
        x = fit["anchor"]
        check(x<=P and 0<D/(M-x)<=1)
        beta_floor = (D*fit["anchor_low"]/(M-x))**K
        miss += remote
    false += remote
    check(miss>=beta_floor)
    print("sum" if pooled else "each",n,t,float(false),float(miss),
          float(beta_floor),float(fit["anchor"]),file=sys.stderr,flush=True)
    return dict(pooled=pooled,n=n,total=n if pooled else n*K,cut=t,
                false_upper=str(false),miss_upper=str(miss),miss_lower=str(beta_floor),
                line={k:str(v) for k,v in fit.items()},passes=bool(false<=ALPHA and miss<=LIMIT),
                ruled_out=bool(beta_floor>LIMIT))


def run():
    floors = [hard(i) for i in range(1,K+1)]
    check(all(x>LIMIT for x in floors[:-1]) and floors[-1]<=LIMIT)
    groups = [one(n,t,True) for n,t in POOLED]+[one(n,t,False) for n,t in SEPARATE]
    return dict(floors=list(map(str,floors)),groups=groups,paid=False)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
