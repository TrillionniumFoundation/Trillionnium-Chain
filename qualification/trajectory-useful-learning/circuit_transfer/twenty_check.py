"""Fixed-roster audit of the public two-phase, one-unreliable report protocol."""
import json
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from math import comb
from pathlib import Path
from struct import unpack
import sys

from cluster import P,Q,mass,UNIT,check


SOURCES = {"twenty":"e2c3c57742c82a30b341e01fda1d15b8ff977531f3e53110afde61c831d77da1",
           "history":"8636ce341044d9d0a83053bb65fe1200fb6d1a0f5ea1f4d1fc87cd811148a017",
           "future":"c431aa5bac41c327285d65061ec0df4a76438e66fc837d89c56153f5b68c4982"}
B = 4096
W = 46
LO = 3601
CUT = 450
HONEST = 19


def exact_pilot(n,threshold):
    # Binary unbiased histories by total and minimum group count.
    pending = Counter({(0,8):1})
    for _ in range(n):
        nxt = Counter()
        for (s,l),count in pending.items():
            for y in range(9):
                nxt[s+y,min(l,y)] += count*comb(8,y)
        pending = nxt
    check(sum(pending.values())==1<<(8*n))
    yes = sum(z for (s,l),z in pending.items() if s-l>=threshold)
    return F(yes,1<<(8*n))


def clip(x):
    return min(W,max(0,x-LO))


def dist(p):
    start,word = mass(B,p)
    z = [0]*(W+1)
    for i,x in enumerate(word,start):
        z[clip(i)] += x
    check(sum(z)==sum(word))
    return z


def powers(coef,n):
    a = [1]
    for _ in range(n):
        nxt = [0]*(len(a)+len(coef)-1)
        for i,x in enumerate(a):
            for j,y in enumerate(coef):
                nxt[i+j] += x*y
        a = nxt
    check(sum(a)==sum(coef)**n)
    return a


def low_after_max(x,n,cut):
    # Whole submeasure. For each possible maximum j, evaluate its own threshold.
    prior = []
    total = 0
    for j in range(len(x)):
        current = powers(x[:j+1],n)
        threshold = j+cut
        total += sum(current[threshold:])-sum(prior[threshold:])
        prior = current
    return F(total,UNIT**n)


def pilot_less(p,n,k):
    a,b = p.numerator,p.denominator
    return F(sum(comb(n,j)*a**j*(b-a)**(n-j) for j in range(k)),b**n)


def proof(ref):
    check(ref["p"]==str(P) and ref["q"]==str(Q))
    t = ref["sufficient"]
    check([t[k] for k in ("owners","b","clip","cut","pilot","full_pilot","retained_pilot")]==
          [20,B,[LO,LO+W],CUT,8,120,112])
    n = HONEST
    q = powers(dist(Q),n)
    lower = F(sum(q[CUT-W:]),UNIT**n)
    u = 1-F(sum(q[:CUT-W]),UNIT**n)
    # A retained version can only open if some honest block has positive weight.
    other = n*(1-F(sum(dist(F(1,2))[:1]),UNIT))
    bound = u+other
    false_floor = lower-pilot_less(Q,8*n,112)
    z = dist(P)
    before = F(sum(powers(z,n)[CUT+W:]),UNIT**n)
    sharp = low_after_max(z,n,CUT)
    fail = pilot_less(P,8*n,120)
    both = sharp-fail
    physical = 2*exact_pilot(n,104)
    coarse = 2*(1-pilot_less(F(1,2),8*n,104))
    full = 2*(1-pilot_less(F(1,2),8*n,112))
    unit = ref["unit"]
    check(full<=F(t["fair_continue_upper"],unit) and fail<=F(t["pilot_miss_upper"],unit))
    check(bound<=F(t["false_upper"],unit)<F(1,1000))
    check(sharp>=before>=F(t["power_before_pilot"],unit))
    check(both>=before-fail>=F(t["power_lower"],unit)>F(19,20))
    check(0<false_floor<bound and full<physical<coarse)
    return dict(false_floor=str(false_floor),false_upper=str(bound),full_fair=str(full),
                stop_fair_upper=str(coarse),stop_fair_exact=str(physical),
                formal_old=str(before),formal_new=str(sharp),pilot_miss=str(fail),
                power_lower=str(both),power_upper=str(sharp+1-F(sum(z),UNIT)**n))


