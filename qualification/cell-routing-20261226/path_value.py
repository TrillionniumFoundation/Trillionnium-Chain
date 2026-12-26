"""Exact signed value of an ordered training path under three accounting conventions."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import sys

from replay import check

PIN = "84f10ddb44c1ab4666bca255f4630ca85f3dd761"
LOCK = {"route_results":"9cbf8c5b903d3cbd5110902a30cb31535000f49ee024b99c3c6bf90d91418768",
        "route_receipts":"cbe26a7e10b0c103c1c9dcb38f0e20503b373c3b37467d3e98397734d878e3fe"}
METHODS = ("prefix","withdraw","ordered_shapley")
METRICS = ("balanced","matched","perfect")
PEERS = "0123"


def read(folder,name):
    with (folder/(name+".json")).open("rb") as f:
        b = f.read(32769)
    check(len(b)<=32768 and sha256(b).hexdigest()==LOCK[name],"pinned aggregate")
    return json.loads(b,parse_float=F)


def keys(group):
    return {"".join(p) for n in range(1,4) for p in permutations(group,n)}


def validate(a,b):
    checks = b["transport"]
    check(set(a["hashes"])==keys(PEERS) and len(set(a["hashes"].values()))==40,"packet coverage")
    buf = json.dumps(a["hashes"],separators=(",",":"),sort_keys=True).encode()
    check(sha256(buf).hexdigest()==checks["packet_manifest"] and
          checks["jobs"]==44 and checks["device_runs"]==2,"receipt")
    size = 4+32+3+32+32+257*4+32
    check(a["bytes"]==dict(input=96*size,output=40*size,frame=size,readout=257*4),"size")
    check(a["local"]==dict(cold=40,withdrawals=72,survivors=12),"replay")
    check(len(a["results"])==4 and len(a["partition"]["peers"])==4,"recipients")
    for i,r in enumerate(a["results"]):
        p = a["partition"]["peers"][i]
        check(p["rank"]==i and all(r[k]==p[k] for k in ("positions","positive","dialogs")),"fold")
        check(set(r["per"])==keys(PEERS.replace(str(i),"")),"foreign states")
        z = r["positions"]-r["positive"]
        check(z>0 and r["positive"]>0 and r["pooled"]["empty"][:2]==[z,0],"empty")
        check(r["pooled"]["last"]==r["pooled"]["mean1"],"last overwrite")
        for v in [*r["per"].values(),*r["pooled"].values()]:
            check(len(v)==3 and all(type(t) is int and t>=0 for t in v),"counts")
            fp,fn,good = v
            miss = r["dialogs"]-good
            check(fp<=z and fn<=r["positive"] and 0<=miss<=fp+fn and
                  (miss==0)==(fp+fn==0) and good+fp+fn<=r["positions"],"episodes")
    check([sum(r[k] for r in a["results"]) for k in ("positions","positive","dialogs")]==
          [230,164,78],"population")


def gains(v0,v,metric):
    f,n,e = [v0[0]-v[0],v0[1]-v[1],v[2]-v0[2]]
    if metric=="balanced":
        return F(f,132)+F(n,328)
    if metric=="matched":
        return F(f+n)
    if metric=="perfect":
        return F(e)
    raise ValueError("metric")


def allocate(v,path):
    check(len(set(path))==len(path)>0,"ordered distinct players")
    m = {k:{} for k in METHODS}
    for j,p in enumerate(path):
        m["prefix"][p] = v[path[:j+1]]-v[path[:j]]
        m["withdraw"][p] = v[path]-v[path[:j]+path[j+1:]]
        m["ordered_shapley"][p] = F(0)
    def subsequence(active):
        return "".join(p for p in path if p in active)
    count = 0
    for insertion in permutations(path):
        count += 1
        active = set()
        old = v[""]
        for p in insertion:
            active.add(p)
            new = v[subsequence(active)]
            m["ordered_shapley"][p] += new-old
            old = new
    for p in path:
        m["ordered_shapley"][p] /= count
    for k in ("prefix","ordered_shapley"):
        check(sum(m[k].values())==v[path]-v[""],"efficient allocation")
    check(m["prefix"][path[-1]]==m["withdraw"][path[-1]],"last contributor")
    return m


def summarize(rows,metric):
    sums = {k:[F() for _ in PEERS] for k in METHODS}
    neg = dict.fromkeys(METHODS,0)
    full = F()
    different = opposite = excessive = deficient = 0
    by_order = [F() for j in range(6)]
    for i,d in enumerate(rows):
        base = d["pooled"]["empty"]
        v = {"":F(),**{path:gains(base,t,metric) for path,t in d["per"].items()}}
        for j,path in enumerate(sorted(p for p in v if len(p)==3)):
            fields = allocate(v,path)
            full += v[path]/6
            by_order[j] += v[path]
            for p in path:
                for k in METHODS:
                    sums[k][int(p)] += fields[k][p]/6
                    neg[k] += int(fields[k][p]<0)
                s,t = fields["prefix"][p],fields["withdraw"][p]
                different += int(s!=t)
                opposite += int(s*t<0)
            total = sum(fields["withdraw"].values())
            excessive += int(total>v[path])
            deficient += int(total<v[path])
    check(sum(sums["prefix"])==sum(sums["ordered_shapley"])==full,"additivity")
    return dict(average_gain=str(full),aligned=[str(v) for v in by_order],
                contributions={k:[str(x) for x in t] for k,t in sums.items()},
                withdrawal_sum=str(sum(sums["withdraw"])),negative=neg,different=different,opposite=opposite,
                over=excessive,under=deficient)


def main(folder):
    fits,proof = [read(folder,k) for k in LOCK]
    validate(fits,proof)
    rows = fits["results"]
    values = {k:summarize(rows,k) for k in METRICS}
    clip = []
    for row in rows:
        u = row["pooled"]
        a,b = u["mean1"],u["mean3"]
        clip.append([a[0]-b[0],b[1]-a[1],a[2]-b[2]])
    diff = [sum(z) for z in zip(*clip)]
    check(diff==[19,24,11],"pooled gap")
    # A fixed mix of majority3 and never, selected per entire dialogue.
    totals = {name:[sum(s) for s in zip(*(u["pooled"][name] for u in rows))]
              for name in rows[0]["pooled"]}
    # All unseen episodes need not have a call. Only the number of failed
    # dialogues can be bounded without additional per-episode evidence.
    lhs,rhs = totals["mean3"],totals["majority3"]
    def delta(n):
        return [n*lhs[0]-(n-1)*rhs[0],n*lhs[1]-(n-1)*rhs[1]-164,
                (n-1)*rhs[2]-n*lhs[2]]
    certificate = delta(30)
    check(min(certificate)>0,"uniform price witness")
    result = dict(sources=LOCK,hepta=PIN,metrics=values,mean1_to_mean3=clip,
                  pooled=totals,tried_39_of_40=delta(40),gain_times_thirty=certificate)
    print(json.dumps(result,sort_keys=True,indent=2))


if __name__=="__main__":
    main(Path(sys.argv[1]))
