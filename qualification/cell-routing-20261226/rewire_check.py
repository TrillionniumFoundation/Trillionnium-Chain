"""A buyer-side proof by affordability thresholds, including counterexamples one unit below."""
from fractions import Fraction
from itertools import product
import json

from payout_check import BITS, ALL, PANELS, bounds, get, need, subtotal

CAPS=range(5)
PINS={"available_offer.json":"f986099e70da814cd80cb8e420f2a77bf1750ceed34df7175ea1ebb973935ede",
      "sunk_offer.json":"6a0ca997d6ddf40f2107d0c9f82791d71c47b7705225dd3cccf8f5170061d881"}


def edges(g,h):
    # For each buyer subtract shared suppliers from the indicated count.
    return sum((u&~v).bit_count() for u,v in zip(g,h,strict=True))


def good(g,e,t):
    return all(v==b or t[i][str(v)]>(1+e)*(v.bit_count()-1)
               for i,(v,b) in enumerate(zip(g,BITS,strict=True)))


def incentives(e,w,x):
    rights=joint=0
    alpha=Fraction(1,2) if e else Fraction(3,5)
    for d,t in product(ALL,PANELS):
        need(all(type(v) is int and v>=0 for v in x[d][t]))
        for s in range(1,16):
            rights+=1
            old=subtotal(x[d][t],s)
            need(old>=w[d][t][s])
            for b in range(1,16):
                if b&~(s&d):
                    continue
                joint+=1
                loss=w[d][t][15]-w[d^b][t][15]
                need(old-subtotal(x[d^b][t],s)>=alpha*loss>=0)
    return dict(rights=rights,joint=joint)


def choices(f,t,d,menus,w,table,e):
    active=[a for a in ALL if (a|d)==d and (a^d).bit_count()<=f]
    initial=[]
    for g,(scores,_,_) in menus[d].items():
        if scores[t]==w[d][t][15] and good(g,e,table):
            initial.append(g)
    need(initial)
    # (fee needed, new edge count, final tuple) for each initial choice and response.
    paths={}
    for g,a in product(initial,active):
        row=[]
        for h in menus[a]:
            if (a==d and g!=h) or not good(h,e,table):
                continue
            gross=sum(table[i][str(v)] for i,v in enumerate(h))
            union=sum((u|v).bit_count()-1 for u,v in zip(g,h,strict=True))
            used=sum(v.bit_count()-1 for v in h)
            short=w[a][t][15]-gross+union+e*used
            need(short>=edges(g,h)>=sum((m&~b&~a).bit_count() for m,b in zip(g,BITS,strict=True)))
            row.append((short,edges(h,g),h))
        need(row)
        paths[g,a]=row
    return initial,active,paths


def feasible(prepared,r,budget):
    initial,active,paths=prepared
    return [g for g in initial
            if all(any(price<=budget and count<=r for price,count,_ in paths[g,a]) for a in active)]


def audit(row,tables,e):
    menu,w,x=bounds(e)
    pay=incentives(e,w,x)
    lookup=sorted(menu[15])
    checks=upper=blocked=ties=0
    detail=[]
    need(row["e"]==e and len(row["peak"])==len(row["witness"])==5)
    for f in CAPS:
        cases={(t,d):choices(f,t,d,menu,w,tables[t],e) for t,d in product(PANELS,ALL)}
        ties+=sum(len(v[0])>1 for v in cases.values())
        need(len(row["peak"][f])==len(row["witness"][f])==5)
        for r in CAPS:
            cap=row["peak"][f][r]
            need(type(cap) is int and cap>=0)
            if r:
                need(cap<=row["peak"][f][r-1])
            if f:
                need(cap>=row["peak"][f-1][r])
            for z in cases.values():
                chosen=feasible(z,r,cap)
                need(chosen)
                checks+=1
                upper+=len(z[1])
            t,d,j,a,k=row["witness"][f][r]
            need(t in PANELS and d in ALL and 0<=j<240 and 0<=k<240)
            z=cases[t,d]
            need(not feasible(z,r,cap-1))
            g,h=lookup[j],lookup[k]
            need(g in feasible(z,r,cap) and a in z[1])
            need((cap,edges(h,g),h) in z[2][g,a] and edges(h,g)<=r)
            need(all(price>=cap or count>r for price,count,_ in z[2][g,a]))
            blocked+=len(z[0])
            if r in (0,4):
                lost=sum((u&~b&~a).bit_count() for u,b in zip(g,BITS,strict=True))
                discarded=edges(g,h)-lost
                detail.append(dict(f=f,r=r,task=t,declared=d,actual=a,g=g,h=h,cap=cap,
                               withdrawn=lost,other_abandoned=discarded,
                               value_loss=cap-lost-discarded))
        need(row["repairs_to_match"][f]==row["peak"][f].index(row["peak"][f][-1]))
    return dict(**pay,instances=checks,final_states=upper,initial_ties_by_f=ties,
                excluded_initials=blocked,details=detail)


def finer(raw,extra):
    gross=get("sunk_offer.json",PINS["sunk_offer.json"])["gross"]
    summary=[]
    for e in range(2):
        menu,w,x=bounds(e)
        groups=[dict(distribution=[0]*5,miss=0,penalty=0,first=None) for _ in CAPS]
        common=[]
        for t,d in product(PANELS,ALL):
            winners=set(menu[d])
            for f in CAPS:
                z=choices(f,t,d,menu,w,list(gross.values())[t],e)
                all_caps=[]
                joint=set(z[0])
                for r in CAPS:
                    maximum=raw["results"][e]["peak"][f][r]
                    winners.intersection_update(feasible(z,r,maximum))
                    best=next(b for b in range(maximum+1) if feasible(z,r,b))
                    all_caps.append(best)
                    joint.intersection_update(feasible(z,r,best))
                level=all_caps.index(all_caps[-1])
                a=groups[f]
                a["distribution"][level]+=1
                a["penalty"]=max(a["penalty"],all_caps[1]-all_caps[-1])
                a["miss"]+=not bool(joint)
                if level>1 and a["first"] is None:
                    a["first"]=dict(t=t,d=d,f=f,budget=level,cap=all_caps,common=bool(joint))
            if not winners:
                common.append([t,d])
        need(common==extra[e]["common_initial_exceptions"] and e==extra[e]["e"])
        for a,b in zip(groups,extra[e]["supply_specific"],strict=True):
            need(a["distribution"]==b["budget"] and a["penalty"]==b["worst_extra_at_one"])
            need(a["miss"]==b["no_joint_initial"] and a["first"]==b["first"])
        summary.append(dict(common_exceptions=len(common),supply_profiles=112*5))
    return summary


def validate(raw):
    need(raw["inputs"]==PINS and raw["version"]==1 and len(raw["results"])==2)
    need(raw["settlement"] is raw["independent_owners"] is False)
    t=get("sunk_offer.json",PINS["sunk_offer.json"])["gross"]
    need(list(t)==raw["tasks"])
    return [audit(r,list(t.values()),i) for i,r in enumerate(raw["results"])]


if __name__=="__main__":
    raw=get("rewire.json")
    report=dict(primary=validate(raw),extra=finer(raw,get("rewire_specific.json")))
    print(json.dumps(report,sort_keys=True,separators=(",",":")))