def parse(frames,key):
    check(len(frames)==20 and len({len(y) for y in frames})==1)
    out = []
    for i,row in enumerate(frames):
        check(len(row) in (1,2))
        raw = [unpack("<IBBH",bytes.fromhex(w)) for w in row]
        a = raw[0][2]
        check(raw[0]==(key,i,a,65535) and a<=8)
        b = None
        if len(raw)==2:
            b = raw[1][3]
            check(raw[1]==(key,i,a,b) and a<=b<=a+4088)
        out.append((a,b))
    return out


def policy(rows):
    check(len(rows) in (19,20))
    y = sum(a for a,b in rows)
    k = len(rows)*8-40
    if y<k and 8*len(rows)-y<k:
        return 0
    if any(b is None for a,b in rows):
        return None
    pos = y>=k
    passed = sum(clip(b if pos else B-b) for a,b in rows)>=450
    return (4 if pos else -4) if passed else 0


def advance(rows):
    ys = sorted(x[0] for x in rows)
    return sum(ys[1:])>=112 or sum(ys[:-1])<=40


def stress(rows):
    tab = Counter()
    for j in range(20):
        for z in (0,1):
            data = list(rows)
            data[j] = (8*z,B*z if rows[j][1] is not None else None)
            for i in range(21):
                decision = policy([x for k,x in enumerate(data) if i!=k])
                tab[str(decision)] += 1
    check(sum(tab.values())==840)
    return dict(tab)


def inspect(h,f,index,name):
    x,y = h[name],f[name]
    a = parse(x["frames"],3500+index)
    go = advance(a)
    check(go==x["advance"]==(a[0][1] is not None))
    check(180*(1+go)==x["pipe_bytes"])
    check(stress(a)==x["sensitivity"])
    check(policy(a)==x["arms"]["primary"])
    for i in range(20):
        check(policy(a[:i]+a[i+1:])==x["arms"]["without_"+str(i)])
    for k,decision in x["arms"].items():
        check(y["choices"][k]==decision)
    m = x["meter"]
    check(m["attempts"]-m["failed"]==20*(B if go else 8))
    check(m["extra_calls"]==6*m["attempts"] and m["extra_calls"]+m["arrivals"]==m["total_calls"])
    scores = x["members"]
    check(sum(i["tasks"] for i in scores)==m["arrivals"])
    check(sum(i["at_zero"] for i in scores)==x["scores"]["adaptive"]["at_zero"])
    bad = [-i["at_zero"] for i in scores if i["at_zero"]<0]
    z = y["checked"]
    check(z["deliveries"]+z["delivery_failures"]==z["contexts"])
    for k,branch in y["distinct"].items():
        for stage in ("realized","panel","product"):
            u = branch[stage]
            check(abs(u["mean"]-u["cvar"]/4-(u["calls"]-1)/100-u["gain"])<1e-12)
            if k!="0":
                check(abs((u["calls"]-1)*f["cases"]-6*z["contexts"])<1e-7 or stage=="product")
                if stage=="realized":
                    check(u["completion"]*f["cases"]==z["deliveries"])
    primary = y["distinct"][str(policy(a))]
    return dict(name=name,choice=policy(a),stress=stress(a),advance=go,rows=m["attempts"]-m["failed"],
                arrivals=m["arrivals"],losing=len(bad),loss=str(F(sum(bad),3200)),
                received=z["deliveries"],panel=primary["panel"]["gain"],realized=primary["realized"]["gain"])


def run(root):
    data = {}
    for key,pin in SOURCES.items():
        buf = (root/(key+".json")).read_bytes()
        check(sha256(buf).hexdigest()==pin)
        data[key] = json.loads(buf)
    h,f = data["history"],data["future"]
    check(f["history"]==SOURCES["history"] and f["cases"]==32768 and f["seed"]!=h["seed"])
    check(h["simulated"] and f["simulated"] and not(h["production"] or f["payment"]))
    rows = [inspect(h,f,i,k) for i,k in enumerate(("normal","inverted","uninformative"))]
    return dict(inputs=SOURCES,bound=proof(data["twenty"]),audit=rows,accepted=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
