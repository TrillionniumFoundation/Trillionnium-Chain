"""Rebuild the catalog and verify symbols, indistinguishability and both sides of all games."""
from collections import defaultdict
from pathlib import Path
import json
from itertools import combinations

from available_check import ROOT,integer,original,verify
from information_check import table
from signal_check import search,supports
from sunk_check import graph,need

HERE=Path(__file__).resolve().parent
ALL=range(16)
N=range(7)


def groups(v,p):
    options=defaultdict(set)
    for j in N:
        options[v[j]].add(p[j])
    return options


def indistinguishable(legal,report):
    all_edges=0
    impossible=[]
    old=[]
    for d in ALL:
        bucket=[]
        for (s,g),(scores,_,owed) in legal.items():
            if d!=s:
                continue
            conflict=[(j,k) for j,k in combinations(N,2) if scores[j]==scores[k] and owed[j]!=owed[k]]
            bucket.append((g,conflict,owed))
        if all(c for _,c,_ in bucket):
            old.append(d)
        if all(any(sum(x[i])!=sum(x[j]) for i,j in c) for _,c,x in bucket):
            impossible.append(d)
    need(report["no_legacy"]==old and all(integer(v) for v in report["no_legacy"]))
    need([r[0] for r in report["no_total"]]==impossible and bool(impossible))
    for d,cert in report["no_total"]:
        need(integer(d))
        unseen={g for s,g in legal if s==d}
        for raw,(j,k) in cert:
            g=graph(raw)
            need(g in unseen and integer(j) and integer(k) and j<k<7)
            unseen.remove(g)
            scores,_,pay=legal[d,g]
            need(scores[j]==scores[k] and sum(pay[j])!=sum(pay[k]))
            all_edges+=1
        need(not unseen)
    return all_edges


def decode(rows,score,symbol):
    need(type(score) is int and integer(symbol))
    matches=[options for value,options in rows if value==score]
    need(len(matches)==1 and symbol<len(matches[0]))
    return matches[0][symbol]


def check_map(legal,d,plan,decoder,size):
    remaining={graph(g) for support in plan for g,_ in support}
    calls=0
    asked=0
    for raw,rows in decoder:
        g=graph(raw)
        need(g in remaining)
        remaining.remove(g)
        v,_,pay=legal[d,g]
        need([s for s,r in rows]==sorted(set(v)))
        for score,options in rows:
            need(type(score) is int and 1<=len(options)<=size and
                 all(len(a)==4 and all(integer(x) for x in a) for a in options))
            want=sorted({pay[i] for i in N if v[i]==score})
            need(list(map(tuple,options))==want)
            for j in N:
                if v[j]!=score:
                    continue
                label=want.index(pay[j])
                need(tuple(decode(rows,score,label))==pay[j])
                calls+=1
                asked+=len(options)>1
    need(not remaining)
    return calls,asked


def restricted(legal,size):
    retain=[{} for _ in ALL]
    for (d,g),(v,l,p) in legal.items():
        if max(map(len,groups(v,p).values()))<=size:
            retain[d][g]=tuple(l)
    return retain


def audit(report):
    data=original()
    prior=json.loads((ROOT/"available_offer.json").read_bytes())
    witness=json.loads((ROOT/"signal_budget.json").read_bytes())
    deviations=verify(prior,data)
    need(report["order"]==witness["order"]==list(data))
    need(report["error"]==witness["error"]=="1/10")
    need(len(report["costs"])==len(witness["cases"])==2)
    result=[]
    for e,r in enumerate(report["costs"]):
        need(integer(r["cost"]) and e==r["cost"])
        legal=table(data,prior,e)
        failed=indistinguishable(legal,r)
        target=search(supports(legal,None),witness["cases"][e]["search"])
        need(len(r["cases"])==3)
        prev=None
        for n,case in enumerate(r["cases"],2):
            need(integer(case["symbols"]) and case["symbols"]==n)
            t=restricted(legal,n)
            need(all(t) and case["admissible"]==list(map(len,t)))
            optimum=case["optimum"]
            value=search(t,optimum)
            need(value>=target and (prev is None or value<=prev))
            prev=value
            records=optimum["records"]
            counts=[check_map(legal,d,x["plan"],code,n)
                    for d,x,code in zip(ALL,records,case["decoders"],strict=True)]
            result.append(dict(cost=e,symbols=n,value=str(value),peak=max(z["peak"] for z in records),
                               graph_panel=sum(a for a,b in counts),needs_query=sum(b for a,b in counts),
                               blind_witnesses=failed,full_information=value==target))
    return dict(results=result,deviations=sum(deviations),cuts=6*63,states=6*16)


if __name__=="__main__":
    print(json.dumps(audit(json.loads((HERE/"post_audit.json").read_bytes())),sort_keys=True))
