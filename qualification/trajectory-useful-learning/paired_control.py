"""Observable signed contrasts with a paired control under persistent nuisance."""
from fractions import Fraction as F
from functools import lru_cache
from math import isqrt
import json
from persistent_sources import Q,A,D,ALPHA,POWER,OWNERS,ceil,need

SCALE=10**9
T=32000
K=OWNERS+1
FALSE=F(2*K,T)
EARLY=F(K,T)
MISS=(1-POWER-FALSE-EARLY)/K
C=F(99,100)
RHO=F(3,4)
UNIT=10**18
VALUES=(-1,0,1)


def log_unit(x):
    need(1<=x<=2 and type(x) is F)
    v=(x-1)/(x+1)
    lower=2*sum(v**j/j for j in range(1,52,2))
    return lower,lower+2*v**53/(53*(1-v*v))


LOG2=log_unit(F(2))


def logs(x):
    need(type(x) is F and x>0)
    k=0
    while x<1:
        x*=2
        k-=1
    while x>=2:
        x/=2
        k+=1
    a,b=log_unit(x)
    return a+min(k*t for t in LOG2),b+max(k*t for t in LOG2)


def ticks(x):
    lo,hi=logs(x)
    k=lo*SCALE//1
    need(k<=lo*SCALE<=hi*SCALE<=k+2)
    return k


CUT=ceil(logs(F(T))[1]*SCALE)


def root(x):
    """Upward-rounded x^(-3/4)."""
    a=x.denominator**3*UNIT**4
    b=x.numerator**3
    k=isqrt(isqrt(a//b))+1
    need((k-1)**4*b<=a<=k**4*b)
    return F(k,UNIT)


def law(u,v):
    # Fréchet lower joint probability of two successes.
    h=max(F(),u+v-1)
    return (v-h,1-u-v+2*h,u-h)


def extreme(c,e):
    # At fixed mean difference, maximize both extreme probabilities.
    z=min(D,max(-D,(1-A-c-e)/2))
    return law(A+z,c+z+e)


def factors(c,e,bet):
    return tuple(1+bet*(c+v-Q-e) for v in VALUES)


def inverse(c,e,bet):
    return sum(w*root(x) for w,x in zip(extreme(c,e),factors(c,e,bet),strict=True))


@lru_cache(maxsize=64)
def direction(c,e):
    need(type(c) is F and type(e) is F and 0<=2*e<A-Q and D+e<c<1-D-e)
    m,bet=min((inverse(c,e,F(j,10000)),F(j,10000)) for j in range(1,601))
    dec=1-m-2*RHO/SCALE
    need(dec>0)
    target=RHO*CUT/SCALE
    n=ceil((target-logs(MISS)[0])/dec)
    need(target-dec*n<=logs(MISS)[0])
    prices=factors(c,e,bet)
    against=tuple(1+F(1,2)*(A-e-c-v) for v in VALUES)
    need(min(*prices,*against)>0)
    return dict(reference=str(c),lambda_used=str(bet),moment_upper=str(m),required=n,
                enable=list(map(ticks,prices)),stop=list(map(ticks,against)))


@lru_cache(maxsize=32)
def build(base=C,e=F(1,2000)):
    a,b=direction(base,e),direction(1-base,e)
    k=ceil(F(max(a["required"],b["required"]),OWNERS-1))
    return dict(direct=a,inverse=b,per_member=k,pairs=OWNERS*k,
                control=str(base),tolerance=str(e),cut=CUT)


def scores(row,table):
    need(len(row)==3 and all(type(x) is int and x>=0 for x in row))
    return [sum(x*v for x,v in zip(row,table[key],strict=True)) for key in ("enable","stop")]


def advance(prior,row,config):
    # One cumulative row of pair counts for a predetermined version.
    need(len(prior)==2 and all(type(v) is int and v in (-1,0,1) for v in prior))
    result=[]
    for i,(obs,table) in enumerate(((row,config["direct"]),(row[::-1],config["inverse"]))):
        yes,no=scores(obs,table)
        result.append(prior[i] or (1 if yes>=CUT else -1 if no>=CUT else 0))
    return tuple(result)


def uninformative(c,e):
    z=min(D,max(-D,(F(1,2)-c+e)/2))
    w=law(F(1,2)+z,c+z-e)
    prices=[1+F(1,2)*(A-e-c-v) for v in VALUES]
    m=sum(a*root(x) for a,x in zip(w,prices,strict=True))
    return 1-m-2*RHO/SCALE


def fair(config):
    c=F(config["control"])
    e=F(config["tolerance"])
    dec=min(uninformative(c,e),uninformative(1-c,e))
    need(dec>0)
    target=F(1,10**6)
    rounds=ceil((RHO*CUT/SCALE-logs(target/(2*K))[0])/((OWNERS-1)*dec))
    need(rounds<=config["per_member"])
    return dict(checkpoint=rounds,fair_late=str(target),
                expected_pairs_ceiling=ceil(OWNERS*rounds+target*config["pairs"]))


class Panel:
    """Counts per member at equal checkpoints, with irreversible decisions."""

    def __init__(self,config):
        need(config==build(F(config["control"]),F(config["tolerance"])))
        self.config=config
        self.stamp=0
        self.counts=[(0,0,0)]*OWNERS
        self.state=[(0,0)]*K
        self.done=False

    def update(self,rows):
        need(not self.done and len(rows)==OWNERS)
        for row in rows:
            need(len(row)==3 and all(type(x) is int and x>=0 for x in row))
        stamp=sum(rows[0])
        need(self.stamp<stamp<=self.config["per_member"])
        need(all(sum(row)==stamp and all(a>=b for a,b in zip(row,old,strict=True))
                 for row,old in zip(rows,self.counts,strict=True)))
        total=list(map(sum,zip(*rows,strict=True)))
        next_state=[]
        for j,status in enumerate(self.state):
            observed=[v-rows[j][i] if j<OWNERS else v for i,v in enumerate(total)]
            next_state.append(advance(status,observed,self.config))
        self.stamp=stamp
        self.state=next_state
        self.counts=list(map(tuple,rows))
        self.done=stamp==self.config["per_member"] or all(0 not in t for t in self.state)
        return self.done

    def result(self):
        need(self.done)
        return [int(a==1)-int(b==1) for a,b in self.state]


def run():
    configs=[build(c,e) for c in (F(1,2),F(9,10),C)
             for e in (F(),F(1,2000),F(1,1000),F(1,500),F(3,1000))]
    return dict(q=str(Q),a=str(A),common=str(D),threshold=T,scale=SCALE,owners=OWNERS,
                false=str(FALSE),early=str(EARLY),per_version_miss=str(MISS),
                critical=str((A-Q)/2),power=str(1-FALSE-EARLY-K*MISS),
                configs=configs,fair=[fair(x) for x in configs],production=False,payment=False)


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
