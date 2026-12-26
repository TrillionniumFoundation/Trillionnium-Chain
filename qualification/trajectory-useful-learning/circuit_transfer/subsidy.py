"""A four-member cooperative game on fixed public model scores. No ledger writes."""
from functools import lru_cache
from fractions import Fraction as Q
from hashlib import sha1
from itertools import combinations, product
from math import lcm
import json
from pathlib import Path
import sys

BLOBS = {
    "symbol_receipt.json":"6ae1b5f7f96b58a2d119ddd0a91e407881965778",
    "symbol_lock.json":"c458ccd05d2b44b054082cefd77dff9e6ece223d",
    "symbol_score.json":"84c326ef688d734898fd97fd706d0c61e5bfbffa",
}
SINGLE = (1,2,4,8)
ALL = tuple(range(1,16))
GROUPS = (SINGLE+(15,),ALL)
ENV = ("equal","fixed","a","b","c","d")


def check(outcome):
    if not outcome:
        raise ValueError("invalid data or coalition witness")


def read(folder,name):
    b = (folder/name).read_bytes()
    check(sha1(b"blob %d\0"%len(b)+b).hexdigest()==BLOBS[name])
    return json.loads(b)


def load(folder):
    raw = read(folder,"symbol_receipt.json")["records"]
    lock = read(folder,"symbol_lock.json")
    score = read(folder,"symbol_score.json")
    panels = score["panels"]
    check(len(raw)==96 and len(panels)==4 and len(lock)==180)
    sizes = {tuple(x["key"][:3]):x["n"] for x in raw}
    check(len(sizes)==96 and sum(sizes.values())==11352)
    check([v["corpus"]["n"] for v in panels]==[13759,9730,15037,10637])
    output = {}
    for fold,bands in product(range(6),(1,4)):
        data = {}
        for m in ALL:
            k = "%d/%d/%d"%(fold,bands,m)
            count = sum(sizes[fold,i,j] for i in range(4) if m&(1<<i) for j in range(bands))
            check(lock[k]["n"]==count and lock[k]["residual"]<=2**36)
            v = []
            for item in panels:
                p,h,up,down,n = item["result"][k]
                full = item["result"]["%d/%d/15"%(fold,bands)]
                check(0<=Q(p)<=1 and full[4]==n and 0<=down<=h and 0<=up<=n-h
                      and h+up-down==full[1])
                v.append(Q(p))
            data[m] = tuple(v)
        output[fold,32*bands] = data
    return output


def constraints(data,mode):
    b = {}
    for m in ALL:
        gaps = [Q(m.bit_count())*(p-q) for p,q in zip(data[m],data[15],strict=True)]
        if mode=="fixed":
            b[m] = max(gaps)
        elif mode=="equal":
            b[m] = sum(gaps)/4
        else:
            b[m] = gaps["abcd".index(mode)]
    check(b[15]==0)
    return b


def members(x,m):
    return sum(v for i,v in enumerate(x) if m>>i&1)


def verify(b,group,t,prices):
    check(len(t)==4 and all(type(x) is Q for x in t))
    check(all(m in group and type(p) is Q and p>0 for m,p in prices.items()))
    check(all(members(t,m)>=b[m] for m in group))
    for i in range(4):
        check(sum(v for m,v in prices.items() if m>>i&1)==1)
    check(sum(t)==sum(p*b[m] for m,p in prices.items()))
    return sum(t)


def det(a):
    if len(a)==1:
        return a[0][0]
    return sum((-1)**i*q*det([r[:i]+r[i+1:] for r in a[1:]])
               for i,q in enumerate(a[0]) if q)


@lru_cache(None)
def bases(group):
    choices = []
    for subset in combinations(group,4):
        a = [[int(m>>i&1) for i in range(4)] for m in subset]
        d = det(a)
        if d==0:
            continue
        # adjugate with positive denominator
        adj = [[(-1)**(i+j)*det([r[:i]+r[i+1:] for r in a[:j]+a[j+1:]])*
                (1 if d>0 else -1) for j in range(4)] for i in range(4)]
        lam = tuple(map(sum,zip(*adj)))
        if min(lam)>=0:
            choices.append((subset,abs(d),adj,lam))
    return choices


def dot(x,y):
    return sum(a*b for a,b in zip(x,y,strict=True))


def solve(b,group=ALL):
    den = lcm(*(b[m].denominator for m in group))
    rhs = {m:int(b[m]*den) for m in group}
    for subset,d,adj,lam in bases(group):
        selected = [rhs[m] for m in subset]
        nums = [dot(r,selected) for r in adj]
        if any(members(nums,m)<d*rhs[m] for m in group):
            continue
        t = [Q(v,d*den) for v in nums]
        prices = {m:Q(v,d) for m,v in zip(subset,lam,strict=True) if v}
        total = verify(b,group,t,prices)
        return dict(value=str(total),t=list(map(str,t)),
                    dual={str(m):str(v) for m,v in prices.items()})
    raise ValueError("no exact certificate")


def run(folder):
    reports = {}
    for (fold,budget),data in load(folder).items():
        blocks = {}
        for mode in ENV:
            b = constraints(data,mode)
            all_members = solve(b)
            singles = solve(b,GROUPS[0])
            check(Q(singles["value"])==max(0,sum(b[i] for i in SINGLE))<=Q(all_members["value"]))
            blocks[mode] = dict(all=all_members,single=singles)
        for kind in ("all","single"):
            values = {k:Q(r[kind]["value"]) for k,r in blocks.items()}
            check(values["equal"]<=sum(values[k] for k in "abcd")/4<=
                  max(values[k] for k in "abcd")<=values["fixed"])
        reports["%d/%d"%(budget,fold)] = blocks
    return dict(records=reports,production=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
