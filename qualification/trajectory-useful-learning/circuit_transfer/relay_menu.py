"""Recompute a laminar relay menu from observed packet lengths. No runtime integration."""
from fractions import Fraction as Q
from hashlib import sha1
import json
from pathlib import Path

PIN = "52684582f48adfed90137e3c05002566ee8cd14a"


def check(ok):
    if not ok:
        raise ValueError("relay budget mismatch")


def read(path):
    data = Path(path).read_bytes()
    check(sha1(b"blob %d\0"%len(data)+data).hexdigest()==PIN)
    return json.loads(data)


def menu(panel):
    parts = panel["baseline"]["payload"]
    check(len(parts)==16 and sum(parts)==panel["baseline"]["wire"])
    spans = {}
    for count in (16,8,4,2,1):
        group = panel["relay"][str(count)]
        step = 16//count
        up,rep = group["upper"],group["replace"]
        check(len(up)==count and len(rep)==16 and all(type(n) is int and n>0 for n in up))
        check(all(type(n) is int and (n>0 if step>1 else n==0) for n in rep))
        if step==1:
            check(up==parts)
        if step==2:
            check(rep==[parts[i^1] for i in range(16)])
        local = 0
        for j,upper in enumerate(up):
            i = j*step
            inner = sum(parts[i+1:i+step])
            spans[(i,step)] = upper,inner,rep[i:i+step]
            local += inner
        check(group["upper_sum"]==sum(up) and group["removal_sum"]==sum(rep))
        check(group["local"]==local and group["wire"]==local+sum(up))
    return spans


def splits(start,width):
    yield ((start,width),)
    if width>1:
        half = width//2
        for a in splits(start,half):
            for b in splits(start+half,half):
                yield a+b


def alternatives(panel,mode):
    check(mode in ("uniform","worst"))
    spans = menu(panel)
    options = {}
    for split in splits(0,16):
        check(sum(n for _,n in split)==16)
        label = "-".join(str(n) for _,n in split)
        upper,local,rep = zip(*(spans[s] for s in split))
        x = sum(rep,[])
        check(len(x)==16)
        rate = Q(sum(x),16) if mode=="uniform" else Q(max(x))
        options[label] = (Q(sum(upper)),Q(sum(local)),rate)
    check(len(options)==677)
    return options


def evaluate(line,x,y):
    a,b,c = line
    return a+x*b+y*c


def clip(poly,margin):
    # Retain the closed half-plane margin(point) >= 0.
    out = []
    a = poly[-1]
    u = margin(a)
    for b in poly:
        v = margin(b)
        if u*v<0:
            w = u/(u-v)
            out.append(tuple(i+(j-i)*w for i,j in zip(a,b)))
        if v>=0:
            out.append(b)
        u,a = v,b
    return out


def area(p):
    return abs(sum(a*d-b*c for (a,b),(c,d) in zip(p,p[1:]+p[:1])))/2


def regions(options,domain):
    # For identical planes keep a unique representative.
    unique = {}
    for k,v in options.items():
        unique.setdefault(v,k)
    order = sorted(unique,key=lambda v:4*v[0]+2*v[1]+2*v[2])
    for v,k in unique.items():
        poly = list(domain)
        for w in order:
            if v==w:
                continue
            gap = tuple(b-a for a,b in zip(v,w))
            if min(gap)>=0:
                continue
            poly = clip(poly,lambda p:evaluate(gap,*p))
            if not poly:
                break
        if poly and area(poly)>0:
            yield k,poly
