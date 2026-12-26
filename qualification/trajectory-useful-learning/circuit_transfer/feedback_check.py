"""Verify the reported Q12 confidence boundary independently using integer powers."""
from hashlib import sha256
import json
from pathlib import Path
import sys

BLOCKS = "5eadad8bc6a9b57e2c8fd57a3f61e263075c133f8ad1baf039eb9b1a9a364fcc"
FIT = "aff23dccf64fc7f14e2aa6f16e7c711b0d21ae828d7b9b6cc5b232bcfb442e84"
BITS = 112
SIZE = 4096
LIMIT = 1440


def require(ok,tag):
    if not ok:
        raise ValueError(tag)


def multiply(x,y):
    # Bounds are (positive lower, positive upper, common shift).
    a,b,p = x
    c,d,q = y
    lo,hi = a*c,b*d
    shift = max(0,hi.bit_length()-BITS)
    return lo>>shift,-((-hi)>>shift),p+q+shift


def power(x,k):
    require(type(x)==type(k)==int and x>0 and 0<=k<=1048576,"power domain")
    v = (x,x,0)
    out = (1,1,0)
    while k:
        if k%2:
            out = multiply(out,v)
        v = multiply(v,v)
        k //= 2
    return out


def ge(x,p,y,q):
    left = x.bit_length()+p
    right = y.bit_length()+q
    if left!=right:
        return left>right
    return x<<max(0,p-q) >= y<<max(0,q-p)


def evidence(k,n,b,q):
    if b==0:
        return True
    if 100*b>=q*SIZE or b*n>k*SIZE:
        return False
    a,d = q*SIZE,(100-q)*SIZE
    h,r = 100*b,100*(SIZE-b)
    l,u,i = multiply(power(a,k),power(d,n-k))
    x,y,j = multiply(multiply(power(h,k),power(r,n-k)),(LIMIT,LIMIT,0))
    if ge(l,i,y,j):
        return True
    if not ge(u,i,x,j):
        return False
    return a**k*d**(n-k) >= LIMIT*h**k*r**(n-k)


def boundary(k,n,b):
    require(type(n)==type(k)==type(b)==int and 0<=k<=n<=1048576 and 0<=b<SIZE,"count domain")
    require(any(evidence(k,n,b,q) for q in range(85,91)),"unattained")
    require(not any(evidence(k,n,b+1,q) for q in range(85,91)),"not maximal")


def reader(folder,name,digest):
    raw = (Path(folder)/name).read_bytes()
    require(sha256(raw).hexdigest()==digest,name)
    return json.loads(raw)


def audit(blocks,report):
    require(report["source"]==BLOCKS and report["threshold"]==LIMIT and
            report["alpha"]=="1/20" and report["accepted"] is False,"identity")
    data = blocks["rows"]
    require(len(data)==16 and all(len(v)==64 for v in data),"input shape")
    require(blocks["private_sessions"] is False and blocks["completed"]==1048576,"simulation")
    members = {str(j):range(j) for j in (1,2,4,8,16)}
    members["minus0"] = range(1,16)
    require(set(members)==set(report["cohorts"]),"family")
    ends = {}
    comparisons = 0
    for name,peers in members.items():
        steps = report["cohorts"][name]["sequence"]
        require(len(steps)==64,"steps")
        t = [0]*4
        for j,record in enumerate(steps):
            for i in peers:
                v = data[i][j]
                require(len(v)==4 and all(type(x)==int for x in v) and
                        0<=v[0]<=v[1] and 0<=v[2]<=v[3] and v[1]+v[3]==1024,"counters")
                t = [x+y for x,y in zip(t,v)]
            a,n,b,m = t
            lower,point,lo0,lo1 = record
            require(all(type(x)==int for x in record) and lower==min(lo0,lo1),"per-sign minimum")
            require(point==(min(a*SIZE//n,b*SIZE//m) if min(n,m) else 0),"point estimate")
            boundary(a,n,lo0)
            boundary(b,m,lo1)
            comparisons += 2
        ends[name] = dict(trials=n+m,least_sign=min(n,m),lower=lower,point=point)
    return dict(prefix_bounds=comparisons,family_size=72,steps=64,final=ends,
                method="integer-product-intervals.1",conditional_error="1/20",
                independence_verified=False,real_feedback=False,eligible_for_payment=False)


def verify(folder):
    return audit(reader(folder,"calibrate_blocks.json",BLOCKS),reader(folder,"calibrate_result.json",FIT))


if __name__=="__main__":
    print(json.dumps(verify(sys.argv[1]),sort_keys=True,separators=(",",":")))
