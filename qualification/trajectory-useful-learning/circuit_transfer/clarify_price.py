"""Price restored A/B actions without the model or the original dynamic program."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys


PIN = "d3ec1d447e1da39d1cf888cb61b298ac722a319f7d7a3f06d332ac3fb44f4bf0"
HALF = F(1,2)
STOP = F(51,100)
FEE = F(1,10)


def check(flag):
    if not flag:
        raise ValueError("invalid exchanged panel")


def counts(m):
    check(type(m) is list and len(m)==3 and all(type(r) is list and len(r)==3 for r in m))
    check(all(type(n) is int and n>=0 for r in m for n in r))
    a,b,t = m
    check(a==[b[1],b[0],b[2]] and t[0]==t[1])
    k,r = divmod(sum(a),2)
    check(k>0 and not r and sum(t)==2*k)
    return k,a[0],a[1],t[0]


def valid(k,h,w,u):
    check(all(type(i) is int and i>=0 for i in (k,h,w,u)))
    check(k>0 and h+w<=2*k and u<=k)


def value(k,h,w,u,quality,fee=FEE):
    valid(k,h,w,u)
    check(type(quality) is F and type(fee) is F)
    check(HALF<=quality<=1 and 0<=fee<=1)
    v = max(STOP,quality-fee)
    return (h+u-v*(h+w+2*u))/(16*k)


def worst(k,h,w,u,omit):
    """Smallest effect with only aggregate data, after arbitrary family omissions."""
    valid(k,h,w,u)
    check(type(omit) is int and 0<=omit<k)
    size = k-omit
    return size,max(0,h-2*omit),min(w,2*size),min(u,size)


def price(m):
    k,h,w,u = counts(m)
    mass = h+w+2*u
    cut = str(F(h+u,mass)) if mass else None
    return dict(k=k,h=h,w=w,u=u,threshold=cut,
        gains={str(n):str(value(k,h,w,u,F(n or 10,20))) for n in (0,18,20)},
        floor=[str(value(*worst(k,h,w,u,r),F(1))) for r in range(k)])


def verify(path):
    b = Path(path).read_bytes()
    check(sha256(b).hexdigest()==PIN)
    data = json.loads(b)
    check(data["production"] is False)
    refs = data["labels"]["unknown"]
    scores = {}
    for t in ("0","1"):
        for arm in ("bp","write","cone"):
            for panel in ("exposed","fresh"):
                rec = data["models"][t][arm][panel]
                report = price(rec["service"])
                check(report["k"]==(8 if panel=="exposed" else 12))
                check(rec["accepted"]==2*sum(report[k] for k in ("h","w","u")))
                for phase,number in report["gains"].items():
                    delta = F(rec["grade"][phase]["net"])-F(refs[phase]["net"])
                    check(delta==F(number))
                scores["/".join((t,arm,panel))] = report
    return dict(scores=scores,pin=PIN,production=False)


if __name__=="__main__":
    print(json.dumps(verify(sys.argv[1]),sort_keys=True,separators=(",",":")))
