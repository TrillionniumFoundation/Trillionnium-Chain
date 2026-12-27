"""Independent finite cost of coupling the selected peer across batches."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import sys

PIN = "8e1bcc54b9d6ca8345833656732e8d0ee49f5a16a03e2ccbec12efaab9d657b7"


def check(b):
    if not b:
        raise ValueError("trace mismatch")


def extend(upper,tables):
    # Keep the largest increase at each number of new connections.
    out = {}
    for a,x in upper.items():
        for b,y in tables.items():
            out[a+b] = max(out.get(a+b,-10**9),x+y)
    return out


def schedule(trace):
    dp = {("local",0):0}
    for day in trace:
        after = {}
        for (old,n),v in dp.items():
            for choice,d in day.items():
                key = (choice,n+int(choice!="local" and choice!=old))
                after[key] = max(after.get(key,-10**9),v+d)
        dp = after
    return {n:max(v for (_,k),v in dp.items() if k==n) for n in sorted({n for _,n in dp})}


def replay(raw,missing=None):
    chosen = []
    scores,limited = Counter(),Counter()
    tried = set()
    queries = [0,0,0]
    opens = [0,0]
    net = [0,0]
    previous = ["local","local"]
    for _,(size,ready,full,one,values) in sorted(raw.items()):
        check(type(size) is int and size>0 and len(values)==4)
        check(ready==[i for i,v in enumerate(values) if v is not None])
        check(all(type(values[j]) is int and abs(values[j])<=size for j in ready))
        active = [j for j in ready if j!=missing]
        options = ["local",*active]
        a = max(options,key=lambda k:scores[k])
        unknown = [j for j in active if j not in tried]
        b = unknown[0] if unknown else max(options,key=lambda k:limited[k])
        if missing is None:
            check([a,b]==[full,one])
        v = {j:values[j] for j in active}
        scores.update(v)
        queries[2] += size*len(v)
        if b!="local":
            tried.add(b)
            limited[b] += values[b]
        v["local"] = 0
        chosen.append(v)
        for i,k in enumerate((a,b)):
            if k!="local":
                queries[i] += size
                opens[i] += int(k!=previous[i])
            net[i] += v[k]
            previous[i] = k
    return net,queries,opens,chosen,max([0,*scores.values()])


def examine(obj):
    check(obj["live"] is False and len(obj["folds"])==20)
    total = {0:0}
    base = paths = fixed = 0
    sums = [0]*7
    worst = [0,0]
    common = [[0,0] for _ in range(4)]
    per = {}
    for k,r in obj["folds"].items():
        rows = r["summary"]["all"]
        n,c = rows["local"][:2]
        base += c
        check(n==sum(t[0] for t in r["trace"].values()))
        net,q,opens,d,m = replay(r["trace"])
        for j,field in enumerate(("edge","explore")):
            check([c+net[j],q[j]]==[rows[field][1],rows[field][6]])
        sums = [a+b for a,b in zip(sums,net+q+opens,strict=True)]
        bound = schedule(d)
        check(r["offline"]==[c+m,c+max(bound.values()),q[2]])
        total = extend(total,bound)
        fixed += m
        paths += max(bound.values())
        per[k] = {str(a):v for a,v in bound.items()}
        remain = [net]
        for i in range(4):
            alt = replay(r["trace"],i)[0]
            if str(i) in r["without"]:
                check(r["without"][str(i)]==[c+x for x in alt])
            else:
                check(alt==net)
            for j in range(2):
                common[i][j] += c+alt[j]
            remain.append(alt)
        for j in range(2):
            worst[j] += c+min(x[j] for x in remain)
    check(worst==obj["totals"]["worst"] and max(total.values())==paths)
    frontier = [[n,v] for n,v in sorted(total.items()) if v>max((x for i,x in total.items() if i<n),default=-1)]
    return dict(local=base,hindsight=[base+fixed,base+paths],observed=sums,without=common,worst=worst,
                frontier=frontier,folds=per,eligible=False)


def read(path):
    b = Path(path).read_bytes()
    check(hashlib.sha256(b).hexdigest()==PIN)
    return examine(json.loads(b))


if __name__=="__main__":
    print(json.dumps(read(sys.argv[1]),sort_keys=True,separators=(",",":")))
