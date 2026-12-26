"""Independent latent sources required under a bounded persistent common shift."""
from fractions import Fraction as F
from math import prod, factorial
import json

Q=F(243934234,277063967)
A=F(293,330)
D=F(1,250)
ALPHA=F(1,1000)
POWER=F(19,20)
OWNERS=15
BASE=F(2718,1000)
VAR=(Q+D)*(1-Q-D)


def need(ok):
    if not ok:
        raise ValueError("outside fixed study")


def trial(x,alpha=ALPHA):
    """Oracle benchmark given exact latent rates of one direction."""
    need(x and all(type(y) is F and 0<=y<=1 for y in x) and 0<alpha<1)
    if max(x)>Q+D:
        return F(1)
    return min(F(1),alpha*prod(max(F(0),1+(y-Q)/D) for y in x))


def witness(x,alpha=ALPHA):
    need(all(A-D<=y<=Q+D for y in x))
    zero=prod(D/(y-Q+D) for y in x)
    one=prod(D/(A+D-y) for y in x)
    return zero,one,one*(1-min(F(1),alpha/zero))


def oracle(m,alpha=ALPHA):
    need(type(m) is int and 1<=m<=100 and 0<alpha<1 and D<A-Q<2*D)
    miss,k=max((witness([Q+D]*j+[A-D]*(m-j),alpha)[2],j) for j in range(m+1))
    return 1-miss,k


def ceil(x):
    return -(-x//1)


def bernstein(t,x):
    return ceil(2*t*(VAR+x/3)/(x*x))


def design(m):
    # A sufficient finite, two-sided test, including every single removal.
    need(5<=m<=100 and type(m) is int)
    need(sum(F(1,factorial(j)) for j in range(7))>BASE)
    need(F(1,2)<Q+D<A)
    t=next(j for j in range(1,64) if 2*OWNERS*m/BASE**j<=ALPHA)
    u=12
    false=2*OWNERS*m/BASE**t
    slack=1-POWER-false-OWNERS/BASE**u
    grid=10**7
    left,right=0,int((A-Q-D)*grid)
    need((D/(A-Q))**m<slack)
    while left<right:
        j=(left+right+1)//2
        if (D/(A-Q-F(j,grid)))**m<slack:
            left=j
        else:
            right=j-1
    spread=F(left,grid)
    # Minimize on a fixed grid of splits. Certification uses only the winner.
    def cost(z):
        return max(bernstein(t,z),bernstein(u,spread-z))
    n,z=min((cost(z),z) for i in range(1,100) if (z:=spread*i/100)>0)
    y=spread-z
    b=ceil(F(n,OWNERS-1))
    n=b*(OWNERS-1)
    cut=ceil(n*(Q+D+z))
    full=ceil(F(OWNERS*cut,OWNERS-1))
    need(n>=bernstein(t,z) and n>=bernstein(u,y))
    power=1-(D/(A-Q-spread))**m-OWNERS/BASE**u-false
    need(false<=ALPHA and power>=POWER)
    return dict(groups=m,per_owner_group=b,observations=b*m*OWNERS,
                kept_cut=cut,full_cut=full,null_step=str(z),high_step=str(y),
                t=t,u=u,false_upper=str(false),power_lower=str(power))


def decide(counts,config):
    """Apply to a complete table or a table omitting one designated column."""
    m=config["groups"]
    b=config["per_owner_group"]
    need(len(counts)==m)
    h=len(counts[0])
    need(h in (OWNERS,OWNERS-1))
    need(all(len(row)==h and all(type(v) is int and 0<=v<=b for v in row) for row in counts))
    cut=config["kept_cut" if h<OWNERS else "full_cut"]
    totals=list(map(sum,counts))
    return int(max(totals)>=cut)-int(h*b-min(totals)>=cut)


def run():
    curve=[]
    for m in range(1,13):
        power,k=oracle(m)
        curve.append(dict(groups=m,upper_corners=k,optimal_power=str(power)))
    return dict(q=str(Q),a=str(A),d=str(D),alpha=str(ALPHA),
                exact=curve,sufficient=[design(m) for m in (5,6,8,12,16,24,32,64)],
                production=False,payment=False)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
