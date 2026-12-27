"""Independent finite stopping and common-price audit from public action counts."""
from collections import defaultdict
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json
import sys

EVENTS = "045329291a2e2958edc9312a05e37c2cf2d43b941d14df0c4af9e0066a89ddbe"
TABLES = "f293c6dda0d0bc350f2b43a446491f26f03bb47afc67f5d0e19699322fddb56f"
BUDGETS = (0,1,2,4,8,16,32,64)
METHODS = ("watch","first","delayed")+tuple(k+str(d) for d in range(5) for k in ("raw","gated"))
GROUPS = ("all","unseen","known","first","repeat")


def check(v):
    if not v:
        raise ValueError("invalid handoff evidence")


def read(path,seal):
    data = Path(path).read_bytes()
    check(sha256(data).hexdigest()==seal)
    return json.loads(data)


def grades(g):
    return ("all","repeat" if g==0 else "first","unseen" if g==2 else "known")


def parse(items):
    seen = set()
    for tick,owner,events in items:
        check(type(tick) is int and 0<=tick<=3 and owner in ("mini","gpt","claude","o4"))
        check((tick,owner) not in seen and events)
        seen.add((tick,owner))
        parents,properties = {},{}
        for label,n,left,right in events:
            check(type(label) is int and label in range(3) and type(n) is int and n>=2)
            check(len(left)==len(right)==min(n+1,5))
            previous = None
            for d,(x,y) in enumerate(zip(left,right,strict=True)):
                node = x[0]
                check(node==y[0] and type(node) is int and node>=0)
                check(parents.setdefault(node,(d,previous))==(d,previous))
                previous = node
                for i,row in enumerate((x,y)):
                    _,size,gate,ok = row
                    check(all(type(v) is int for v in row) and size>=0 and gate in (0,1) and ok in (0,1))
                    check(not gate or size>0)
                    check(not ok or size==n-d>0)
                    check(properties.setdefault((node,i),(size,gate))==(size,gate))
    return sorted(items)


def prune(states):
    out = {}
    high = -1
    for errors,n in sorted(states.items()):
        if n>high:
            out[errors] = high = n
    return out


def combine(parts):
    scores = {0:0}
    for panel in parts:
        joint = {}
        for i,x in scores.items():
            for j,y in panel.items():
                joint[i+j] = max(joint.get(i+j,0),x+y)
        scores = prune(joint)
    return scores


def frontier(paths):
    # A bottom-up table, with end-of-trace rows stopping at their last visible node.
    children = defaultdict(set)
    value = defaultdict(lambda:[0,0])
    depth = {}
    for path in paths:
        parent = None
        for d,(node,size,gate,ok) in enumerate(path):
            depth[node] = d
            children[parent].add(node)
            value[node][0] += int(size>0 and not ok)
            value[node][1] += size*ok
            parent = node
    solved = {}
    for node in sorted(depth,key=depth.get,reverse=True):
        choices = combine(solved[c] for c in children[node])
        errors,correct = value[node]
        choices[errors] = max(choices.get(errors,0),correct)
        solved[node] = prune(choices)
    return combine(solved[c] for c in children[None])


def order(seq,k):
    if k=="first":
        return next((i for i,a in enumerate(seq) if a[2]),None)
    if k=="watch":
        return None
    d = int(k[-1])
    if d>=len(seq):
        return None
    return d if seq[d][1] and (k.startswith("raw") or seq[d][2]) else None


def score(length,seq,k):
    v = [1,length]+[0]*18
    d = order(seq,k)
    if d is not None:
        _,size,_,hit = seq[d]
        value = size if hit else -2
        v[2:10] = [1,hit,1-hit,size*hit,value,d,int(d==length),size]
        v[d+10],v[d+15] = 1,value
    return v


def accumulate(x,y):
    for i,v in enumerate(y):
        x[i] += v


