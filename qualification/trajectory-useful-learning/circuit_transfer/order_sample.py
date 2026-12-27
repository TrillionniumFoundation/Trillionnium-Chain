"""Check one-sided utility for a uniformly audited finite log. Simulation and verifier separated."""
from collections import Counter
from functools import lru_cache
from fractions import Fraction as F
from hashlib import sha256
from itertools import accumulate,permutations
from math import comb
from pathlib import Path
import json
import sys

SOURCE = "335327a9795f060b5875751ba808b978b87ad62cee871258f54be9c5c7fb886c"
RUN = "abe24555d265aecd8f5c13218dc3d84e4d708dc5ea8eefe89b7f8547ea9dde14"
NAMES = ("local","shared","past")
DENOMS = (4,8,2)


def check(v):
    if not v:
        raise ValueError("inconsistent audit inputs")


@lru_cache(maxsize=200000)
def lower(total,k,h):
    """Smallest possible total with P(observe >=h | k) strictly above 1/20."""
    check(all(type(z) is int for z in (total,k,h)) and 0<=h<=k<=total)
    if h==0:
        return 0
    denom = comb(total,k)
    left,right = h,total-k+h
    while left<right:
        mid = (left+right)//2
        tail = sum(comb(mid,j)*comb(total-mid,k-j) for j in range(h,min(k,mid)+1))
        if 20*tail>denom:
            right = mid
        else:
            left = mid+1
    return left


def bound(lengths,k,h):
    """Deployment-side arithmetic needs just the proposed lengths and aggregate audit counts."""
    check(all(type(n) is int and n>0 for n in lengths))
    size = len(lengths)
    kept = size-k
    wins = lower(size,k,h)-h
    check(0<=wins<=kept)
    return sum(sorted(lengths)[:wins])-2*(kept-wins)


def subsets(amounts):
    # Only the design-time simulator sees the sorted lengths of actual successful handoffs.
    states = Counter({(0,0):1})
    for length,count in sorted(Counter(amounts).items()):
        out = Counter()
        for (n,v),copies in states.items():
            for j in range(count+1):
                out[n+j,v+length*j] += copies*comb(count,j)
        states = out
    parts = [Counter() for _ in range(len(amounts)+1)]
    for (n,v),copies in states.items():
        parts[n][v] = copies
    for j,part in enumerate(parts):
        check(sum(part.values())==comb(len(amounts),j))
    return parts


def evaluate(rows):
    check(all(len(z)==3 and all(type(a) is int and a>=0 for a in z) for z in rows))
    check(all(n>0 and a+b>0 for n,a,b in rows) and [r[0] for r in rows]==sorted(set(r[0] for r in rows)))
    lengths = [n for n,a,b in rows for _ in range(a+b)]
    successes = [n for n,a,b in rows for _ in range(b)]
    total,wins = len(lengths),len(successes)
    losses = total-wins
    paid = sum(successes)
    # Index by number of retained (unaudited) successes and retained failures.
    metrics = [[0]*7 for _ in range(total+1)]
    for r,distribution in enumerate(subsets(successes)):
        for f in range(losses+1):
            k,h = total-r-f,wins-r
            value = bound(lengths,k,h)
            m = metrics[k]
            c = comb(losses,f)
            for v,count in distribution.items():
                score = v-2*f
                weight = count*c
                quantities = [1,int(value>0),int(score>0),int(value>0 and score<=0),
                              int(score<value),score,score if value>0 else 0]
                for i,x in enumerate(quantities):
                    m[i] += weight*x
    for k,z in enumerate(metrics):
        check(z[0]==comb(total,k) and z[3]<=z[4] and z[4]*20<=z[0])
    def prob(denom):
        # Each specific subset of k selected cases has mass (d-1)^(N-k)/d^N.
        num = [sum(z[i]*(denom-1)**(total-k) for k,z in enumerate(metrics)) for i in range(7)]
        check(num[0]==denom**total)
        vals = [F(x,num[0]) for x in num[1:]]
        check(vals[4]==F(denom-1,denom)*(paid-2*losses))
        return [str(v) for v in vals]
    return dict(counts=[total,wins,losses,paid,paid-2*losses],rates={str(d):prob(d) for d in DENOMS})


def source(folder):
    def read(name,pin):
        raw = (Path(folder)/name).read_bytes()
        check(sha256(raw).hexdigest()==pin)
        return json.loads(raw)
    tables = read("order_lengths.json",SOURCE)
    summary = read("order_censor.json",RUN)["orders"]
    check(sorted(tables)==sorted(summary)==["".join(x) for x in permutations("0123")])
    return tables,summary


def report(folder):
    tables,base = source(folder)
    data = {}
    for order,streams in tables.items():
        check(set(streams)==set(NAMES))
        data[order] = {}
        for name,rows in streams.items():
            detail = evaluate(rows)
            check(detail["counts"]==base[order]["stop"][name]["all"][2:7])
            data[order][name] = detail
    summary = {}
    for name in NAMES:
        for d in DENOMS:
            rates = [[F(x) for x in group[name]["rates"][str(d)]] for group in data.values()]
            summary[name+"/"+str(d)] = dict(max_pass=str(max(row[0] for row in rates)),
                  eligible=sum(5*row[0]>=4 for row in rates),any_pass=sum(row[0]>0 for row in rates),
                  max_false=str(max(row[2] for row in rates)),max_miss=str(max(row[3] for row in rates)))
    wire = json.dumps(data,sort_keys=True,separators=(",",":")).encode()
    return dict(primary=data["0123"]["shared"],cases=data["0123"],summary=summary,
                per_order_sha256=sha256(wire).hexdigest(),actual_sampling=False,settlement=False)


if __name__=="__main__":
    print(json.dumps(report(sys.argv[1]),sort_keys=True,separators=(",",":")))
