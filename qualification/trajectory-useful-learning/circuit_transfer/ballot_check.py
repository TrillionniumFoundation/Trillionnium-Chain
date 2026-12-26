"""Reconstruct the single-output privacy experiment without importing any training code."""
from fractions import Fraction as Q
from functools import lru_cache
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import sys

DIGEST = "d1e414aadd5f5d1d4e728cd5708cd50a73f3a7e6f13bbb7317bdb77033e52933"
LEVELS = tuple(map(Q,("1","3/2","2","3","9","27")))
PAIRS = ("own-all","own-three","three-roles")
UNITS = ("component","episode")


def check(ok):
    if not ok:
        raise ValueError("inconsistent public evidence")


def extension(probability,r):
    # Upper envelope when BOTH Bernoulli outcomes must obey the same ratio.
    return min(r*probability,1-(1-probability)/r)


@lru_cache(None)
def bound(n,r):
    check(type(n) is int and n>=1 and r>=1)
    high = [Q(1,2),min(extension(Q(1,2),r),r/(r+1))]
    for i in range(2,n+1):
        high.append(min(extension(high[i-1],r),extension(high[i-2],r)))
    row = [1-p for p in high[:0:-1]]+high
    for j,x in enumerate(row):
        for y in row[max(j-2,0):j+3]:
            check(x<=r*y and 1-x<=r*(1-y))
    return tuple(row)


def trusted(counts,r):
    n = sum(counts)
    return bound(n,r)[n+counts[2]-counts[0]]


def multiply(left,right):
    values = [0]*(len(left)+len(right)-1)
    for i,x in enumerate(left):
        for j,y in enumerate(right):
            values[i+j] += x*y
    return values


@lru_cache(None)
def local(counts,r,fixed=None):
    a,b = r.numerator,r.denominator
    dist = [1]
    for j,n in enumerate(counts):
        u,v = ((b,a),(1,1),(a,b))[j]
        dist = multiply(dist,[comb(n,i)*u**i*v**(n-i) for i in range(n+1)])
    n = sum(counts)+int(fixed is not None)
    shift = fixed or 0
    total = sum(dist)
    check(total==(a+b)**(counts[0]+counts[2])*2**counts[1])
    scores = sum(q*(0 if 2*(i+shift)<n else 1 if 2*(i+shift)==n else 2)
                 for i,q in enumerate(dist))
    return Q(scores,2*total)


def drop(counts,j):
    check(counts[j]>0)
    return tuple(v-int(i==j) for i,v in enumerate(counts))


def fill(t,j):
    return tuple(v+int(i==j) for i,v in enumerate(t))


def variants(cnt,name,mode):
    r = Q(3)
    policy = trusted if name=="central" else local
    original = policy(cnt,r)
    yield original
    for j,n in enumerate(cnt):
        if not n:
            continue
        rest = drop(cnt,j)
        for k in range(3):
            p = policy(fill(rest,k),r)
            check(max(p,original)<=r*min(p,original))
            check(max(1-p,1-original)<=r*min(1-p,1-original))
            if mode=="withdraw" and k==1 or mode=="substitute" and name=="central":
                yield p
        if mode=="substitute" and name=="local":
            yield local(rest,r,0)
            yield local(rest,r,1)


def laws(counts):
    check(len(counts)==3 and all(type(v) is int and v>=0 for v in counts))
    diff = counts[2]-counts[0]
    values = {"clear":Q(int(diff>0)) if diff else Q(1,2)}
    for r in LEVELS:
        values["central/"+str(r)] = trusted(counts,r)
        values["local/"+str(r)] = local(counts,r)
    return values


def evaluate(rows,which,unit):
    left,right = which.split("-")
    result = {}
    ranges = {}
    for row in rows:
        h = row["choices"][which][unit]
        counts = tuple(h["counts"])
        check(sum(counts)=={"airline":{"component":7,"episode":36},
                            "retail":{"component":9,"episode":84}}[row["domain"]][unit])
        expected = laws(counts)
        check({k:str(v) for k,v in expected.items()}==h["select"])
        a,b = ({k:Q(v) for k,v in row["quality"][who].items()} for who in (left,right))
        check(set(a)==set(b)=={"balanced","tools","hits","false_tool"})
        delta = b["balanced"]-a["balanced"]
        expected.update(baseline=Q(0),proposal=Q(1),oracle=Q(int(delta>0)) if delta else Q(1,2))
        for code,p in expected.items():
            totals = result.setdefault(code,dict.fromkeys((*a,"choose","wrong","regret"),Q(0)))
            for key in a:
                weight = 1 if key in ("hits","false_tool") else len(rows)
                totals[key] += ((1-p)*a[key]+p*b[key])/weight
            totals["choose"] += p
            totals["wrong"] += p*int(delta<0)+(1-p)*int(delta>0)
            totals["regret"] += (max(a["balanced"],b["balanced"])-a["balanced"]-p*delta)/len(rows)
        for method in ("central","local"):
            for mode in ("withdraw","substitute"):
                name = method+"/"+mode
                options = list(variants(counts,method,mode))
                val = ranges.setdefault(name,dict(lower=Q(),false_high=Q(),max_span=Q(),checks=0))
                val["lower"] += min((1-p)*a["balanced"]+p*b["balanced"] for p in options)/len(rows)
                val["false_high"] += max((1-p)*a["false_tool"]+p*b["false_tool"] for p in options)
                val["max_span"] = max(val["max_span"],max(options)-min(options))
                val["checks"] += len(options)
    return result,ranges


def strings(value):
    if isinstance(value,dict):
        return {k:strings(v) for k,v in value.items()}
    return str(value) if isinstance(value,Q) else value


def run(path):
    raw = path.read_bytes()
    check(sha256(raw).hexdigest()==DIGEST)
    x = json.loads(raw)
    check(x["public_simulation"] is True and x["release"] is False)
    rows = x["folds"]
    check(len(rows)==8 and sum(r["positions"] for r in rows)==3914)
    output = dict(source=DIGEST,comparisons={},probabilities=0,expectations=0,accept=False)
    for pair in PAIRS:
        for unit in UNITS:
            key = pair+"/"+unit
            values,ranges = evaluate(rows,pair,unit)
            check(strings(values)==x["summary"][key])
            output["probabilities"] += (2*len(LEVELS)+1)*len(rows)
            output["expectations"] += sum(len(r) for r in values.values())
            output["comparisons"][key] = dict(reference=values["baseline"]["balanced"],
                                             central=values["central/3"]["balanced"],
                                             local=values["local/3"]["balanced"],extremes=ranges)
    check(set(output["comparisons"])==set(x["summary"]))
    return strings(output)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