def verify(events,source,side):
    result = {g:{k:[0]*20 for k in METHODS} for g in GROUPS}
    results = defaultdict(list)
    ideal = defaultdict(int)
    cumulative = [0]*5
    previous = None
    for d,_,rows in events:
        if previous!=d:
            previous = d
            idx = max(range(5),key=lambda j:(cumulative[j],-j))
            method = "watch" if cumulative[idx]<=0 else "raw"+str(idx)
            check(source["choices"][str(d)]==method)
        batch = defaultdict(list)
        for row in rows:
            seq = row[side]
            for group in grades(row[0]):
                batch[group].append(seq)
                ideal[group] += max(size*hit for _,size,_,hit in seq)
            for k in METHODS:
                v = score(row[1],seq,method if k=="delayed" else k)
                for group in grades(row[0]):
                    accumulate(result[group][k],v)
                if k.startswith("raw"):
                    cumulative[int(k[-1])] += v[6]
        for g,paths in batch.items():
            results[g].append(frontier(paths))
    out = {}
    for g,table in result.items():
        f = combine(results[g])
        table["limit"] = [max(y-2*x for x,y in f.items()),ideal[g]]
        check(table==source["groups"][g])
        out[g] = (table,f,ideal[g])
    return out


def interval(rules):
    # Each condition is x - c*y > 0 (strict) or >= 0. The price is nonnegative.
    lo,hi = F(0),None
    left,right = True,True
    for x,y,strict in rules:
        if not y:
            if x<0 or x==0 and strict:
                return None
            continue
        bound = F(x,y)
        if y>0:
            if hi is None or bound<hi:
                hi,right = bound,not strict
            elif bound==hi:
                right &= not strict
        elif bound>lo:
            lo,left = bound,not strict
        elif bound==lo:
            left &= not strict
    if hi is not None and (hi<lo or hi==lo and not (left and right)):
        return None
    return [str(lo),left,str(hi) if hi is not None else None,right if hi is not None else False]


def analyze(data,curves,pairs,g):
    out,price = {},{}
    for name in ("local","shared"):
        table = data[name][g]
        curve = combine(v[name][g][1] for v in curves.values())
        charge = max(c-2*e for e,c in curve.items())
        ideal = sum(v[name][g][2] for v in curves.values())
        check(table["limit"]==[charge,ideal])
        for k in METHODS:
            total = list(map(sum,zip(*(v[name][g][0][k] for v in curves.values()),strict=True)))
            check(total==table[k])
        y = table["first"]
        price[name] = y[5],y[4]
        max_actions = max(curve.values())
        out[name] = dict(budget=[max(v for e,v in curve.items() if e<=n) for n in BUDGETS],
                         unlimited=max_actions,cost_two=charge,perfect=ideal,
                         frontier=sorted([e,v] for e,v in curve.items()),selected=list(price[name]))
    a,b = price["local"]
    x,y = price["shared"]
    terms = [(x,y,True),(x-a,y-b,True)]
    extra = [(z["shared"][g][0]["first"][5],z["shared"][g][0]["first"][4],False) for z in curves.values()]
    check(sum(v[0] for v in pairs.values())==data["local"][g]["first"][0])
    check(sum(v[1] for v in pairs.values())==a and sum(v[2] for v in pairs.values())==x)
    check(sum(v[3] for v in pairs.values())==x-a-2*(y-b))
    out.update(paired=dict(pairs),both=interval(terms),also_domains=interval(terms+extra))
    return out


def report(path):
    events = read(path,EVENTS)
    tables = read(Path(path).with_name("order_value.json"),TABLES)
    check(set(events)==set(tables["domains"])=={"airline","retail","mms_issue","mobile_data_issue","service_issue"})
    curves,pairs = {},{g:defaultdict(lambda:[0]*4) for g in GROUPS}
    for area,items in events.items():
        seq = parse(items)
        curves[area] = {name:verify(seq,tables["domains"][area][name],col)
                        for name,col in (("local",2),("shared",3))}
        for _,_,rows in seq:
            for tag,n,p,q in rows:
                v,w = (score(n,s,"first") for s in (p,q))
                def code(a):
                    return "saved" if a[3] else "miss" if a[4] else "watch"
                key = code(v)+"/"+code(w)
                for g in grades(tag):
                    accumulate(pairs[g][key],[1,v[5],w[5],w[6]-v[6]])
    results = {g:analyze(tables["summary"],curves,pairs[g],g) for g in GROUPS}
    return dict(groups=results,primary=results["unseen"]["also_domains"] is not None,settlement=False)


if __name__=="__main__":
    print(json.dumps(report(sys.argv[1]),sort_keys=True,separators=(",",":")))
