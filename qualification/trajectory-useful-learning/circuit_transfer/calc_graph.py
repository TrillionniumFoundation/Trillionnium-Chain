"""Exact fixed directed neighborhoods with exogenous local feedback and single exits."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
from math import lcm
from pathlib import Path
import sys
import numpy as np
import calc_pool as pool
from calc_outcome import require,encode,files,locked,PIN

OWN = range(4)
SETS = [[r for r in range(16) if not r&(1<<k)] for k in OWN]
ALL = (14,13,11,7)
ORDERS = ("source","reverse","shuffled")
DROPS = (-1,0,1,2,3)


def panel(order,x,y):
    n = len(order)
    require(sorted(order)==list(range(n)))
    reports = []
    history = []
    for b in range(8):
        now = [i for j,i in enumerate(order) if 8*j//n==b]
        ok = np.zeros((16,len(now)),dtype=np.int64)
        selected = np.zeros_like(ok)
        for mask in range(1,16):
            prev = [i for i in history if mask&(1<<(i%4))]
            selected[mask] = pool.choose(x[now],pool.model(x,y,prev))
            ok[mask] = y[now,selected[mask]]
        rows = []
        for k in OWN:
            ix = np.asarray(now)%4==k
            rows.append([int(ok[mask,ix].sum()) for mask in range(16)])
        reports.append((now,rows,selected,ok))
        history.extend(now)
    ct = [y[k::4].sum(axis=0).tolist() for k in OWN]
    return dict(n=n,totals=[[sum(row[k][m] for _,row,_,_ in reports) for m in range(16)] for k in OWN],
                fixed=ct,reports=reports)


def raw(gsm,sv_path,cc_path,base):
    rows = files(gsm,locked(base/"calc_sources.json",PIN["calc_sources"]))
    sv = pool.read(sv_path,pool.SV)
    cc = pool.new_data(pool.read(cc_path,pool.CC),sv,rows)
    data = dict(sv=[(v["Body"],v["Question"],pool.z.payoff(v)) for v in sv],cc=cc)
    require([len(r) for r in data.values()]==[1000,1491])
    result = {}
    for code,board in data.items():
        x,y = pool.design(board)
        for name in ORDERS:
            original = list(range(len(board)))
            ids = dict(source=original,reverse=original[::-1],
                       shuffled=sorted(original,key=lambda i:sha256(board[i][0].encode()).digest()))[name]
            result[code+"_"+name] = panel(ids,x,y)
    return result


def active(e,drop):
    return e if drop<0 else e&~(1<<drop)


def grid(panels,price=1,baseline="local"):
    require(baseline in ("local","constant") and type(price)==int and price>=0)
    denom = lcm(*(r["n"] for r in panels.values()))
    paths,columns = [],[{} for k in OWN]
    for name,board in panels.items():
        factor = denom//board["n"]
        for drop in DROPS:
            paths.append((name,drop))
            for k in OWN:
                t = board["totals"][k]
                before = t[1<<k] if baseline=="local" else max(board["fixed"][k])
                for e in SETS[k]:
                    keep = active(e,drop)
                    gain = t[keep|(1<<k)]-before
                    value = factor*(100*gain-7*price*keep.bit_count())
                    columns[k].setdefault(e,[]).append(value)
    return paths,columns,F(10,denom)


def search(panels,price,baseline):
    labels,values,unit = grid(panels,price,baseline)
    safe = [[e for e in SETS[k] if min(values[k][e])>=0] for k in OWN]
    tiers = {d:{"total":None,"safe":None,"count":0,"safe_count":0,"positive":0} for d in [1,2,3]}
    def cert(e):
        rows = [values[k][e[k]] for k in OWN]
        totals = list(map(sum,zip(*rows,strict=True)))
        at = totals.index(min(totals))
        floors = list(map(min,rows))
        return dict(edges=e,floor=str(unit*totals[at]),personal=[str(unit*v) for v in floors],
                    witness=labels[at],contributions=[str(unit*row[at]) for row in rows],
                    positive=sum(v>0 for v in totals),total_paths=len(totals),
                    nonnegative=sum(min(v)>=0 for v in zip(*rows,strict=True)))
    for edges in product(*SETS):
        worst = min(map(sum,zip(*(values[k][edges[k]] for k in OWN),strict=True)))
        clean = all(edges[k] in safe[k] for k in OWN)
        deg = [e.bit_count() for e in edges]
        ranking = (-worst,sum(deg),edges)
        for d,v in tiers.items():
            if max(deg)>d:
                continue
            v["count"] += 1
            v["positive"] += int(worst>0)
            v["safe_count"] += int(clean)
            if v["total"] is None or ranking<v["total"]:
                v["total"] = ranking
            if clean and (v["safe"] is None or ranking<v["safe"]):
                v["safe"] = ranking
    for v in tiers.values():
        for key in ["total","safe"]:
            if v[key] is not None:
                v[key] = cert(v[key][2])
    return dict(safe=safe,bounds=tiers,full=cert(ALL),empty=cert((0,0,0,0)),price_per_100=price,reference=baseline)


def summary(panels):
    desc = {}
    for key,v in panels.items():
        desc[key] = dict(n=v["n"],totals=v["totals"],fixed=v["fixed"],
            choices=sha256(encode([[ids,a[1:].tolist()] for ids,_,a,_ in v["reports"]])).hexdigest())
    return dict(input=desc,settings=[search(panels,p,b) for b in ["local","constant"] for p in [0,1]],
                directed_graphs=4096,states=len(panels)*5,production=False,settlement=False)


if __name__=="__main__":
    print(encode(summary(raw(*map(Path,sys.argv[1:])))).decode())
