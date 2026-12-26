"""Fixed owner roster, adaptive withdrawals. Integer window bounds and a tail certificate."""
from fractions import Fraction as F
from functools import lru_cache
import json

from cluster import P,Q,check,mass,pair,UNIT

CAP = 512
D = F(1,250)
PILOT,N = 16,8192
SCALE = 10**32
# For each retained fraction, use a fixed breakpoint v and z-1 in thousandths.
# Event order: profitable-looking null, loss at target, pilot loss, no-signal pilot.
KNOBS = {F(3,4):[(7205,22),(911,23),(2,1000),(9,1300)],
         F(3,5):[(7212,15),(918,16),(2,820),(9,1100)],
         F(1,2):[(7217,10),(923,11),(2,660),(9,880)],
         F(2,5):[(7221,3),(927,4),(2,470),(10,920)]}
EVENTS = [(N,Q,7243),(N,1-P,949),(PILOT,1-P,4),(PILOT,F(1,2),12)]
SIZES = (16,32,64,128,256,512,1024,4096,16384)


def ceil(x,y):
    return -(-x//y)


def limit(m,r,L=CAP):
    check(all(type(i) is int for i in (m,r,L)) and 1<=r<=m and L>0)
    a,b = divmod(L,r)
    return m*a+b


def intervals(m,r,b,L=CAP,single=True):
    # Each participant can extract its count from the cyclic run without scanning the roster.
    q = limit(m,r,L)
    check(type(b) is int and b>0)
    if single:
        q = min(m,q)
    for x in range(0,m*b,q):
        yield x%m,min(q,m*b-x)


def load(m,owner,start,length):
    return length//m+int((owner-start)%m<length%m)


def schedule(m,r,L=CAP):
    q = limit(m,r,L)
    def separated(cap):
        return [ceil(m*n,cap) for n in (PILOT,N-PILOT)]
    return dict(m=m,r=r,slots=q,any_phase=ceil(m*N,q),
                separate=separated(q),single=separated(min(q,m)))


def log_bounds(x,terms=96):
    # atanh series including the first omitted term in the upper remainder.
    check(x>=1 and type(x) is F)
    t = (x-1)/(x+1)
    t2 = t*t
    term = 2*t
    low = F()
    for j in range(terms):
        low += term/(2*j+1)
        term *= t2
    high = low+term/((2*terms+1)*(1-t2))
    return F(low*SCALE//1,SCALE),F(ceil(high.numerator*SCALE,high.denominator),SCALE)


def tail_range(n,p,v):
    a,b = pair(mass(n,p),mass(0,p),v+1)
    return F(a,UNIT**2),F(b,UNIT**2)


def binomial_upper(n,p,v,z):
    # E z**(Y-v)+ = 1-Pr(Y>v) + (1+p(z-1))**n / z**v * Pr_tilt(Y>v).
    check(0<=v<=n and 0<p<1 and z>1)
    w = 1+p*(z-1)
    a = tail_range(n,p,v)[0]
    b = tail_range(n,p*z/w,v)[1]
    u = 1-a+(w**n/z**v)*b
    return F(ceil(u.numerator*SCALE,u.denominator),SCALE)


@lru_cache(None)
def exponential(k,v,t):
    n,p,h = EVENTS[k]
    z = 1+F(t,1000)
    mgf = binomial_upper(n,p,v,z)
    return log_bounds(mgf)[1],log_bounds(z)[0]


def prob(x,bits=24):
    # For x<=0, exp(x) <= (1-x/2**bits)**(-2**bits).
    if x>=0:
        return SCALE
    y = (1<<bits)*x.denominator
    u = ceil(SCALE*y,y-x.numerator)
    for _ in range(bits):
        u = ceil(u*u,SCALE)
    return min(SCALE,u)


def pieces(index,v,t,m,r):
    n,p,h = EVENTS[index]
    u,s = exponential(index,v,t)
    penalty = F(m*n*min(m,limit(m,r)),2)*(D*F(t,1000))**2
    x = m*u+penalty-r*(h-v)*s
    return (u,s,penalty,x)


def evaluate(m,fraction):
    r = ceil(m*fraction.numerator,fraction.denominator)
    params = KNOBS[fraction]
    bounds = [prob(pieces(i,v,t,m,r)[-1]) for i,(v,t) in enumerate(params)]
    false = min(SCALE,2*bounds[0])
    miss = min(SCALE,bounds[1]+bounds[2])
    advance = min(SCALE,2*bounds[3])
    stats = schedule(m,r)
    return dict(stats,fraction=str(fraction),bounds=bounds,false=false,miss=miss,advance=advance,
                sufficient=bool(1000*false<=SCALE and 20*miss<=SCALE))


def run():
    inputs = {}
    for f,params in KNOBS.items():
        inputs[str(f)] = [dict(v=v,t=t,log_mgf_upper=str(exponential(i,v,t)[0]),
                              log_z_lower=str(exponential(i,v,t)[1])) for i,(v,t) in enumerate(params)]
    return dict(scale=SCALE,exponents=inputs,results=[evaluate(m,f) for f in KNOBS for m in SIZES],
                baseline=schedule(15,14),production=False)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
