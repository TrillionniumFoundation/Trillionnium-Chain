"""Three optional teaching sources. Counts and budgets only, no settlement path."""
from fractions import Fraction as F
from hashlib import sha1
from itertools import permutations
import json
from pathlib import Path

HERE = Path(__file__).parent
OBJECT = "fe110aa53d5f0562e0e4edb1dccba37675a68193"
REVISION = "836e2b324d506a0c5739468f3639d384ed2a697e"
NAMES = ("claude","gpt","mini","o4")
PANELS = ("airline","retail","mms_issue","mobile_data_issue","service_issue")
BITS = (1,2,4)
PAIR = (3,5,6)
METHODS = ("0/2","2/1")


def need(v):
    if not v:
        raise ValueError("additional evidence")


def load():
    b = (HERE/"order_evidence.json").read_bytes()
    need(sha1(b"blob %d\0"%len(b)+b).hexdigest()==OBJECT)
    obj = json.loads(b)
    need(obj["baseline"]=="all_transition_counts" and obj["external"] is False)
    rows = obj["folds"]
    need(set(rows)=={a+"/"+b for a in PANELS for b in NAMES})
    return rows


def budget(v):
    # Nonnegative shares. Any proper subgroup can decline to supply any additions.
    a = {i:max(0,v[i]) for i in BITS}
    b = {i:max(0,v[7^i]) for i in BITS}
    total = max(F(v[7]),F(sum(a.values())),max(F(a[i]+b[i]) for i in BITS),F(sum(b.values()),2))
    lower = a.copy()
    left = total-sum(a.values())
    for i in BITS:
        more = min(left,total-b[i]-lower[i])
        need(more>=0)
        lower[i] += more
        left -= more
    need(left==0 and sum(lower.values())==total)
    need(all(sum(lower[i] for i in BITS if i&m)>=max(0,v[m]) for m in range(8)))
    return total-v[7],[str(lower[i]) for i in BITS]


def game(events,keys):
    hits = [sum((z>>m)&1 for z in events) for m in range(8)]
    v = [x-hits[0] for x in hits]
    differences = []
    for m in range(7):
        for b in BITS:
            if not m&b:
                win = sum((z>>m)&1==0 and (z>>(m|b))&1 for z in events)
                lose = sum((z>>m)&1 and (z>>(m|b))&1==0 for z in events)
                need(win-lose==v[m|b]-v[m])
                differences.append([m,b,win,lose])
    order = {b:0 for b in BITS}
    for pi in permutations(BITS):
        m = 0
        for b in pi:
            order[b] += v[m|b]-v[m]
            m |= b
    need(sum(order.values())==6*v[7])
    sub,shares = budget(v)
    score = sum(keys)
    robust = min(v[k] for k in (*PAIR,7))
    def threshold(value):
        return str(F(value,score)) if score and value>=0 else None
    return dict(n=len(events),hits=hits,net=v[7],worst=robust,oracle=max(v),keys=keys,
                changes=differences,shapley_sixths=list(order.values()),subsidy=str(sub),shares=shares,
                price=threshold(v[7]),robust_price=threshold(robust),
                changed=[sum(z&1==0 and z>=128 for z in events),sum(z&1 and z<128 for z in events)])


def analyze(rows,method):
    by_fold = {}
    by_owner = {name:[0,0,0] for name in NAMES}
    for key,d in rows.items():
        h = key.split("/")[1]
        owners = [x for x in NAMES if x!=h]
        need(d["owners"]==owners)
        payload = {k:bytes.fromhex(d["success"][k]) for k in METHODS}
        need([n&1 for n in payload["0/2"]]==[n&1 for n in payload["2/1"]])
        keys = d["keys"][method]
        need(len(keys)==3 and all(type(x)==int and x>=0 for x in keys))
        g = game(payload[method],keys)
        by_fold[key] = g
        for name,i,x in zip(owners,BITS,g["shapley_sixths"],strict=True):
            by_owner[name][0] += x
            by_owner[name][1] += g["hits"][7]-g["hits"][7^i]
            by_owner[name][2] += int(x<0)
    # The games have different owners. Never add local bit labels across folds as identities.
    total = summarize(list(by_fold.values()))
    domain = {a:summarize([g for k,g in by_fold.items() if k.split("/")[0]==a]) for a in PANELS}
    need(sum(v[0] for v in by_owner.values())==total["net"]*6)
    survival = {k:total["net"]-x[1] for k,x in by_owner.items()}
    return dict(folds=by_fold,owner=by_owner,total=total,panels=domain,one_owner_exit=survival)


def summarize(groups):
    out = {k:sum(g[k] for g in groups) for k in ("n","net","worst","oracle")}
    for k in ("net","worst"):
        out[k+"_sign"] = [sum((g[k]>0)-(g[k]<0)==s for g in groups if g["n"]) for s in (1,0,-1)]
    all_changes = [r for g in groups for r in g["changes"]]
    out["changes"] = [len(all_changes),sum(r[2]>r[3] for r in all_changes),
                      sum(r[2]<r[3] for r in all_changes),sum(bool(r[3]) for r in all_changes)]
    out["changed"] = list(map(sum,zip(*(g["changed"] for g in groups))))
    out["keys"] = sum(sum(g["keys"]) for g in groups)
    out["subsidy"] = str(sum(F(g["subsidy"]) for g in groups))
    out["without_subsidy"] = sum(not F(g["subsidy"]) for g in groups if g["n"])
    out["select_positive"] = sum(max(0,g["net"]) for g in groups)
    out["price"] = str(F(out["net"],out["keys"])) if out["keys"] and out["net"]>=0 else None
    return out


def report():
    rows = load()
    return dict(methods={k:analyze(rows,k) for k in METHODS},eligible=False,paid=False,
                source=REVISION,blob=OBJECT)


if __name__=="__main__":
    print(json.dumps(report(),sort_keys=True,separators=(",",":")))
