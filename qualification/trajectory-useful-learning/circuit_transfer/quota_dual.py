"""Verify prices and construct attaining tables without the producer's optimizer."""
from collections import Counter,defaultdict,deque
from fractions import Fraction as F
from hashlib import sha256
from math import lcm
from pathlib import Path
import json
import sys

from check_handoff import receive,outcomes,PAIRED

FILES = {"capacity_lock.json":"8e14eeeb336a1fe33d3af35baa559920bc8f537313b8866604d151ba5b6409fc",
         "capacity_score.json":"4ab37e2e29b5cd14cefc0bdc00a8b85f6eff54a3602a8d37396bd86f3395b927",
         "capacity_upper.json":"ac7ddfe7772bf5587ac847036948cdaf3c2eede309c406e1223023551ac82eeb"}


def need(ok,reason):
    if not ok:
        raise ValueError(reason)


def load(folder):
    items = []
    for f,h in FILES.items():
        raw = (Path(folder)/f).read_bytes()
        need(sha256(raw).hexdigest()==h,"pinned file")
        items.append(json.loads(raw))
    return items


def source_views(meta,data):
    _,rows = receive(Path(meta),Path(data))
    all_ids = {s:[i for i in group if i not in (39,47)] for s,group in PAIRED.items()}
    result = {}
    for k,ids in all_ids.items():
        groups = defaultdict(list)
        for tasks in outcomes(rows,ids):
            for i,(y,c) in enumerate(tasks):
                need(y in (0,1) and 1<=c<=250,"bounds")
                if not y:
                    b = max(0,c.bit_length()-4)
                    groups[i,b].append(tasks+[(0,0)])
        result[k] = dict(sorted(groups.items()))
    return result


def matching(d,cap,edges,v):
    # Add a dummy row for unused capacity. It may flow to zero-price columns only.
    extra = sum(cap)-sum(d)
    need(extra>=0,"capacity")
    size = sum(cap)
    net = defaultdict(Counter)
    def link(a,b,w):
        net[a][b] = w
        net[b][a] = 0
    for i,(count,js) in enumerate(zip(d+[extra],edges+[[j for j,c in enumerate(v) if not c]],strict=True)):
        link(-1,i,count)
        for j in js:
            link(i,-10-j,count)
    for j,count in enumerate(cap):
        link(-10-j,-2,count)
    total = 0
    while total<size:
        q = deque([-1])
        path = {-1:None}
        while q and -2 not in path:
            a = q.popleft()
            for b,w in net[a].items():
                if w and b not in path:
                    path[b] = a
                    q.append(b)
        need(-2 in path,"unattainable bound")
        a,qty = -2,size-total
        while a!=-1:
            b = path[a]
            qty = min(qty,net[b][a])
            a = b
        a = -2
        while a!=-1:
            b = path[a]
            net[b][a] -= qty
            net[a][b] += qty
            a = b
        total += qty
    return [{j:net[-10-j][i] for j in js if net[-10-j][i]} for i,js in enumerate(edges)]


def reward(t,y,c,mean):
    r = 200*y-c
    return r-2-2*(c>0)-(0 if mean else 5*max(0,-r-t))


def weights(training,target,prior):
    pooled = defaultdict(list)
    for (i,b),rows in training.items():
        pooled[i].extend(rows)
    output = []
    for g in target:
        group = training.get(g,[])
        all_rows = pooled[g[0]]
        n = len(all_rows)
        denominator = n*(len(group)+prior)
        need(denominator>0,"supported")
        weighted = []
        for j in range(11):
            h = Counter()
            for rows,w in ((group,n),(all_rows,prior)):
                if w:
                    for row in rows:
                        h[row[j]] += w
            need(sum(h.values())==denominator,"distribution")
            weighted.append(h)
        output.append((g[0],denominator,weighted))
    return output


