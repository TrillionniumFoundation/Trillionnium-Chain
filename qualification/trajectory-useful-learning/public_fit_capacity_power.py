"""Exact fixed-panel power for equal positive and negative file effects."""
from fractions import Fraction as F
from math import comb


def decisive_series(a,b,limit):
    """At m decisive files emit (gate threshold, tail numerator at a/b over b**m)."""
    if not (type(limit) is int and limit>0 and type(a) is int and type(b) is int and 0<a<b):
        raise ValueError("interior alternative and positive limit required")
    k = 1
    null = alt = 0
    yield k,alt
    for m in range(limit):
        # At m+1 trials the minimum threshold stays k or increases by exactly one.
        below = comb(m,k-1)
        fixed = 2*null+below
        if 80*fixed<=1<<(m+1):
            null = fixed
            alt = b*alt + below*a**k*(b-a)**(m-k+1)
        else:
            at = comb(m,k)
            null = 2*null-at
            alt = b*alt-(at*a**k*(b-a)**(m-k+1) if at else 0)
            k += 1
        if not (0<=alt<=b**(m+1) and 0<=80*null<=1<<(m+1)):
            raise ArithmeticError("invalid tail")
        yield k,alt


def powers(a,b,rate_denominator,limit):
    """All n in order. Non-tie probability 1/s. Denominator for n is (sb)**n."""
    s = rate_denominator
    if type(s) is not int or s<1:
        raise ValueError("reciprocal rate")
    v = [alt for k,alt in decisive_series(a,b,limit)]
    unit = s*b
    factor = (s-1)*b
    denominator = 1
    for n in range(limit+1):
        value = v[n] if s==1 else v[0]
        yield n,(value if n>=20 else 0),denominator
        if s!=1:
            v = [factor*x+y for x,y in zip(v,v[1:])]
        denominator *= unit


def bracket(x,d):
    return [10**6*x//d,-(-10**6*x//d)]


def first_panels(a,b,s,limit=2048):
    # Six required successes over three partitions and two references.
    # Per-test failure <= 1/30 suffices without independence between comparisons.
    targets = (("single",4,5),("six_sufficient",29,30))
    out = {}
    best = 0
    peak = None
    prior = None
    for n,x,d in powers(a,b,s,limit):
        if n<20:
            continue
        best *= s*b
        for key,num,den in targets:
            if key not in out and x*den>=num*d:
                if best*den>=num*d:
                    raise ArithmeticError("earlier crossing")
                out[key] = dict(files=n,power_ppm=bracket(x,d),previous_power_ppm=prior,
                                earlier_max_ppm=bracket(best,d),earlier_max_at=peak)
            elif key in out and n==out[key]["files"]+1:
                out[key]["next_power_ppm"] = bracket(x,d)
        if len(out)==2 and all("next_power_ppm" in val for val in out.values()):
            return out
        prior = bracket(x,d)
        if x>best:
            peak,best = n,x
    raise ValueError("search exhausted")


def table():
    return [dict(non_tie=str(F(1,s)),conditional_win=str(F(a,b)),**first_panels(a,b,s))
            for a,b in ((3,5),(7,10),(4,5)) for s in (4,2,1)]
