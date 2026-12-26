"""Reprice public proxy outcomes and check peer byte accounting. No transaction interface."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import sys

from replay import avg, check, TEACHERS

STUDY = "3fb2307e0e1417eaf84239be02e0c20edba6b7ed"
INPUT = {
    "attribution":"b0132b6f924cf8de8f01d67a931bf13a9321c1fed7accb6fee3c029e13b5b2f0",
    "peer_first":"d199c1736e9ea31cc31bd4521201daaa2530c79006263c25b48017e4fdc6e195",
    "peer_second":"df9adf423e361da935eaa01d04a2ee1f5dd0ec45591176c2d9c0d6c077e82ed4",
}
SIZES = {"airline":(30,10,1798,15),"retail":(68,23,7405,16)}


def read(root,name):
    with (root / (name+".json")).open("rb") as f:
        b = f.read(32769)
    check(len(b)<=32768 and sha256(b).hexdigest()==INPUT[name],"input pin")
    return json.loads(b)


def stable(x):
    if type(x) is dict:
        return {k:stable(v) for k,v in x.items() if not k.endswith("_ns")}
    return list(map(stable,x)) if type(x) is list else x


def nat(x):
    return type(x) is int and 0 <= x <= 10**8


def metric(rows,groups,arms):
    check(len(rows)==groups,"task count")
    out = [[] for _ in range(arms)]
    for reply,tool,models in rows:
        check(nat(reply) and nat(tool) and reply+tool>0 and len(models)==arms, "support")
        for i,(r,t,miss) in enumerate(models):
            check(all(map(nat,(r,t,miss))) and r<=reply and t+miss<=tool,"confusion")
            out[i].append(F(r+t,reply+tool))
        if arms==8:
            check(models[0]==[reply,0,tool],"null action")
    return out


def pp(x):
    # All decisions and aggregations occur before presentation rounding.
    return round(float(100*x),6)


def transition(old,new):
    check(len(old)==len(new)>1,"pairing")
    d = [a-b for a,b in zip(new,old,strict=True)]
    return {"gain_pp":pp(avg(d)), "min_task_pp":pp(min(d)),
            "wins":sum(v>0 for v in d),"losses":sum(v<0 for v in d),
            "min_delete_one_pp":pp((sum(d)-max(d))/(len(d)-1))}


def attribution(q,n):
    check(set(q)==set(TEACHERS),"source")
    by = {t:metric(q[t],n,8) for t in TEACHERS}
    tasks = [[avg(by[t][i][j] for t in TEACHERS) for j in range(n)] for i in range(8)]
    values = list(map(avg,tasks))
    marginal = [[] for _ in range(3)]
    for order in permutations(range(3)):
        before = 0
        for k in order:
            after = before | 1<<k
            marginal[k].append(values[after]-values[before])
            before = after
    check(sum(map(avg,marginal))==values[7]-values[0],"efficiency")
    src = {}
    for i,t in enumerate(TEACHERS[:3]):
        bit = 1<<i
        effect = {mask:values[mask|bit]-values[mask] for mask in range(8) if not mask&bit}
        last = 7^bit
        gain = {k:avg(v[7])-avg(v[last]) for k,v in by.items()}
        src[t] = {"shapley_pp":pp(avg(marginal[i])),
                  "marginals_pp":{str(k):pp(v) for k,v in effect.items()},
                  "negative_contexts":sum(v<0 for v in effect.values()),
                  "last_each_pp":{k:pp(v) for k,v in gain.items()},
                  "all_strictly_better":all(v>0 for v in gain.values()),
                  "last":transition(tasks[last],tasks[7])}
    best = max((1,2,4),key=lambda i:values[i])
    return {"values_pct":list(map(pp,values)), "sources":src,
            "full_over_best_single_pp":pp(values[7]-values[best]),
            "best_single_by_exposed_panel":best,
            "positions":sum(a+b for rows in q.values() for a,b,_ in rows)}


def stream(result,n):
    check(all(nat(result[k]) for k in ("attempts","successful","denied_success",
        "accepted_trials","accepted_rows")) and result["attempts"]==4*n and
        result["denied_success"]+result["accepted_trials"]==result["successful"]
        <=result["attempts"],"terminal accounting")
    all_rows,first = result["all"],result["first"]
    a,b = metric(all_rows,n,2)
    c,d = metric(first,n,2)
    for x,y in zip(first,all_rows,strict=True):
        check(x[0]<=y[0] and x[1]<=y[1],"first support")
        for j in range(2):
            r,t,m = [hi-lo for lo,hi in zip(x[2][j],y[2][j],strict=True)]
            check(min(r,t,m)>=0 and r<=y[0]-x[0] and t+m<=y[1]-x[1],"first consistency")
    rows = sum(x+y for x,y,_ in all_rows)
    check(result["accepted_trials"]<=result["accepted_rows"]<=rows,"accepted mass")
    return {"rows":rows,"old_pct":pp(avg(a)),"updated_pct":pp(avg(b)),
            "all":transition(a,b),"first":transition(c,d)}


def peers(r,total,width):
    check(r["verified_replicas"]==15 and r["rows"]==total and len(r["runs"])==4,"scope")
    stats = {}
    for level,run in enumerate(r["runs"]):
        n = 1<<level
        a = run["per_rank"]
        check(run["nodes"]==n and run["messages"]==n*level and
              [v["rank"] for v in a]==list(range(n)) and sum(v["rows"] for v in a)==total,
              "rank conservation")
        check(all(len(v["sent"])==level and all(nat(k) and k>40 for k in v["sent"])
                  and v["full_bytes"]==a[0]["full_bytes"]>40 for v in a),"frames")
        wire = [sum(v["sent"][j] for v in a) for j in range(level)]
        star = sum(v["sent"][0]+v["full_bytes"] for v in a[1:])
        check(wire==run["wire_by_level"] and sum(wire)==run["wire_bytes"] and
              star==run["star_rank0_estimate"],"transport")
        check(run["dense_bytes"]==n*level*(40+6*65*(65+width)) and
              run["triangle_bytes"]==n*level*(40+6*65*(33+width)), "layout")
        stats[str(n)] = {"bytes":sum(wire),"star_estimate":star,
                         "delta_bytes":sum(wire)-star,"max_out":max(sum(v["sent"]) for v in a)}
    return stats


def verify(root):
    x,p,q = (read(root,n) for n in INPUT)
    check(stable(p)==stable(q) and tuple(x["sources"])==TEACHERS,"replication")
    report = {"study":STUDY,"eligible_for_payment":False,"independent_challenge":False}
    for d,(tr,n,total,width) in SIZES.items():
        obs = x[d]
        check(p[d]["profile"]==obs["manifest"] and
              p[d]["reference"]["direct"]["q24"]==obs["full"]["q24"],"representation")
        f,s = obs["full"],obs["restricted"]
        check(f["denied_success"]==0<s["denied_success"] and
              f["successful"]==s["successful"] and s["accepted_rows"]<f["accepted_rows"],
              "exclusions")
        for key in ("all","first"):
            for a,b in zip(f[key],s[key],strict=True):
                check(a[:2]==b[:2] and a[2][0]==b[2][0],"changed reference")
        report[d] = {"quality":attribution(obs["coalitions"],n),"wire":peers(p[d],total,width),
                     "granted":stream(f,tr),"subset":stream(s,tr)}
    return report


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1])),sort_keys=True,indent=2))
