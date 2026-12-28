"""Check information lower bounds by subset recursion, without using the partition search."""
from functools import cache
from itertools import combinations
from math import inf
import json
from pathlib import Path

from available_check import ROOT,integer,original,verify as verify_prior
from sunk_check import catalog_cached,check_panel,graph,internal,need

HERE=Path(__file__).resolve().parent
STATES=range(16)
FULL=127


@cache
def family(mask):
    return [j for j in range(7) if mask>>j&1]


def table(data,prior,e):
    panels=list(data.values())
    w=[internal(p,e) for p in panels]
    r,=[t for t in prior["records"] if t["mode"]=="useful" and
        t["cost"]==e and t["denominator"]==1]
    outputs={(k,d):tuple(x) for d,k,x in r["pay"]}
    legal={}
    for d in STATES:
        for g,links in catalog_cached.items():
            if not all(seller&d for _,seller in links):
                continue
            values=[check_panel(p,g,d,e) for p in panels]
            regrets=[t[d][15]-a for t,a in zip(w,values,strict=True)]
            payout=[outputs[k,d] for k in data]
            need(all(0<=r and v+r==sum(x) for v,r,x in zip(values,regrets,payout,strict=True)))
            legal[d,g]=(values,regrets,payout)
    return legal


def verify_network(legal,d,mask,g,restricted):
    v,l,x=legal[d,g]
    assigned={}
    bad=0
    for j in family(mask):
        if assigned.setdefault(v[j],x[j])!=x[j]:
            bad+=1
    need(not restricted or bad==0)
    return max(l[j] for j in family(mask)),bad


def lower(legal,restricted):
    bound=[[inf]*128 for d in STATES]
    for (d,g),(v,r,pay) in legal.items():
        ambiguity=[(1<<j)+(1<<k) for j,k in combinations(range(7),2)
                   if v[j]==v[k] and pay[j]!=pay[k]]
        for mask in range(1,128):
            if restricted and any(mask&pair==pair for pair in ambiguity):
                continue
            bound[d][mask]=min(bound[d][mask],max(r[j] for j in family(mask)))
    def all_costs(t):
        @cache
        def f(mask,m):
            if m==1:
                return t[mask]
            if m>mask.bit_count():
                return inf
            # Cut the class containing the least set bit. Visit all subsets
            # of the remaining bits, with exactly m-1 classes still to cover.
            low=mask&-mask
            rem=mask^low
            subset=rem
            result=inf
            while subset:
                result=min(result,max(t[mask^subset],f(subset,m-1)))
                subset=(subset-1)&rem
            return result
        return [f(FULL,m) for m in range(1,8)]
    fixed=all_costs([max(x[i] for x in bound) for i in range(128)])
    adaptive=[all_costs(x) for x in bound]
    return fixed,adaptive


def canonical(groups,m):
    need(type(groups) is list and len(groups)==m)
    mask=0
    for g in groups:
        need(integer(g) and 1<=g<=FULL and not mask&g)
        need(g&-(g)==((FULL^mask)&-(FULL^mask)))
        mask|=g
    need(mask==FULL)


def verify_row(row,legal,m,restricted,fixed,adaptive):
    def exact(a,b):
        need((b==inf and a is None) or (integer(a) and a==b))
    need(set(row)=={"messages","partitions","static","late_conflicts","groups","adaptive",
                    "by_state","adaptive_groups","graphs","adaptive_graphs"})
    exact(row["messages"],m)
    exact(row["partitions"],[1,63,301,350,140,21,1][m-1])
    exact(row["static"],fixed)
    exact(row["adaptive"],max(adaptive))
    need(len(row["by_state"])==16)
    for a,b in zip(row["by_state"],adaptive,strict=True):
        exact(a,b)
    checked=0
    for mode,gm,pm in (("static","groups","graphs"),("adaptive","adaptive_groups","adaptive_graphs")):
        if row[mode] is None:
            need(row[gm] is None and row[pm] is None)
            if mode=="static":
                exact(row["late_conflicts"],0)
            continue
        if mode=="adaptive":
            need(len(row[gm])==16)
        need(len(row[pm])==16)
        actual=[]
        conflicts=0
        for d in STATES:
            group=row[gm] if mode=="static" else row[gm][d]
            canonical(group,m)
            plans=row[pm][d]
            need(len(plans)==m)
            costs=[]
            for mask,raw in zip(group,plans,strict=True):
                g=graph(raw)
                need((d,g) in legal)
                loss,bad=verify_network(legal,d,mask,g,restricted)
                conflicts+=bad
                costs.append(loss)
                checked+=len(family(mask))
            if mode=="adaptive":
                exact(max(costs),adaptive[d])
            actual.append(max(costs))
        if mode=="static":
            exact(row["late_conflicts"],conflicts)
        exact(max(actual),row[mode])
    return checked


def check(doc):
    data=original()
    prior=json.loads((ROOT/"available_offer.json").read_bytes())
    deviations=verify_prior(prior,data)
    need(set(doc)=={"order","frontiers","total_only"} and doc["order"]==list(data))
    count=0
    for e in (0,1):
        legal=table(data,prior,e)
        for name in ("frontiers","total_only"):
            restricted=name=="total_only"
            fixed,adaptive=lower(legal,restricted)
            need(len(doc[name])==2 and len(doc[name][e])==7)
            for j,x in enumerate(doc[name][e]):
                count+=verify_row(x,legal,j+1,restricted,fixed[j],[y[j] for y in adaptive])
    return dict(states=count,prior_deviations=sum(deviations))


if __name__=="__main__":
    print(check(json.loads((HERE/"information_offer.json").read_bytes())))
