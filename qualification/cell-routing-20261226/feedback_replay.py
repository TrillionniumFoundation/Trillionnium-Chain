"""Produce deterministic contingent policies, execute every certified root.

A rule sees label, fee, offered suppliers, previous replies and a final total.
No unseen task identity is used by the reader or the scorer for choosing moves.
"""
from bisect import bisect_left
from collections import Counter
from functools import cache
from hashlib import sha256
from itertools import combinations
import json

from feedback import setup
from label_check import catalog
from payout_check import ALL,BITS,PANELS,get,need
from sequential_label import net,members
from sequential_check import price,possible
from task_label import GROUPS


def wire(v):
    return json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def observe(v,points):
    need(type(v) is int and 0<v<=24)
    return bisect_left(points,v)


def build(f,d,policy):
    _,pay,total,menu,_ = setup(f)
    winners = [[o.g for o in menu[d] if o.scores[j]==total[d][j]
                and all(b==m or net(j,i,m,f)>0 for i,(b,m) in
                        enumerate(zip(BITS,o.g,strict=True)))] for j in PANELS]

    @cache
    def orders(j,g):
        return {(i,m) for w in winners[j]
                if all(a==b or a==m for a,b,m in zip(g,BITS,w,strict=True))
                for i,m in enumerate(w) if g[i]!=m}

    @cache
    def go(mask,g=BITS):
        tasks = members(mask)
        book = {}
        if all(g in winners[t] and book.setdefault(total[d][t],pay[d][t])==pay[d][t]
               for t in tasks):
            return dict(pay=sorted(book.items()))
        moves = set.intersection(*(orders(t,g) for t in tasks))
        for i,m in sorted(moves):
            nxt = g[:i]+(m,)+g[i+1:]
            values = {t:net(t,i,m,f) for t in tasks}
            if isinstance(policy,int):
                keys = sorted(set(values.values()))[:-1]
                plans = (c for n in range(min(len(keys)+1,policy)) for c in combinations(keys,n))
            else:
                plans = [policy]
            for cuts in plans:
                child = {}
                for t,value in values.items():
                    level = observe(value,cuts)
                    child[level] = child.get(level,0)|(1<<t)
                paths = [[level,go(sub,nxt)] for level,sub in sorted(child.items())]
                if all(node is not None for _,node in paths):
                    return dict(buy=[i,m],cuts=cuts,branches=paths)
        return None

    table = {m:t for m in range(1,128) if (t:=go(m)) is not None}
    go.cache_clear()
    orders.cache_clear()
    return table


def request(tree,supply,signals,final=None):
    """Read a previously verified rule without consulting score tables."""
    need(type(supply) is int and 0<=supply<=15)
    offered,used = supply,0
    cursor = iter(signals)
    empty = object()
    while "buy" in tree:
        i,bundle = tree["buy"]
        own = 1<<i
        sellers = bundle^own
        need(not (used&own) and bundle&own and 0<sellers.bit_count()<=2
             and not sellers&~offered)
        level = next(cursor,empty)
        if level is empty:
            need(final is None)
            return i,sellers,tuple(tree["cuts"])
        need(type(level) is int and 0<=level<=len(tree["cuts"]))
        choices = [t for n,t in tree["branches"] if n==level]
        need(len(choices)==1)
        used |= own
        offered ^= sellers
        tree = choices[0]
    need(next(cursor,empty) is empty)
    if final is None:
        return None
    need(type(final) is int and final>=0)
    entries = [tuple(p) for k,p in tree["pay"] if k==final]
    need(len(entries)==1 and sum(entries[0])==final)
    return entries[0]


def execute(t,f,d,tree,rule):
    graphs,w,x,tables = catalog(f-1)
    g = BITS
    replies,paid,amounts = [],0,[]
    while True:
        action = request(tree,d,replies)
        if action is None:
            break
        i,sellers,cuts = action
        need(cuts==tuple(sorted(set(cuts))) and all(1<=c<24 for c in cuts))
        need(len(cuts)<rule if isinstance(rule,int) else cuts==rule)
        m = sellers|BITS[i]
        charge = price(tables[t],i,m,f)
        need(charge>0)
        g = g[:i]+(m,)+g[i+1:]
        need(g in graphs[d])
        paid += charge
        reply = sum(charge>c for c in cuts)
        amounts.append([i,m,charge,reply])
        replies.append(reply)
    need(paid==graphs[d][g][0][t]==w[d][t][15])
    outcome = request(tree,d,replies,paid)
    need(outcome==x[d][t])
    return amounts,paid,outcome


