"""Bound offline recovery from the producer's seven public aggregates only."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

from replay import check

REV = "20196c0dc8b86d4187a812764a3592533f1e6f3c"
PINS = {
    "offline1":"8ce129512f05e785801540a254ba2df33f40f2d60a312ccd363ee21dcda224d8",
    "offline2":"bc32cbad7001862efd9d3e642a37c6b9e805fafee43d2bc3abb930000399dc9e",
    "supplement1":"5ec71051505dafcb56604cf6a69fec9b13eae249db99ab64593438afa96fc6d4",
    "supplement2":"609192315691806e84d453627ba575ed6c1a5fba2fad2af35fb12cb8838e56ec",
    "reselect_fit1":"1c1cc6c78de0477ac9bc3f5043c466b35b414143d9bf5164aa4c4982c7a7e94d",
    "reselect_fit2":"464df0726f7d21b16b804660f4cc625857a29ea80ed376837baca9a7fa14d43c",
    "reselect_results":"ddd59ec808737a13c955af5cc4ce7d299609395279fd5ec1700ac95b99a6eef9"}
DOMAINS = ("airline","retail")


def read(root,k):
    with (root/(k+".json")).open("rb") as stream:
        raw = stream.read(16385)
    check(len(raw)<=16384 and sha256(raw).hexdigest()==PINS[k],"input version")
    return json.loads(raw)


def pair(root,name):
    one,two = [read(root,name+i) for i in ("1","2")]
    for d in DOMAINS:
        for x in (one,two):
            x[d].pop("ns")
    check(one==two,"repeat")
    return one


def observations(root):
    offline = pair(root,"offline")
    online = pair(root,"supplement")
    ref = pair(root,"reselect_fit")
    score = read(root,"reselect_results")
    check(score["pins"]==[PINS[f"reselect_fit{i}"] for i in (1,2)],"fit digests")
    groups = {}
    costs = {}
    for d in DOMAINS:
        a,b,c = offline[d],online[d],ref[d]
        sizes = a["initial"]
        check(len(sizes)==3 and sizes==[x["frame"]+x["side"] for x in b["base"]] and
              sum(sizes)==b["initial"] and all(x["side"]==168 for x in b["base"]), "starts")
        check([x["rows"] for x in b["base"]]==[x["rows"] for x in c["frames"]],"population")
        check(b["full"]==sum(x["frame"] for x in c["frames"]),"full")
        storage = traffic = 0
        for i in range(3):
            k = str(i)
            summary,rec = a["archive"][k],a["receipt"][k]
            co,fit,out = b["cases"][k],c["remove"][k],score[d][i]
            check(rec["mapped"]==fit["mapped"] and rec["new"]==fit["new"] and
                  rec["rows"]==fit["rows"]==out["remaining"] and out["identical_from_rows"] and
                  rec["rows"]==sum(x["rows"] for j,x in enumerate(c["frames"]) if j!=i),"receiver")
            check(co["matched"] and fit["changed"]==out["encoder_new"] in (0,1),"new bits")
            amount = summary["summary"]
            parts = summary["individual"]
            check(rec["kept"]==sum(sizes)-sizes[i]+amount and rec["files"]==2+int(bool(amount)),
                  "residual")
            check(co["response"]==sum(parts.values()) and co["required"]==len(parts) and
                  co["request"]==summary["requests"]==59*len(parts), "cost")
            storage += amount
            traffic += co["request"]+co["response"]
            if fit["changed"]:
                peers = set(range(3))-{i}
                check(d=="airline" and i in (0,1) and set(map(int,parts))==peers and
                      0<amount<sum(parts.values()) and rec["individual_bytes"]==
                      sum(sizes)-sizes[i]+sum(parts.values()), "membership")
                check(len(rec["controls"])==len(co["controls"])==3 and
                      all(x["refused"] for x in rec["controls"]) and
                      all(x["rejected"] and not x["zero_filled_exact"] for x in co["controls"])
                      and {tuple(x["kept"]) for x in rec["controls"]}=={(),*((p,) for p in peers)},
                      "incomplete evidence")
                groups[i] = (amount,{int(p):v for p,v in parts.items()})
            else:
                check(amount==0 and not parts and not rec["controls"] and not co["controls"],"empty")
        check(traffic==b["overhead"] and sum(sizes)+traffic==b["total"],"total")
        costs[d] = dict(base=sum(sizes),traffic=traffic,extra=storage,total=sum(sizes)+storage,
                        complete=b["full"])
    check(set(groups)=={0,1},"structure")
    return costs,groups


def choices(amount,parts):
    peers = frozenset(parts)
    yield 0,peers,"empty"
    for p in sorted(parts):
        yield parts[p],peers-{p},f"peer_{p}"
    yield sum(parts.values()),frozenset(),"both"
    yield amount,frozenset(),"sum"


def plans(groups):
    for a,b in product(*(choices(*groups[i]) for i in range(2))):
        yield a[0]+b[0],(a[1],b[1]),(a[2],b[2])


def dominates(one,two,criterion):
    a = sorted(map(len,one))
    b = sorted(map(len,two))
    if criterion=="minimum":
        return a[-1]<=b[-1]
    check(criterion=="mean","metric")
    # Both comparisons hold for independent p and the sharp joint lower bound.
    return (a[0]<=b[0] and a[1]<=b[1]) or (a==[0,2] and b==[1,1])


def availability(needed,p,independent):
    check(0<=p<=1,"probability")
    if independent:
        return p**len(needed)
    return max(F(0),1-len(needed)*(1-p))


def witness(p):
    # Source 2 online at the bottom of the unit interval. Others online at the top.
    points = sorted({F(0),p,1-p,F(1)})
    for a,b in zip(points,points[1:]):
        u = (a+b)/2
        yield b-a,frozenset(i for i in range(3) if (u<p if i==2 else u>=1-p))


def frontier(groups,metric):
    menu = sorted(plans(groups),key=lambda row:(row[0],row[2]))
    active = []
    last = None
    records = []
    for cost in sorted(set(v[0] for v in menu)):
        active.extend(v for v in menu if v[0]==cost)
        best = next(v for v in active if all(dominates(v[1],u[1],metric) for u in active))
        state = sorted(map(len,best[1]))
        if metric=="minimum":
            state = state[-1:]
        if last==state:
            continue
        last = state
        values = []
        for independent in (True,False):
            probs = [availability(group,F(1,2),independent) for group in best[1]]
            values.append(str((4+sum(probs))/6 if metric=="mean" else min(probs)))
        records.append(dict(bytes=cost,records=best[2],missing=list(map(len,best[1])),
                            half_independent=values[0],half_unrestricted=values[1]))
    return records


def verify(groups):
    count = 0
    menu = list(plans(groups))
    for i in range(65):
        p = F(i,64)
        law = list(witness(p))
        check(sum(w for w,_ in law)==1 and all(sum(w for w,s in law if k in s)==p
                                                for k in range(3)), "marginals")
        for _,needed,_ in menu:
            for peers in needed:
                check(sum(w for w,s in law if peers<=s)==availability(peers,p,False),
                      "simultaneous attainment")
                count += 1
    return count


def main(root):
    costs,groups = observations(root)
    result = dict(revision=REV,pins=PINS,cost=costs,layouts=len(list(plans(groups))),
                  individual_checks=verify(groups),mean=frontier(groups,"mean"),
                  minimum=frontier(groups,"minimum"))
    print(json.dumps(result,indent=2,sort_keys=True))


if __name__=="__main__":
    main(Path(sys.argv[1]))
