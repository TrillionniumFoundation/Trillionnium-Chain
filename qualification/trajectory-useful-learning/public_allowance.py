"""Distinct coverage for a fixed observable panel of first-positive time brackets."""
import csv
from fractions import Fraction as F
from hashlib import sha1
from io import StringIO
from itertools import combinations
import json
from math import comb
import subprocess as sp
import sys

REV = "4b4924dd63fc90cfe5381c99136fb17570426023"
BLOB = "dacba1b93a17bbbb3d1f08d99f66036fd3e57ba5"
NAME = "tests/experiments/v10b_confirmation_clocks/records/positions.tsv"
HEAD = "study trial inclusion block sixth block_ready start creation ready after_sixth ready8".split()
HEIGHTS = tuple(129+16*i+j for i in range(5) for j in range(10))
TRIALS = tuple((k,i) for k,n in (("timed",9),("pinned",8),("change",8)) for i in range(n))


def check(flag,why):
    if not flag:
        raise ValueError(why)


def source(trees,objects):
    def git(where,*args):
        return sp.check_output(["git","--no-lazy-fetch","-C",str(where),*args])
    check(git(trees,"rev-parse",REV+":"+NAME).decode().strip()==BLOB,"tree")
    b = git(objects,"cat-file","blob",BLOB)
    check(sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==BLOB,"blob")
    return b.decode("ascii")


def read(body):
    lines = csv.reader(StringIO(body),delimiter="\t")
    check(next(lines,None)==HEAD,"header")
    table = {}
    for row in lines:
        check(len(row)==len(HEAD),"fields")
        k,j,h,*s = row
        key = ((k,int(j)),int(h))
        check(key not in table and key[0] in TRIALS and key[1] in HEIGHTS,"index")
        check(all(v in ("0","1","2") for v in s),"status")
        own,six,block,start,created,ready,after,eight = map(int,s)
        check(start>=created>=ready>=eight and ready>=after,"clock order")
        table[key] = ready,eight
    check(len(table)==len(TRIALS)*len(HEIGHTS),"missing")
    return table


def masks(rows,keys,limit):
    return [tuple(sum(1<<j for j,h in enumerate(HEIGHTS) if rows[k,h][t]<=limit)
                  for t in range(2)) for k in keys]


def average(freq,n,k):
    total = comb(n,k)
    return F(sum(total-comb(n-z,k) for z in freq),total)


def frontier(records):
    # Each (count6,count8) maps to multiplicity and first subset in input order.
    return [[*p,mult,list(witness)] for p,(mult,witness) in sorted(records.items())
            if not any(q!=p and q[0]>=p[0] and q[1]>=p[1] for q in records)]


def profile(bits,width,depth=5):
    n = len(bits)
    check(n and all(0<=a<=b<(1<<width) and not a&~b for a,b in bits),"nested deadlines")
    count = [[sum((pair[t]>>i)&1 for pair in bits) for i in range(width)] for t in range(2)]
    summaries = []
    for k in range(1,min(n,depth)+1):
        records = {}
        for choice in combinations(range(n),k):
            a = b = 0
            for j in choice:
                a |= bits[j][0]
                b |= bits[j][1]
            p = (a.bit_count(),b.bit_count())
            records.setdefault(p,[0,choice])[0] += 1
        total = comb(n,k)
        check(sum(v[0] for v in records.values())==total,"enumeration")
        metrics = []
        for t in range(2):
            mean = average(count[t],n,k)
            check(mean*total==sum(p[t]*v[0] for p,v in records.items()),"independent mean")
            low,high = min(p[t] for p in records),max(p[t] for p in records)
            sample = next((p,v[1]) for p,v in records.items() if p[t]==low)
            metrics.append(dict(worst=low,best=high,mean=str(mean),worst_pair=sample))
        summaries.append(dict(k=k,subsets=total,frontier=frontier(records),limits=metrics))
    support = [[sum(v>=k for v in col) for k in range(1,n+1)] for col in count]
    return dict(at_least=support,results=summaries)


def incremental(m,n,k):
    # Expected improvement over the uniformly first member of the same k trials.
    return (1-F(comb(n-m,k),comb(n,k))-F(m,n))/(k-1)


def marginal_limits(low,high,width,k,t):
    n = len(low)
    least = most = 0
    for h in range(width):
        a,b = [sum(x[t]>>h&1 for x in runs) for runs in (low,high)]
        values = [incremental(i,n,k) for i in range(a,b+1)]
        least += min(values)
        most += max(values)
    return (str(least),str(most))


def analyze(rows):
    check([sum(x[0]==i for x in rows.values()) for i in range(3)]==[30,15,1205],"six")
    check([sum(x[1]==i for x in rows.values()) for i in range(3)]==[494,30,726],"eight")
    out = {}
    for name in ("all","timed","pinned","change"):
        trials = [p for p in TRIALS if name=="all" or p[0]==name]
        low,high = [masks(rows,trials,x) for x in (0,1)]
        lo,hi = [profile(x,50) for x in (low,high)]
        # For a uniform subset, use the same subset's first service as baseline.
        # Expected net extra coverage is the difference of the two expectations.
        bounds = []
        for k in range(2,6):
            fees = []
            for t in range(2):
                def value(obj,i):
                    return F(obj["results"][i-1]["limits"][t]["mean"])
                fees.append([str((value(p,k)-value(p,1))/(k-1)) for p in (lo,hi)])
            bounds.append(fees)
        out[name] = dict(trials=trials,definite=lo,possible=hi,endpoint_scenarios=bounds,
                         fees=[[marginal_limits(low,high,50,k,t) for t in range(2)] for k in range(2,6)])
    return dict(revision=REV,file=BLOB,heights=HEIGHTS,groups=out,authority=False,payment=False)


if __name__=="__main__":
    print(json.dumps(analyze(read(source(*sys.argv[1:]))),sort_keys=True,separators=(",",":")))
