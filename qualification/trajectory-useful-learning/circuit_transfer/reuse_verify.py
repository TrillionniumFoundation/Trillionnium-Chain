"""Verify the integer boundary from witnesses alone, without optimizing a price."""
from fractions import Fraction as Q
from itertools import product
import json
from pathlib import Path
import sys

from reuse_fee import load,check,BUY,OUT,SIZES,WORST


def same(players,data):
    check(len(players)==len(data)==6 and all(a in BUY for a in players))


def compare(group,k,b,n,w,j):
    grade = sum(Q(a,4)*(x-y) for a,x,y in zip(w,group["p"][k],group["p"][b],strict=True))
    elapsed = group["time"][j]
    slope = Q(n*(elapsed[b]-elapsed[k])-elapsed["parent"],10**9*n)
    return grade,slope


def test_upper(groups,tv,bound):
    wts = [w for w in product(range(5),repeat=4)
           if sum(w)==4 and sum(abs(a-1) for a in w)<=2*tv]
    x = Q(bound["rate"])
    fee = Q(bound["fee"])
    n = bound["n"]
    check(x>=0 and fee>0 and type(n) is int and n>=1)
    same(bound["methods"],groups)
    lowest = None
    count = 0
    for g,k in zip(groups,bound["methods"],strict=True):
        for b,j,w in product(OUT,range(6),wts):
            a,m = compare(g,k,b,n,w,j)
            value = a+m*x
            check(value>=fee)
            lowest = value if lowest is None else min(lowest,value)
            count += 1
    check(lowest==fee)
    return count


def test_lower(groups,tv,n,statements):
    if n==0:
        check(not statements)
        return 0
    marker = Q(0)
    count = 0
    for low,high,(i,w,alt,j) in statements:
        check(type(i) is int and 0<=i<6 and type(j) is int and 0<=j<6 and alt in OUT)
        check(len(w)==4 and sum(w)==4 and all(type(x) is int and x>=0 for x in w)
              and sum(abs(v-1) for v in w)<=2*tv)
        a = Q(low)
        b = Q(high) if high is not None else None
        check(marker is not None and 0<=a<=marker and (b is None or b>marker))
        for k in BUY:
            delta,m = compare(groups[i],k,alt,n,w,j)
            check(delta+a*m<=0)
            check(m<=0 if b is None else delta+b*m<=0)
            count += 1
        marker = b
    check(marker is None)
    return count


def verify(data,report):
    check(not report["production"] and not report["payment"])
    check(set(report["cases"])=={f"{s}/{tv}" for s,tv in product(SIZES,WORST)})
    counts = [0,0]
    for key,record in report["cases"].items():
        size,tv = map(int,key.split("/"))
        rows = data[size]
        check([g["name"] for g in rows]==report["order"])
        check(record["lower"]==record["upper"]["n"])
        counts[0] += test_upper(rows,tv,record["upper"])
        counts[1] += test_lower(rows,tv,record["lower"]-1,record["exclusion"])
    return counts


if __name__=="__main__":
    receipt = json.loads(Path(__file__).with_name("reuse_bound.json").read_bytes())
    print(verify(load(Path(sys.argv[1])),receipt))
