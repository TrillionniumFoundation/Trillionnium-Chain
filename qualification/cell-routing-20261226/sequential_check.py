"""Independent bottom-up audit of each label count and executable tree."""
from functools import cache
from itertools import combinations, product
import json

from payout_check import ALL,BITS,PANELS,get,need
from label_check import catalog,verify_body

MASKS = range(1,128)
IDS = {s:[j for j in PANELS if s>>j & 1] for s in MASKS}


def price(table,i,m,f):
    return table[i][str(m)] - f*(m.bit_count()-1)


def signal(p,obs):
    return p if obs=="net" else (p>0)-(p<0)


@cache
def possible(f,obs,d):
    menus,w,x,tables = catalog(f-1)
    masks = {}
    for g in sorted(menus[d],key=lambda row:-sum(m.bit_count() for m in row)):
        valid = set()
        z = menus[d][g][0]
        ready = [j for j in PANELS if z[j]==w[d][j][15]]
        for m in MASKS:
            if all(j in ready for j in IDS[m]):
                book = {}
                if all(book.setdefault(z[j],x[d][j])==x[d][j] for j in IDS[m]):
                    valid.add(m)
        used = sum(a^b for a,b in zip(BITS,g,strict=True))
        for i,b in enumerate(BITS):
            if g[i]!=b:
                continue
            for supply in range(1,16):
                if supply.bit_count()>2 or supply&(used|b|~d):
                    continue
                q = list(g)
                q[i] |= supply
                child = masks[tuple(q)]
                seen = {}
                for j,k in enumerate(tables):
                    v = price(k,i,q[i],f)
                    if v>0:
                        key = signal(v,obs)
                        seen[key] = seen.get(key,0) | (1<<j)
                # Any union of one feasible subset per disjoint signal class
                # is feasible here. In particular no action with a nonpositive
                # buyer net can ever introduce that task into the union.
                family = {0}
                for subset in seen.values():
                    add = [m for m in child if m & subset == m]
                    family |= {a|b for a in family for b in add}
                valid.update(family-{0})
        masks[g] = valid
    return masks[BITS]


def clique(allowed):
    for n in range(7,0,-1):
        for chosen in combinations(PANELS,n):
            if all((1<<i | 1<<j) not in allowed for i,j in combinations(chosen,2)):
                return list(chosen)


def accept(permit,obs,f,d,tree):
    menus,w,x,tables = catalog(f-1)
    counts = [0]*5
    calls = val = branches = 0

    def walk(g,mask,node):
        nonlocal calls,val,branches
        need(type(node) is dict and mask in IDS and g in menus[d])
        if set(node)=={"pay"}:
            book = {}
            for j in IDS[mask]:
                z = menus[d][g][0][j]
                need(z==w[d][j][15] and book.setdefault(z,x[d][j])==x[d][j])
                counts[sum(m!=b for m,b in zip(g,BITS,strict=True))] += 1
                val += z
            for k,amounts in node["pay"]:
                need(type(k) is int and type(amounts) is list and
                     all(type(v) is int for v in amounts))
            need(sorted(book.items())==[(k,tuple(p)) for k,p in node["pay"]])
            return
        need(set(node)=={"buy","next"})
        i,m = node["buy"]
        need(type(i) is int and 0<=i<4 and type(m) is int and
             m!=BITS[i] and g[i]==BITS[i] and m&BITS[i])
        after = g[:i]+(m,)+g[i+1:]
        need(after in menus[d])
        by_signal = {}
        for j in IDS[mask]:
            v = price(tables[j],i,m,f)
            need(v>0)
            calls += 1
            s = signal(v,obs)
            by_signal[s] = by_signal.get(s,0) | (1<<j)
        need(all(type(o) is int for o,k in node["next"]))
        need([o for o,k in node["next"]]==sorted(by_signal))
        branches += int(len(by_signal)>1)
        for o,k in node["next"]:
            walk(after,by_signal[o],k)

    walk(BITS,permit,tree)
    return counts,calls,val,branches


def verify(row,f):
    obs = row["observation"]
    idx = row["fees"].index(f)
    totals = [0]*5
    trades = actual = branches = 0
    for d,s,plan in zip(ALL,row["groups"],row["rules"][idx],strict=True):
        for mask,tree in zip(s,plan,strict=True):
            counts,n,z,b = accept(mask,obs,f,d,tree)
            totals = [x+y for x,y in zip(totals,counts,strict=True)]
            trades += n
            actual += z
            branches += b
    need(sum(totals)==112 and actual==(1651 if f==1 else 1432))
    return dict(fee=f,net=actual,depth_counts=totals,transactions=trades,
                splitting_nodes=branches,credits=448,coalitions=1680,withdrawals=2583)


def expand(data):
    pool = data["pool"]
    used = set()
    def resolve(i):
        need(type(i) is int and 0<=i<len(pool))
        used.add(i)
        return pool[i]
    records = [dict(row,rules=[[[resolve(t) for t in g] for g in plans]
                               for plans in row["rules"]]) for row in data["records"]]
    need(len(used)==len(pool))
    return records


def audit(data):
    need(data["active"] is False and data["original_payments"] is True and
         type(data["version"]) is int and data["version"]==1)
    need(data["order"]==list(get("sunk_offer.json")["gross"]))
    records = []
    for (fees,obs,adaptive),r in zip(product(((1,),(2,),(1,2)),("sign","net"),(False,True)),
                                      expand(data),strict=True):
        need(tuple(r["fees"])==fees and all(type(i) is int for i in r["fees"]))
        need(r["adaptive"] is adaptive and r["observation"]==obs and len(r["rules"])==len(fees))
        allowed = [set.intersection(*(possible(f,obs,d) for f in fees)) for d in ALL]
        verify_body(allowed,adaptive,r["partition_counts"],r["groups"])
        values = list(map(len,r["groups"]))
        need(type(r["labels"]) is int and max(values)==r["labels"])
        can = allowed if adaptive else [set.intersection(*allowed)]*16
        example = values.index(max(values))
        records.append(dict(observation=obs,adaptive=adaptive,fees=list(fees),counts=values,
                            worst=max(values),first_worst=example if adaptive else None,
                            incompatible=clique(can[example]),full=clique(can[15]),
                            cases=[verify(r,f) for f in fees]))
    return dict(records=records,active=False)


if __name__=="__main__":
    print(json.dumps(audit(get("sequential_trees.json")),sort_keys=True,separators=(",",":")))
