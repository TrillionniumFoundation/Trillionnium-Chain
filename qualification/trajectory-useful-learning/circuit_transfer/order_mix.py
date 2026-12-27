"""Finite recipient policy game. Use numerical optimization for discovery, exact fractions for proof."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import permutations,product
from pathlib import Path
import json
import sys

PIN = "22c263416e1a1ec88f8a413a10cdcf0ae77950a92259e2da53c688b0563e3f0d"
DOMAINS = ("airline","retail","mms_issue","mobile_data_issue","service_issue")
ORDERS = ["".join(k) for k in permutations("0123")]
CASES = ("any","local_only","safe","safe_local")
BENCH = ("watch","single","best_local","best_three")


def check(x):
    if not x:
        raise ValueError("invalid order mixture")


def load(path):
    raw = Path(path).read_bytes()
    check(sha256(raw).hexdigest()==PIN)
    source = json.loads(raw)["orders"]
    check(sorted(source)==ORDERS)
    a = []
    for name in ORDERS:
        t = source[name]
        for k in ("local","shared"):
            b = t[k]["domains"]
            check(set(b)==set(DOMAINS))
            check(t[k]["all"]==list(map(sum,zip(*b.values(),strict=True))))
            for n,steps,used,hit,miss,success,net,end in b.values():
                check(0<=end<=miss and 0<=hit<=success<=steps and hit+miss==used<=n)
                check(net==success-2*miss)
        a.append([{k:t[k]["domains"][d][6] for k in ("local","shared")}|{"watch":0} for d in DOMAINS])
    return a


def game(data,case):
    choices = {"W":"watch","L":"local","S":"shared"}
    keys = "WL" if case in ("local_only","safe_local") else "WLS"
    out = {}
    for q in product(keys,repeat=len(DOMAINS)):
        rows = [[domain[choices[c]] for domain,c in zip(item,q,strict=True)] for item in data]
        if case in ("safe","safe_local") and any(min(row)<0 for row in rows):
            continue
        out["".join(q)] = list(map(sum,rows))
    return out


def costs(data):
    return dict(watch=[0]*len(data),
                single=[max(0,sum(x["local"] for x in row)) for row in data],
                best_local=[sum(max(0,x["local"]) for x in row) for row in data],
                best_three=[sum(max(x.values()) for x in row) for row in data])


def matrix(pay,bench):
    return {s:dict(zip(ORDERS,[x-y for x,y in zip(row,bench,strict=True)],strict=True))
            for s,row in pay.items()}


def probability(values,domain):
    check(set(values)<=set(domain) and values)
    d = {i:F(p) for i,p in values.items()}
    check(sum(d.values())==1 and min(d.values())>0)
    return d


def prove(table,certificate):
    actions = sorted(table)
    states = sorted(table[actions[0]])
    for row in table.values():
        check(sorted(row)==states)
    p = probability(certificate["plan"],actions)
    q = probability(certificate["order"],states)
    lower = min(sum(w*table[a][t] for a,w in p.items()) for t in states)
    upper = max(sum(w*table[a][t] for t,w in q.items()) for a in actions)
    check(lower==upper)
    return lower


def solve(table):
    from scipy.optimize import linprog
    a = sorted(table)
    t = sorted(table[a[0]])
    # max u, s.t. sum_i p_i M_ij >= u, sum_i p_i = 1.
    lp = linprog([0]*len(a)+[-1],A_ub=[[-table[i][j] for i in a]+[1] for j in t],
                 b_ub=[0]*len(t),A_eq=[[1]*len(a)+[0]],b_eq=[1],
                 bounds=[(0,None)]*len(a)+[(None,None)],method="highs")
    check(lp.success)
    def recover(keys,v):
        return {key:str(F(float(p)).limit_denominator(1000000)) for key,p in zip(keys,v,strict=True) if p>1e-9}
    return dict(plan=recover(a,lp.x[:-1]),order=recover(t,-lp.ineqlin.marginals))


def summarize(path,proofs=None):
    data = load(path)
    out = {}
    for case in CASES:
        available = game(data,case)
        rows = {}
        for k,b in costs(data).items():
            table = matrix(available,b)
            worst = {i:min(row.values()) for i,row in table.items()}
            optimum = max(worst.values())
            cert = solve(table) if proofs is None else proofs[case][k]["proof"]
            value = prove(table,cert)
            check(value>=optimum)
            rows[k] = dict(count=len(available),fixed=optimum,
                           witness=min(a for a in table if worst[a]==optimum),
                           mixed=str(value),proof=cert)
        out[case] = rows
    return out


def main(args):
    if len(args)>1:
        prior = json.loads(Path(args[1]).read_bytes())
        check(summarize(args[0],prior)==prior)
        return prior
    return summarize(args[0])


if __name__=="__main__":
    print(json.dumps(main(sys.argv[1:]),sort_keys=True,separators=(",",":")))
