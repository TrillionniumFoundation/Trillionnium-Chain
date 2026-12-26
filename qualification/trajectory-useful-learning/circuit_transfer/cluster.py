"""Integer enclosures for a retained-set count under independent latent batch rates."""
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from itertools import accumulate
import json
from math import comb
from pathlib import Path
import sys

Q = F(243934234,277063967)
P = F(293,330)
K = 50757
M = 15
B = 4096
W = 1<<144
UNIT = 1<<104
FILES = {"thresholds.json":"d75c12d376834df53e4619f85aea93c980b815d68ca90a527dcb09758005a970",
         "protocol.py":"d5b0f4b8a8afd3cd5834e3acf912111545a2a16874c7bd87c6541ddb7d9bda01",
         "certify.py":"a98d125e90b538f3a9c0cf60474cef55f76c2de8e0e5e685c7b3a08f78e908e1"}


def check(v):
    if not v:
        raise ValueError("collector or probability domain")


def seal(root):
    for path,stamp in FILES.items():
        check(sha256((root/path).read_bytes()).hexdigest()==stamp)
    ref = json.loads((root/"thresholds.json").read_bytes())
    check((ref["m"],ref["b"],ref["q"],ref["p"])==(M,B,str(Q),str(P)))
    check((ref["pilot_full"],ref["pilot_keep"],ref["pilot_read"])==(90,84,8))
    check([v["k"] for v in ref["thresholds"] if v.get("full")]==[K,K+1])


@lru_cache(maxsize=72)
def mass(n,p,*,compact=False):
    # Return a subprobability vector in units of UNIT. Divide by an upper total.
    check(type(n) is int and n>=0 and type(p) is F and 0<p<1)
    a,b = p.numerator,p.denominator-p.numerator
    mode = (n+1)*a//(a+b)
    total = W
    sides = []
    for step,count in ((-1,mode),(1,n-mode)):
        lo = hi = W
        values = []
        i = mode
        for j in range(count):
            if step==1:
                u,v = (n-i)*a,(i+1)*b
            else:
                u,v = i*b,(n-i+1)*a
            check(0<u<=v)
            lo = lo*u//v
            hi = (hi*u+v-1)//v
            values.append(lo)
            total += hi
            i += step
            # Outward ratios stay at most one. Once lo reaches zero,
            # all remaining upper weights are at most the current hi.
            if hi==1 or (compact and not lo):
                total += hi*(count-j-1)
                break
        sides.append(values)
    left,right = sides
    first = mode-len(left)
    word = tuple(i*UNIT//total for i in left[::-1]+[W]+right)
    check(0<sum(word)<=UNIT)
    return first,word


def pair(a,b,k):
    # Tail at >= k. Missing mass can be charged entirely to the queried event.
    i,x = a
    j,y = b
    prefix = (0,*accumulate(y))
    ny = len(y)
    low = sum(u*(prefix[-1]-prefix[min(ny,max(0,k-i-j-r))]) for r,u in enumerate(x))
    high = low+UNIT**2-sum(x)*prefix[-1]
    check(0<=low<=high<=UNIT**2)
    return low,high


def tail(n,b,p,d,k):
    check(type(n) is int and type(b) is int and n>=1 and b>0 and type(k) is int)
    check(type(p) is F and type(d) is F and 0<=d<min(p,1-p))
    lo,hi = 0,0
    for j in range(n+1):
        ends = pair(mass(j*b,p+d),mass((n-j)*b,p-d),k)
        w = comb(n,j)
        lo += w*ends[0]
        hi += w*ends[1]
    den = (1<<n)*UNIT**2
    return F(lo,den),F(hi,den)


def below(n,p,k):
    word = mass(n,p)
    return 1-F(pair(word,mass(0,p),k)[0],UNIT**2)


def case(d,k=K):
    false = tail(M-1,B,Q,d,k)
    passed = tail(M-1,B,P,d,k)
    pilot = below(M*8,Q-d,90)+below((M-1)*8,Q-d,84)
    lower = max(F(),false[0]-pilot)
    missed = 1-passed[1]
    return dict(cut=k,delta=str(d),rho_null=str(d*d/(Q*(1-Q))),rho_alt=str(d*d/(P*(1-P))),
                raw_null=list(map(str,false)),raw_power=list(map(str,passed)),pilot_upper=str(pilot),
                false_lower=str(lower),miss_lower=str(missed),
                excludes_all=lower>F(1,1000) and missed>F(1,20))


def result(root):
    seal(root)
    rows = [case(F(i,1000)) for i in range(7)]
    return dict(rows=rows,alternate=case(F(1,250),K+1),accepted=False)


if __name__=="__main__":
    print(json.dumps(result(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
