"""Use only scored public alternatives. Keep the same supplier out across buckets."""
from collections import defaultdict
from pathlib import Path
from hashlib import sha256
import json
import sys

import admission as a

check = a.check
ROSTERS = (None,0,1,2,3)
ZERO = (0,)*5


def add(v,w):
    return tuple(x+y for x,y in zip(v,w,strict=True))


def prune(rows):
    # Only a coordinatewise dominator can replace another prefix at every continuation.
    output = {}
    for x in sorted(rows,reverse=True):
        if not any(all(a>=b for a,b in zip(y,x,strict=True)) for y in output):
            output[x] = rows[x]
    return output


def best(blocks):
    frontier = {ZERO:()}
    alone = 0
    oracle = ZERO
    peak = 1
    for options in blocks:
        check(options[0]==ZERO)
        alone += max(min(v) for v in options.values())
        oracle = add(oracle,tuple(map(max,zip(*options.values(),strict=True))))
        extended = {}
        for x,ids in frontier.items():
            for k,y in options.items():
                v = add(x,y)
                if v not in extended or ids+(k,)<extended[v]:
                    extended[v] = ids+(k,)
        frontier = prune(extended)
        peak = max(peak,len(frontier))
    vector = max(frontier,key=lambda x:(min(x),x))
    ids = frontier[vector]
    check(0<=alone<=min(vector)<=min(oracle)<=oracle[0])
    return dict(limits=[alone,min(vector),min(oracle),oracle[0]],vector=list(vector),
                separate=list(oracle),peak=peak,final=len(frontier),ids=list(ids))


def solve(events,scope,scale,protect=False):
    groups = defaultdict(list)
    for e in events:
        groups[a.bucket(e,scope,scale)].append(e)
    blocks = []
    for key in sorted(groups):
        opts = {}
        for k in range(len(a.NAMES)):
            if protect and any(e.value(k,j)[2] for e in groups[key] for j in ROSTERS):
                continue
            opts[k] = tuple(sum(a.gain(e,k,j) for e in groups[key]) for j in ROSTERS)
        blocks.append(opts)
    r = best(blocks)
    assignment = dict(zip(sorted(groups),r["ids"],strict=True))
    values = measure(events,[assignment[a.bucket(e,scope,scale)] for e in events])
    check(values[2]==r["vector"])
    if protect:
        check(not any(values[1]))
    return r,assignment


def measure(events,picks):
    result = [[0]*5 for _ in range(3)]
    for e,k in zip(events,picks,strict=True):
        for m,j in enumerate(ROSTERS):
            _,w,l = e.value(k,j)
            for row,v in zip(result,(w,l,w-2*l),strict=True):
                row[m] += v
    return result


def forward(events,scope,scale):
    by_tick = defaultdict(list)
    for i,e in enumerate(events):
        by_tick[e.tick].append((i,e))
    picks = [None]*len(events)
    past = []
    for tick,group in sorted(by_tick.items()):
        _,rule = solve(past,scope,scale)
        for i,e in group:
            picks[i] = rule.get(a.bucket(e,scope,scale),0)
        past.extend(e for _,e in group)
    return picks


def report(path):
    raw = Path(path).read_bytes()
    check(sha256(raw).hexdigest()==a.PIN)
    events = a.parse(json.loads(raw))
    prev = json.loads(Path(__file__).with_name("admission.json").read_bytes())
    rows = {}
    for scope in ("local","domain","all"):
        for scale in ("five","full","none"):
            key = scope+"/"+scale
            old = prev["limits"][key]
            full,_ = solve(events,scope,scale)
            safe,_ = solve(events,scope,scale,True)
            check(full["limits"][0]==old[2] and full["limits"][3]==old[1])
            check(all(x<=y for x,y in zip(safe["limits"],full["limits"],strict=True)))
            check(len(full["ids"])==old[0])
            ids = forward(events,scope,scale)
            net = measure(events,ids)
            domain = {}
            for name in a.AREAS:
                pair = [(e,k) for e,k in zip(events,ids,strict=True) if e.domain==name]
                domain[name] = measure(*zip(*pair,strict=True))
            check(net==[list(map(sum,zip(*x,strict=True))) for x in zip(*domain.values(),strict=True)])
            baseline = measure(events,a.online(events,scope,scale))
            check(baseline[2][0]==prev["online"][key]["all"][5])
            ok = min(net[2])>0 and all(min(v[2])>=0 for v in domain.values())
            rows[key] = dict(fixed=full,protect=safe,forward=net,per_domain=domain,old=baseline,passed=ok)
    return dict(rows=rows,primary=rows["domain/five"]["passed"],settlement=False)


if __name__=="__main__":
    print(json.dumps(report(sys.argv[1]),sort_keys=True,separators=(",",":")))
