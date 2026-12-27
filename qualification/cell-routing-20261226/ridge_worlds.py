"""All source and vocabulary-view coalitions. Independent fraction-free Gauss-Jordan solution."""
from collections import Counter
from math import lcm
from pathlib import Path
import sys

from ridge_catalog import PANELS,check,digest,encode,load

PLAYERS = ("source_s","source_q","view0","view1","view2","view3")
CONDITIONS = {63:"script",62:"single"}


def admitted(m,i):
    return bool((m&1 and i%3!=0) or (m&2 and i%3!=2))


def invert(a,y):
    """Eliminate above and below every pivot, reducing the whole left block to det(A) I."""
    n = len(a)
    check(n<=64 and len(y)==n and all(len(row)==n for row in a),"shape")
    if not n:
        return 1,[]
    rows = [list(row)+[(v>>k)&1 for k in range(4)] for row,v in zip(a,y,strict=True)]
    last = 1
    for j,pivot in enumerate(rows):
        diag = pivot[j]
        check(diag>0,"positive definite")
        for i,row in enumerate(rows):
            if i==j:
                continue
            coeff = row[j]
            for col in range(n+4):
                if col==j:
                    continue
                row[col],r = divmod(diag*row[col]-coeff*pivot[col],last)
                check(r==0,"integer division")
            row[j] = 0
        last = diag
    check(all(row[j]==last*int(i==j) for i,row in enumerate(rows) for j in range(n)),"scaled diagonal")
    t = [row[n:] for row in rows]
    for i in range(n):
        for k in range(4):
            check(sum(w*b[k] for w,b in zip(a[i],t,strict=True))==last*((y[i]>>k)&1),"equation")
    return last,t


def solve(x,y):
    a = [[1+(r&s).bit_count()+4*(i==j) for j,s in enumerate(x)] for i,r in enumerate(x)]
    return invert(a,y)


def selected(v,d):
    # Reproduce the producer's rational target by actually rounding to the nearest even Q24 value.
    q,r = divmod(v<<24,d)
    q += int(2*r>d or (2*r==d and q%2==1))
    return q>=1<<23


def predict(d,t,x,q):
    check(len(t)==len(x),"axes")
    if not x:
        return [0]*len(q)
    weights = [tuple(r) for r in zip(*t,strict=True)]
    # Form local per-feature weights with a single common denominator and retain the bias.
    keys = {1<<i for i in range(245) if any(v>>i&1 for v in x)}
    result = []
    cache = {}
    bias = tuple(map(sum,weights))
    by_column = {b:tuple(sum(c for c,r in zip(w,x,strict=True) if r&b) for w in weights) for b in keys}
    for query in q:
        if query not in cache:
            a,b,c,e = bias
            k = query
            while k:
                pos = k&-k
                k ^= pos
                if pos in by_column:
                    da,db,dc,de = by_column[pos]
                    a += da
                    b += db
                    c += dc
                    e += de
            cache[query] = sum(int(selected(s,d))<<j for j,s in enumerate((a,b,c,e)))
        result.append(cache[query])
    return result


def tally(goal,plan):
    check(len(goal)==len(plan)>0,"panel")
    reference = Counter(goal)
    unit = lcm(*reference.values())
    scaled = matched = calls = extra = missing = empty = 0
    weighted_calls = 0
    for g,p in zip(goal,plan,strict=True):
        check(type(p) is int and 0<=p<16 and 1<=g<16,"mask")
        weight = unit//reference[g]
        scaled += weight*(g==p)
        weighted_calls += weight*p.bit_count()
        matched += int(p==g)
        calls += p.bit_count()
        extra += int(bool(p&~g))
        missing += int(bool(g&~p))
        empty += int(p==0)
    return [len(plan),matched,calls,extra,missing,empty,unit*len(reference),scaled,weighted_calls]


def world(m,x,queries,views,labels,goals):
    check(type(m) is int and 0<=m<64,"participants")
    cols = sum(v for i,v in enumerate(views) if (4<<i)&m)
    ids = [i for i in range(64) if admitted(m,i)]
    xx = [x[i]&cols for i in ids]
    y = [labels[i] for i in ids]
    d,t = solve(xx,y)
    plans = {k:predict(d,t,xx,[v&cols for v in queries[k]]) for k in PANELS}
    row = [tally(goals[k],plans[k]) for k in PANELS]
    return [m,len(ids),cols.bit_count(),*row],plans


def verify(spec,all_plans,goals):
    initial = spec["ridge_script.json"]
    changed = spec["ridge_refine_script.json"]
    start = spec["ridge_sdk_script.json"]
    end = spec["ridge_sdk_resolved.json"]
    check(digest(all_plans)==changed["plan"]==end["plan"],"resolved")
    diffs = {}
    offsets = (0,78,590)
    before = {}
    for mode,plans in all_plans.items():
        baseline = initial["runs"][mode]["measures"]
        result = changed["results"][mode]
        combined = sum((plans[k] for k in PANELS),[])
        diff = []
        for i,flags,old,new,actual in result["events"]:
            check(combined[i]==new==actual and not ((old^new)&~flags),"flagged")
            combined[i] = old
            if old!=new:
                diff.append([i,old,new])
        original = {}
        for k,offset in zip(PANELS,offsets,strict=True):
            g,p = goals[k],plans[k]
            original[k] = combined[offset:offset+len(p)]
            old = tally(g,original[k])[:6]
            new = tally(g,p)[:6]
            r = baseline[k]
            check(digest(g)==r["target"] and digest(original[k])==r["prediction"] and
                  digest(p)==r["baseline"]==result["decisions"][k],"recorded outputs")
            check(old==r["native"] and new==r["central"]==r["exact"] and
                  old[:3]==start["results"][mode][k] and new[:3]==end["results"][mode][k],"counts")
        before[mode] = original
        diffs[mode] = diff
    check(digest(before)==initial["plan"]==start["plan"],"original")
    return dict(after=digest(all_plans),before=digest(before),changed=diffs)


def build(root):
    spec,x,q,v,y,g = load(root)
    rows,hashes,record = [],[],{}
    for m in range(64):
        row,plans = world(m,x,q,v,y,g)
        rows.append(row)
        hashes.append(digest(plans))
        if m in CONDITIONS:
            record[CONDITIONS[m]] = plans
    comparison = verify(spec,record,g)
    return dict(players=PLAYERS,panels=PANELS,rows=rows,plans=hashes,comparison=comparison)


if __name__=="__main__":
    print(encode(build(Path(sys.argv[1]))).decode())