def measure(coefs,scale,t,arm):
    cols = (1,3,10) if arm=="two" else range(11)
    cache = {}
    result = []
    for i,den,values in coefs:
        row = {}
        need(scale%den==0,"common multiplier")
        for j in cols:
            if i==j:
                continue
            a = 0
            for key,w in values[j].items():
                if key not in cache:
                    cache[key] = reward(t,*key,arm=="mean")
                a += w*cache[key]
            row[j] = a*(scale//den)
        result.append(row)
    return result


def point(d,cap,a,v,score,t,mass):
    need(len(v)==11 and all(type(w) is int and w>=0 for w in v),"dual prices")
    us = [max(w-v[j] for j,w in row.items()) for row in a]
    dual = sum(k*u for k,u in zip(d,us,strict=True))+sum(k*z for k,z in zip(cap,v,strict=True))
    need(score==4*dual-t*mass,"wrong bound")
    tight = [[j for j,w in row.items() if w==u+v[j]] for u,row in zip(us,a)]
    x = matching(d,cap,tight,v)
    primal = sum(q*row[j] for part,row in zip(x,a) for j,q in part.items())
    need(primal==dual,"primal gap")
    return dual


def coverage(b,mass,mean):
    if mean:
        need(list(b)==[0],"mean")
        return 1
    need(list(b)[:3]==[-199,250,0],"endpoints")
    top = max(b.values())
    for t in range(-199,251):
        ceiling = min(z+mass*((t-h)*19 if h<t else h-t) for h,z in b.items())
        need(ceiling<=top,"uncovered threshold")
    return 450


def verify(plan,coefs,d,scale,arm):
    f = sum(d)
    mass = f*scale
    cap = [f if arm=="free" else (f+3)//4]*10+[f]
    need(lcm(*(den for _,den,_ in coefs))==scale,"scale")
    b = {}
    for t,y,v in plan["bounds"]:
        need(type(t) is int and -199<=t<=250 and t not in b and type(y) is int,"threshold")
        a = measure(coefs,scale,t,arm)
        point(d,cap,a,v,y,t,mass)
        b[t] = y
    covered = coverage(b,mass,arm=="mean")
    t = plan["t"]
    need(t==max(b,key=b.get),"threshold selection")
    a = measure(coefs,scale,t,arm)
    score = 0
    load = [0]*11
    for n,row,part in zip(d,a,plan["flow"],strict=True):
        need(len(part)==len(dict(part)) and sum(w for _,w in part)==n,"demand")
        for j,q in part:
            need(type(j) is int and j in row and type(q) is int and q>0,"flow edge")
            load[j] += q
            score += q*row[j]
    need(all(z<=k for z,k in zip(load,cap)),"overload")
    need(4*score-t*mass==b[t] and F(plan["estimate"])==F(b[t],800*mass),"winner")
    return dict(points=len(b),covered=covered,open_edges=sum(map(len,plan["flow"])),
                max_load=max(load[:-1]),selected=t)


def score(view,plan):
    f = sum(map(len,view.values()))
    pmf = Counter()
    win,calls = F(0),F(0)
    load = [0]*11
    for group,part in zip(view.values(),plan["flow"],strict=True):
        for j,n in part:
            load[j] += n
            for row in group:
                z,c = row[j]
                ratio = F(n,len(group))
                pmf[200*z-c] += ratio/f
                win += ratio*z
                calls += ratio*c
    # The loss quantile has at most 1/20 strictly beyond it.
    need(sum(pmf.values())==1,"probability")
    w = F(0)
    for k in sorted(pmf):
        w += pmf[k]
        if w>=F(1,20):
            break
    worst = (k-20*sum(z*max(k-r,0) for r,z in pmf.items()))/200
    mean = (200*win-calls)/(200*f)
    attempts = 2*f-load[-1]
    value = mean+worst/4-F(attempts,100*f)
    return dict(loads=load,max_load=max(load[:-1]),retries=f-load[-1],
                J=value,mean=mean,worst=worst,wins=win,calls=calls)


def cases(meta,data,folder):
    views = source_views(meta,data)
    lock,grade,upper = load(folder)
    for target,view in views.items():
        name = "transfer_"+target
        other, = [v for k,v in views.items() if k!=target]
        d = [len(r) for r in view.values()]
        need(lock[name]["groups"]==[[i,b,len(tasks)] for (i,b),tasks in view.items()],"demand panel")
        plan = {a:lock[name][a] for a in ("risk","mean","free","two")}
        plan["upper"] = upper[name]
        plan["stop"] = {"flow":[[[10,n]] for n in d]}
        yield target,other,view,plan,lock[name]["scale"],grade[name]


def run(meta,data,folder):
    result = {}
    for target,training,view,plans,scale,grade in cases(meta,data,folder):
        d = [len(r) for r in view.values()]
        c = weights(training,view,32)
        oracle = weights(view,view,0)
        tally = {}
        scores = {}
        for arm,plan in plans.items():
            if arm!="stop":
                raw,k = (oracle,plan["scale"]) if arm=="upper" else (c,scale)
                tally[arm] = verify(plan,raw,d,k,arm)
            scores[arm] = score(view,plan)
        for arm,row in scores.items():
            if arm!="free":
                row["gap"] = scores["upper"]["J"]-row["J"]
            if arm not in ("upper","stop"):
                row["fit"] = F(plans[arm]["estimate"])
        passed = {a:scores["risk"]["J"]>scores[a]["J"] for a in ("mean","two","stop")}
        report = dict(scores=scores,failures=sum(d),passed=passed)
        need(json.loads(json.dumps(report,default=str))==grade,"held metrics")
        need(F(plans["upper"]["estimate"])==scores["upper"]["J"],"oracle")
        result[target] = dict(rebuilt=tally,comparisons=passed,
                              utility={arm:r["J"] for arm,r in scores.items()})
    return result


if __name__=="__main__":
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=2,default=str))