def replay(fees,scope,item,labels,adaptive,bank):
    policy = item["dynamic"] if adaptive else tuple(item["thresholds"])
    supplies = [15] if scope=="full" else ALL
    log = sha256()
    totals = {f:[0,0,0] for f in fees}
    units = []
    ordinal = []
    for d in supplies:
        view = {}
        for f in fees:
            key = f,d,policy
            if key not in bank:
                bank[key] = build(*key)
            view[f] = bank[key]
        feasible = set.intersection(*(set(t) for t in view.values()))
        if scope=="all_masks":
            need(feasible==set.intersection(*(possible(f,"net",d) for f in fees)))
            chosen = sorted(feasible)
        else:
            chosen = next(p for p in GROUPS if set(p)<=feasible)
            need(len(chosen)<=max(labels) if scope=="worst" else len(chosen)==labels[d])
        units.append(len(chosen))
        for mask in chosen:
            for f in fees:
                tree = view[f][mask]
                log.update(wire([d,mask,f,tree])+b"\n")
                for task in members(mask):
                    calls,value,payout = execute(task,f,d,tree,policy)
                    log.update(wire([task,calls,value,payout])+b"\n")
                    stats = totals[f]
                    stats[0] += 1
                    stats[1] += len(calls)
                    stats[2] += value
                    if scope!="all_masks":
                        ordinal.append([d,mask,f,task])
    if scope!="all_masks":
        need(len(ordinal)==len(fees)*len(supplies)*7)
        if scope!="full":
            need(all(row[2]==(1651 if f==1 else 1432) for f,row in totals.items()))
    return dict(adaptive=adaptive,scope=scope,fees=fees,counts=units,
                paths_orders_value=totals,transcript=log.hexdigest())


def single_error():
    """Offline deviation of exactly one report in the common-cut witness."""
    summary = Counter()
    sample = None
    for d in ALL:
        menus = {f:build(f,d,(7,)) for f in (1,2)}
        joint = menus[1].keys()&menus[2].keys()
        groups = next(p for p in GROUPS if set(p)<=joint)
        need(len(groups)<=5)
        for f in (1,2):
            _,_,_,tables = catalog(f-1)
            for m in groups:
                tree = menus[f][m]
                for t in members(m):
                    orders,value,credit = execute(t,f,d,tree,(7,))
                    for where in range(len(orders)):
                        replies = [r[3] for r in orders[:where+1]]
                        replies[-1] ^= 1
                        paid = sum(row[2] for row in orders[:where+1])
                        extra = []
                        rejected = False
                        while True:
                            try:
                                move = request(tree,d,replies)
                            except ValueError:
                                rejected = True
                                break
                            if move is None:
                                break
                            i,sellers,cuts = move
                            actual = price(tables[t],i,sellers|BITS[i],f)
                            extra.append([i,sellers,actual])
                            paid += actual
                            if actual<=0:
                                break
                            replies.append(int(actual>7))
                        if extra and extra[-1][-1]<=0:
                            kind = "nonpositive_sale"
                        elif rejected:
                            kind = "rejected_later" if extra else "rejected_before_next"
                        else:
                            try:
                                final = request(tree,d,replies,paid)
                            except ValueError:
                                kind = "bad_final_total"
                            else:
                                kind = "same" if final==credit and paid==value else "wrong_close"
                        summary[kind] += 1
                        if kind=="nonpositive_sale" and sample is None:
                            sample = dict(fee=f,supply=d,task=t,group=m,orders=orders,
                                          changed=where,following=extra)
    return dict(cut=7,attempts=sum(summary.values()),counts=summary,example=sample)


def run(data):
    bank = {}
    out = []
    for row in data["results"]:
        for scope in ("full","per_supply","worst","all_masks"):
            for dynamic in (False,True):
                out.append(replay(row["fees"],scope,row[scope],row["labels"],dynamic,bank))
    return dict(active=False,settlement=False,results=out,error=single_error())


if __name__=="__main__":
    print(wire(run(get("feedback.json"))).decode())
