"""Compile irrevocable decisions from strict welfare maximizers, then emit trees."""
from functools import cache
import json
from itertools import product

from payout_floor import BITS, STATES, need, prepare, pinned
from task_label import GROUPS

PANELS = tuple(pinned("sunk_offer.json")["gross"].values())
FEES = ((1,), (2,), (1,2))


@cache
def members(mask):
    return tuple(j for j in range(7) if mask >> j & 1)


def net(j,i,m,fee):
    return PANELS[j][i][str(m)] - fee*(m^BITS[i]).bit_count()


@cache
def trees(fee,observe):
    _,target,value,options,_ = prepare(fee-1)
    need(observe in ("net","sign"))
    bank = []
    for d in STATES:
        winners = []
        for j in range(7):
            w = [op.g for op in options[d] if op.scores[j]==value[d][j] and
                 all(m==BITS[i] or net(j,i,m,fee)>0 for i,m in enumerate(op.g))]
            need(w)
            winners.append(w)

        @cache
        def next_orders(j,prefix):
            remaining = set()
            for g in winners[j]:
                if all(a==b or a==c for a,b,c in zip(prefix,BITS,g,strict=True)):
                    for i,m in enumerate(g):
                        if m!=prefix[i]:
                            remaining.add((i,m))
            return remaining

        @cache
        def policy(mask,prefix):
            ids = members(mask)
            payments = {}
            if all(prefix in winners[j] for j in ids):
                if all(payments.setdefault(value[d][j],target[d][j])==target[d][j] for j in ids):
                    return {"pay":sorted(payments.items())}
            common = set.intersection(*(next_orders(j,prefix) for j in ids))
            for i,m in sorted(common):
                paths = {}
                for j in ids:
                    amount = net(j,i,m,fee)
                    need(amount>0 and prefix[i]==BITS[i])
                    seen = amount if observe=="net" else 1
                    paths[seen] = paths.get(seen,0) | (1<<j)
                current = prefix[:i]+(m,)+prefix[i+1:]
                children = [[o,policy(sub,current)] for o,sub in sorted(paths.items())]
                if all(t is not None for _,t in children):
                    return {"buy":[i,m],"next":children}
            return None

        out = {}
        for mask in range(1,128):
            tree = policy(mask,BITS)
            if tree is not None:
                out[mask] = tree
        bank.append(out)
        next_orders.cache_clear()
        policy.cache_clear()
    return bank


def compile_plans(fees,observation,adaptive):
    accepted = [set.intersection(*(set(trees(f,observation)[d]) for f in fees)) for d in STATES]

    def best(menu):
        valid = [p for p in GROUPS if set(p)<=menu]
        need(valid)
        return [valid[0],[sum(len(p)==n for p in valid) for n in range(1,8)]]

    picks = [best(row) for row in accepted] if adaptive else [best(set.intersection(*accepted))]*16
    rules = [[[trees(f,observation)[d][m] for m in row[0]] for d,row in enumerate(picks)]
             for f in fees]
    return dict(fees=fees,observation=observation,adaptive=adaptive,
                labels=max(len(m[0]) for m in picks),groups=[m[0] for m in picks],
                partition_counts=[m[1] for m in picks],rules=rules)


def run():
    records = [compile_plans(*args) for args in product(FEES,("sign","net"),(False,True))]
    # Reuse identical roots across supply states and information regimes.
    pool = []
    index = {}
    def intern(rule):
        key = json.dumps(rule,sort_keys=True)
        if key not in index:
            index[key] = len(pool)
            pool.append(rule)
        return index[key]
    for row in records:
        row["rules"] = [[[intern(t) for t in group] for group in policy]
                        for policy in row["rules"]]
    return dict(version=1,active=False,original_payments=True,pool=pool,
                order=list(pinned("sunk_offer.json")["gross"]),records=records)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
