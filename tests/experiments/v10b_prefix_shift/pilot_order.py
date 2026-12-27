"""Exact finite order diagnostic based on file counts and stored outcomes."""
import math
from fractions import Fraction as F
from itertools import product

from fit_prefix import distance,check


def guard(files,center,limit,pilot):
    first=files[:pilot]
    observed=[sum(r[0]==j for r in first) for j in range(len(center))]
    d=distance(observed,center)
    return observed,d,len(first)==pilot and d<=limit


def apply(files,center,limit,pilot):
    counts,d,go=guard(files,center,limit,pilot)
    n=len(files)
    all_counts,all_d,all_go=guard(files,center,limit,n)
    result=[]
    for j in (3,4,5):
        base=[row[j] for row in files]
        run=[row[2] for row in files]
        delta=[a-b for a,b in zip(run,base,strict=True)]
        suffix=delta[pilot:] if go else []
        locked=sum(base)/n
        active=locked+sum(suffix,F())/n
        buffered=sum(run)/n if go else locked
        entire=sum(run)/n if all_go else locked
        result.append(dict(fallback=locked,stream=active,buffered=buffered,whole=entire,
                           wins=sum(v>0 for v in suffix),losses=sum(v<0 for v in suffix)))
    waiting=sum(row[1] for row in files[:pilot-1]) if n>=pilot else sum(row[1] for row in files)
    return dict(counts=counts,distance=d,enabled=go,whole_counts=all_counts,whole_d=all_d,
                whole_enabled=all_go,actual=result,waiting=waiting,payload=257*waiting,
                cumulative_wait_intervals=waiting*(waiting+1)//2)


def permutations(files,center,limit,pilot):
    n=len(files)
    enough=n>=pilot
    pilot=min(n,pilot)
    bins=[[r for r in files if r[0]==i] for i in range(len(center))]
    total=list(map(len,bins))
    candidates=math.comb(n,pilot)
    direct=[sum(row[j] for row in files) for j in (3,4,5)]
    gaps=[[sorted(row[2]-row[j] for row in cell) for cell in bins] for j in (3,4,5)]
    full=sum(row[2] for row in files)/n
    enabled=used=cases=0
    lower=[None]*3
    upper=[None]*3
    mean=[F()]*3
    for chosen in product(*(range(v+1) for v in total)):
        if sum(chosen)!=pilot:
            continue
        ways=math.prod(math.comb(v,a) for v,a in zip(total,chosen,strict=True))
        go=enough and distance(chosen,center)<=limit
        enabled+=ways*go
        used+=ways
        cases+=1
        for j,baseline in enumerate(direct):
            lo=hi=avg=baseline
            if go:
                for cell,a in zip(gaps[j],chosen,strict=True):
                    if cell:
                        kept=len(cell)-a
                        lo+=sum(cell[:kept])
                        hi+=sum(cell[a:])
                        avg+=sum(cell)*kept/len(cell)
            lower[j]=lo if lower[j] is None else min(lower[j],lo)
            upper[j]=hi if upper[j] is None else max(upper[j],hi)
            mean[j]+=ways*avg
    check(used==candidates,"all possible pilot sets")
    bounds=[]
    for j,v in enumerate(direct):
        bounds.append(dict(minimum=lower[j]/n,maximum=upper[j]/n,mean=mean[j]/(candidates*n),
                           buffered_mean=(enabled*full+(used-enabled)*v/n)/used))
    return dict(tables=cases,sets=used,enabled=enabled,bounds=bounds)


def completion(prefix,center,pilot):
    """Exact TV range at fixed cohort size over every nonnegative completion."""
    mass=sum(center)
    remaining=pilot-sum(prefix)
    check(remaining>=0 and pilot>0 and len(prefix)==len(center),"pilot capacity")
    values={0:(0,0)}
    for k,h in zip(prefix,center,strict=True):
        new={}
        for a,(lo,hi) in values.items():
            for b in range(remaining-a+1):
                d=abs((k+b)*mass-pilot*h)
                z=a+b
                left,right=new.get(z,(lo+d,hi+d))
                new[z]=(min(left,lo+d),max(right,hi+d))
        values=new
    return [F(v,2*mass*pilot) for v in values[remaining]]


def decisive(files,center,limit,pilot):
    observed=[0]*len(center)
    if len(files)<pilot:
        return None
    for j,entry in enumerate(files[:pilot],1):
        observed[entry[0]]+=1
        lo,hi=completion(observed,center,pilot)
        if lo>limit or hi<=limit:
            return dict(first=j,enabled=hi<=limit,minimum=lo,maximum=hi,
                        waiting=sum(f[1] for f in files[:j-1]))
    raise ValueError("complete pilot unresolved")
