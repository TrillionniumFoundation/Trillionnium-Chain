"""Exact packing simplex for the four possible donor outages."""
from fractions import Fraction as F
from circuit_failover import check, price, reserve


def pivot(rows,objective,basic,free):
    # Each dictionary row is basic[i] = b - A @ free.
    # Objective is current + r @ free. All lists carry the constant at index 0.
    entering=[(x,j) for j,x in enumerate(free,1) if objective[j]>0]
    if not entering:
        return False
    _,j=min(entering)
    _,_,i=min((row[0]/row[j],basic[i],i) for i,row in enumerate(rows) if row[j]>0)
    basis=rows[i]
    divisor=basis[j]
    basis[j]=F(1)
    normalized=[x/divisor for x in basis]
    for k,r in enumerate(rows):
        if k!=i and r[j]:
            a=r[j]
            r[j]=F(0)
            rows[k]=[x-a*y for x,y in zip(r,normalized)]
    rows[i]=normalized
    improve=objective[j]
    objective[j]=F(0)
    objective[0]+=improve*normalized[0]
    for h in range(1,5):
        objective[h]-=improve*normalized[h]
    free[j-1],basic[i]=basic[i],free[j-1]
    return True


def solve(games,budget):
    check(type(budget) is int and 0<=budget<=8)
    # Equal columns of the graph player's action set can share one representative.
    unique={}
    for masks in sorted(games,key=lambda m:(reserve(m),m)):
        if reserve(masks)<=budget:
            unique.setdefault(games[masks][1:],masks)
    labels=list(unique.values())
    rows=[[F(1)]+[F(x+1) for x in v] for v in unique]
    free=list(range(4))
    basic=list(range(4,4+len(rows)))
    obj=[F(0)]+[F(1)]*4
    steps=0
    while pivot(rows,obj,basic,free):
        steps+=1
    z=obj[0]
    check(z>0)
    d=[F(0)]*4
    for ix,row in zip(basic,rows):
        if ix<4:
            d[ix]=row[0]/z
    entries=[dict(masks=list(labels[ix-4]),weight=str(-r/z))
             for ix,r in zip(free,obj[1:]) if ix>=4 and r<0]
    result=dict(policy=entries,donor=list(map(str,d)),value=str(1/z-1),
                pivots=steps,columns=len(rows))
    price(games,budget,result)
    return result
