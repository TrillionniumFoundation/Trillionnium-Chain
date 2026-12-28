"""Independent finite checks. Only local arithmetic and already recorded evidence."""
from fractions import Fraction
from itertools import combinations,product
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from clock_intervals import (Mapping,NS,PPM,bounds,closure,enclose,floor_interval,project,
                             require,within)



def check_graph():
    # All three variables anchored in [0,3]. Enumerate the 64 possible integer triples.
    choices=[(a,b) for a in range(4) for b in range(a,4)]
    links=[(0,0),(0,1),(1,2),(0,None)]
    good=bad=tight=0
    for anchors in product(choices,repeat=3):
        points=list(product(*(range(a,b+1) for a,b in anchors)))
        for first,second in product(links,repeat=2):
            rows=[(0,i,*span) for i,span in enumerate(anchors,1)]+[(1,2,*first),(2,3,*second)]
            actual=[]
            for a,b,c in points:
                if b-a<first[0] or c-b<second[0]:
                    continue
                if first[1] is not None and b-a>first[1] or second[1] is not None and c-b>second[1]:
                    continue
                actual.append((0,a,b,c))
            if not actual:
                try:
                    closure(4,rows)
                except ValueError as e:
                    require(str(e)=="inconsistent timing premises","empty")
                    bad+=1
                    continue
                raise ValueError("expected empty set")
            d=closure(4,rows)
            good+=1
            for i,j in combinations(range(4),2):
                values=[x[j]-x[i] for x in actual]
                require(bounds(d,i,j)==(min(values),max(values)),"exact extreme")
                tight+=1
    return dict(feasible=good,empty=bad,pair_extrema=tight)


def check_m15():
    # Use exact Fraction for any continuous fractional part in [0, 1 second).
    cases=0
    for n,r,b in product((0,10,2**64-2),(PPM,PPM+1,PPM+99999,2*PPM),
                         (0,1,999,NS-1,NS,NS+1,2*NS)):
        lo,up=floor_interval(n,b,r)
        sup=Fraction((n+1)*NS)+Fraction(b*r,PPM)
        require(lo==n*NS and up-1<sup<=up,"strict continuous supremum")
        for delay in (0,Fraction(b,3),b):
            for fraction in (0,Fraction(NS,2),NS-Fraction(1,10)):
                for rate in (0,Fraction(r,2*PPM),Fraction(r,PPM)):
                    t=n*NS+fraction+rate*(b-delay)
                    require(lo<=t<up,"admissible observation")
                    cases+=1
    require(within(10,0,PPM,10,11) and not within(10,1,PPM,10,11),"half-open")
    require(not within(10,0,PPM,11,20),"not yet")
    require(floor_interval(10,1,PPM+1)==(10*NS,11*NS+2),"one ns")
    require(floor_interval(10,NS,2*PPM)==(10*NS,13*NS),"rate units")
    return cases


def check_elapsed():
    total=0
    for lo,hi,error in ((0,PPM,0),(PPM,PPM,1),(PPM-1,PPM+1,1),(900000,1100000,2)):
        model=Mapping(lo,hi,error)
        for first,second in product(range(5),range(5)):
            if first>second:
                continue
            for al,ah,bl,bh in product(range(2),repeat=4):
                early=first-al,first+ah
                late=second-bl,second+bh
                l,u=model.elapsed(early,late)
                for e1,e2 in product(range(-error,error+1),repeat=2):
                    dt=second+e2-first-e1
                    if dt>=0:
                        for rate in [lo,Fraction(hi+lo,2),hi]:
                            require(l<=dt*Fraction(rate,PPM)<=u,"outward rounding")
                            total+=1
    return total


def check_enclose():
    n=0
    for slack in range(7):
        for start,end in combinations(range(7),2):
            bound=9+slack
            e,a=enclose((0,bound),(start,end),(8,9))
            points=[epoch+x for epoch in range(bound+1) if epoch+9<=bound
                    for x in range(start,end+1)]
            require(a==(min(points),max(points)) and e==(0,slack),"event hull")
            n+=1
    return n


def check_domains():
    m=Mapping(PPM,PPM,0)
    events=[("select","old",(30,30),(100,101)),("observe","old",(35,35),None),
            ("reopen","new",(1,1),None)]
    clocks={"old":m,"new":m}
    a=project(events,clocks)
    require(a["first_to_last_ns"]==(5,None) and
            a["cuts"][2]["model_ns"]==(105,None),"new epoch has no upper bound")
    b=project(events[:2]+[("reopen","new",(1,1),(110,112))],clocks)
    require(b["first_to_last_ns"]==(9,12),"independent post-restart reference")
    tie=project([("A","t",(1,1),(10,10)),("B","t",(1,1),None)],{"t":m})
    require(tie["first_to_last_ns"]==(0,0) and
            [r["rank"] for r in tie["cuts"]]==[1,2],"do not merge causal cuts")
    return dict(no_bridge=a,independent_reference=b,ordered_tie=tie)


def run():
    return dict(integer_networks=check_graph(),continuous_m15_trials=check_m15(),
                elapsed_trials=check_elapsed(),enclosures=check_enclose(),bridges=check_domains())


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
