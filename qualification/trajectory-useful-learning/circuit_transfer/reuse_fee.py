"""Exact common fee envelopes on previously scored, public simulation panels."""
from fractions import Fraction as Q
from hashlib import sha1,sha256
from itertools import product
import json
from pathlib import Path
import sys

BLOBS = {
    "reuse_base.json":"6241388c88aa9be968390bddca8eb1297d69cf16",
    "reuse_fit.json":"b34a0b35accebfd9ca80d49d0163cd15e5edc344",
    "reuse_score.json":"a6bcbc301a5592c776f62c018509eedbde9dfa31",
    "reuse_clock.json":"5e93a10329dfed2510cd8a9a2bb52d8170460958"}
BUY = ("copy","hidden","skip","frozen","warm")
OUT = ("stop","raw","random","fresh")
PATHS = BUY+("dev",)
SIZES = (8,32,128)
WORST = (0,1,3)  # quarters of total variation
USES = (1,128,0)  # zero means a sunk cost
MAIN = (128,1,1)


def check(ok):
    if not ok:
        raise ValueError("invalid receipt or fee certificate")


def read(folder,name):
    b = (folder/name).read_bytes()
    check(sha1(b"blob %d\0"%len(b)+b).hexdigest()==BLOBS[name])
    return json.loads(b)


def load(folder):
    a,b,s,c = [read(folder,n) for n in BLOBS]
    check(len(a)==6 and len(b)==18 and len(s["items"])==72)
    check(not c["production"] and not s["production"] and len(c["data"])==6)
    data = {}
    for size in SIZES:
        entries = []
        for key in sorted(a):
            p = key+"/"+str(size)
            records = b[p]["paths"]
            check(set(records)==set(BUY+OUT[1:]))
            for k,v in records.items():
                choice = max(v["dev"],key=lambda it:Q(it[1]))
                check(choice==[v["chosen"],v["score"]])
            pick = max(BUY,key=lambda k:Q(records[k]["score"]))
            scores = {"stop":(Q(0),)*4}
            for k in records:
                test = [s["items"][p+"/"+i] for i in "abcd"]
                raw = [Q(t["score"][k][0]) for t in test]
                check(all(0<=x<=1 for x in raw))
                check(sum(raw)/4==Q(s["summary"][str(size)]["blocks"][key][k]))
                scores[k] = tuple(raw)
            runs = []
            for j,row in enumerate(c["data"]):
                times = row["groups"][key]
                units = {k:v[0] for k,v in times["children"][str(size)].items()}
                units["parent"] = times["parent"][0]
                check(j==row["turn"] and set(units)==set(BUY+OUT[1:]+("parent",)))
                check(all(type(z) is int and z>0 for z in units.values()))
                units["stop"] = 0
                runs.append(units)
            entries.append(dict(name=key,dev=pick,p=scores,time=runs))
        data[size] = entries
    return data


def moved(delta,tv):
    check(len(delta)==4 and tv in WORST)
    idx = sorted(range(4),key=lambda j:delta[j])
    w = [1]*4
    for j in range(tv):
        w[idx[-j-1]] -= 1
        w[idx[0]] += 1
    return sum(p*q for p,q in zip(w,delta,strict=True))/4,w


def lines(group,method,tv,uses):
    chosen = group["dev"] if method=="dev" else method
    check(chosen in BUY and uses in USES)
    bound = []
    for base in OUT:
        delta = [x-y for x,y in zip(group["p"][chosen],group["p"][base],strict=True)]
        value,weights = moved(delta,tv)
        costs = [Q(r[base]-r[chosen])-(Q(r["parent"],uses) if uses else 0) for r in group["time"]]
        slope = min(costs)/10**9
        bound.append((value,slope,[group["name"],chosen,base,weights,costs.index(min(costs))]))
    return bound


def envelope(edges):
    # Start at zero and jump to the earliest intersection with a smaller slope.
    # The right derivative of a minimum is the least active slope.
    x = Q(0)
    while True:
        fee = min(b+m*x for b,m,_ in edges)
        active = [i for i,(b,m,_) in enumerate(edges) if b+m*x==fee]
        low = min(active,key=lambda i:edges[i][1])
        high = max(active,key=lambda i:edges[i][1])
        slope = edges[low][1]
        if slope<=0:
            break
        x += min((b+m*x-fee)/(slope-m) for b,m,_ in edges if m<slope)
    check(x>=0 and (x==0 or edges[high][1]>=0))
    support = [low] if x==0 or slope==0 else [high,low]
    positive = None
    if fee>0:
        zero = min(b for b,_,_ in edges)>0
        left = max([Q(0)]+[-b/m for b,m,_ in edges if m>0])
        right = min(-b/m for b,m,_ in edges if m<0)
        check(left<=x<right and (zero or left<x))
        positive = [str(left),zero,str(right)]
    return dict(fee=str(fee),rate=str(x),support=[edges[i][2] for i in support],interval=positive)


def verify(edges,result):
    fee,x = Q(result["fee"]),Q(result["rate"])
    check(x>=0 and all(fee<=b+m*x for b,m,_ in edges))
    support = result["support"]
    check(1<=len(support)<=2)
    witness = {tuple(info[0:3]):(b,m,info) for b,m,info in edges}
    slopes = []
    for info in support:
        b,m,row = witness[tuple(info[:3])]
        check(row==info and b+m*x==fee)
        slopes.append(m)
    check(min(slopes)<=0 and (x==0 or max(slopes)>=0))
    window = result["interval"]
    check((window is not None)==(fee>0))
    if window is not None:
        a,closed,b = Q(window[0]),window[1],Q(window[2])
        check(0<=a<=x<b and (closed or a<x))
        check(min(c+m*b for c,m,_ in edges)==0)
        at = min(c+m*a for c,m,_ in edges)
        check((a==0 and at>0) if closed else at==0)
    return fee


def wire(value):
    return json.dumps(value,separators=(",",":"),sort_keys=True)


def run(folder,detailed=False):
    records = load(folder)
    report,summary = {},{}
    for size,tv,uses in product(SIZES,WORST,USES):
        groups = records[size]
        case = f"{size}/{tv}/{uses}"
        report[case],summary[case] = {},{}
        for method in PATHS:
            bounds = [lines(g,method,tv,uses) for g in groups]
            local = [envelope(edges) for edges in bounds]
            best = [verify(e,r) for e,r in zip(bounds,local,strict=True)]
            all_edges = sum(bounds,[])
            shared = envelope(all_edges)
            fee = verify(all_edges,shared)
            check(fee<=min(best))
            report[case][method] = dict(shared=shared,local=local)
            summary[case][method] = [sum(a>0 for a in best),str(fee)]
    primary = "/".join(map(str,MAIN))
    return dict(cases=report if detailed else {primary:report[primary]},
                digest=sha256(wire(report).encode()).hexdigest(),total=len(report)*len(PATHS)*7,
                order=[g["name"] for g in records[128]],summary=summary,
                picked={str(k):[g["dev"] for g in groups] for k,groups in records.items()},
                payment=False,production=False)


if __name__=="__main__":
    print(wire(run(Path(sys.argv[1]),"--full" in sys.argv[2:])))
