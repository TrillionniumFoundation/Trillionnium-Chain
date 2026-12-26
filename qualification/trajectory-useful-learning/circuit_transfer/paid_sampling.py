"""Design calculations for a sealed batch of omitted optional calls. No random draw here."""
from fractions import Fraction as Q
from math import comb

from growth_audit import require


def cdf(n,m,k,x):
    require(all(type(v) is int for v in (n,m,k,x)) and 0<=m<=n and 0<=k<=n and x>=-1,
            "population")
    if x>=min(m,k):
        return Q(1)
    bottom=max(0,k-n+m)
    return Q(sum(comb(m,i)*comb(n-m,k-i) for i in range(bottom,x+1)),comb(n,k))


def null_count(n,k):
    # Saving 1/5 on each of n omitted calls, paying the same to audit k.
    require(type(n) is int and type(k) is int and 0<=k<=n,"sample")
    return (n-k+4)//5


def frontier(n,k,alpha):
    require(type(alpha) is Q and 0<alpha<1,"tail level")
    m=null_count(n,k)
    a,b=-1,min(m,k)
    while b>a+1:
        t=(a+b)//2
        if cdf(n,m,k,t)<=alpha:
            a=t
        else:
            b=t
    require(cdf(n,m,k,a)<=alpha<cdf(n,m,k,a+1),"maximal count")
    return a


def design(n,lost,denominator):
    require(type(denominator) is int and denominator>1 and type(lost) is int and 0<=lost<=n,"design")
    alpha=Q(1,denominator)
    best=None
    earliest=None
    highest=Q(-1)
    for k in range(n+1):
        m=null_count(n,k)
        if cdf(n,m,k,0)>alpha:
            continue
        if earliest is None:
            earliest=k
        # Once only nonpositive margins are possible, a rejection is type-I error.
        if m<=lost:
            continue
        x=frontier(n,k,alpha)
        power=cdf(n,lost,k,x)
        if power>highest:
            best=dict(draws=k,maximum_misses=x,null_starts=m,
                      margin=Q(n-k,5)-lost,power=float(power),size=float(cdf(n,m,k,x)))
            highest=power
    return dict(denominator=denominator,first_even_if_clean=earliest,best_positive=best)


def budget(row):
    n=row["n"]*2-row["calls"]
    lost=row["n"]-row["ok"]
    require(n==row["opportunities"]-row["feedback"] and lost==row["improvable"]-row["served_hits"]
            and 0<=lost<=n,"omitted calls")
    return dict(omitted=n,misses=lost,before_checking=Q(n,5)-lost,
                optimistic_costless_minimum=(4*n)//5+1 if n else None,
                trials=[design(n,lost,a) for a in (100,1600)])
