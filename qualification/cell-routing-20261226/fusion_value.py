"""Exact descriptive coalition accounting for a frozen six-view ensemble, never an award."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
from math import comb
from pathlib import Path
import json
import sys

from edit_game import equilibrium
from replay import check

COMMIT = "c01177f878e1d2086f53b48620e07361ff55c15c"
PIN = "932520a2f7c40144fc8c4b2c06389d1c23169283f2302e8d3dd12cc37dc387bb"
ARMS = ("closed","limited","vote","always")
N = 5
ALL = (1<<N)-1


def load(root):
    with (root/"fusion_results.json").open("rb") as f:
        raw = f.read(65537)
    check(len(raw)<=65536 and sha256(raw).hexdigest()==PIN,"source")
    return json.loads(raw,parse_float=F)


def validate(doc):
    check(doc["populations"]==dict(calls=13239,gated=15016,groups=4201,skips=29058,skip_ok=25580),"test set")
    gated = doc["populations"]["gated"]
    rows = doc["rows"]
    check(set(rows)==set(map(str,range(1,64))),"all coalitions")
    for k,t in rows.items():
        check(set(t)==set(ARMS)|{"reads"} and type(t["reads"]) is int and 0<=t["reads"]<=10867//3,"reads")
        for a in ARMS:
            h,w = t[a]
            check(type(h) is type(w) is int and 0<=w<=min(h,4201) and h<=11538,"scores")
        if int(k).bit_count()==1:
            check(t["limited"]==t["vote"],"one voter")
    for a in ARMS:
        edges = [(s,s|1<<i) for s in range(1,64) for i in range(6) if not (s>>i)&1]
        delta = [[q-p for p,q in zip(rows[str(s)][a],rows[str(t)][a],strict=True)] for s,t in edges]
        s = doc["summary"][a]
        check(len(delta)==186 and sum(x*y<0 for x,y in delta)==s["opposite"],"discordance")
        for i,metric in enumerate(("exact","perfect")):
            v = [t[i] for t in delta]
            check(s[metric]==dict(wins=sum(x>0 for x in v),ties=v.count(0),losses=sum(x<0 for x in v),
                                  best=max(v),worst=min(v)),"changes")
            for k in range(1,7):
                part = [v[a][i] for key,v in rows.items() if int(key).bit_count()==k]
                d = s["by_size"][str(k)]
                check(len(part)==d["n"]==comb(6,k) and
                      [min(part),str(F(sum(part),len(part))),max(part)]==d[metric],"summary")
    wire = doc["wire"]
    used = rows["63"]["reads"]
    check(wire["history"]==6*used,"history")
    for name,n in (("base",gated),("active",used)):
        t = wire[name]
        m = n*6
        check(t["events"]==n and m==t["member_rows"] and t["full64"]==m*8*38 and t["escapes"]==0,"wire")
        check(t["first"]==m*77 and t["tagged32"]==m*153 and t["second"]==t["control"]*76 and
              t["control"]==6*t["refine_events"] and t["refine_events"]==t["extra_gap"]+t["rank_uncertain"]<=n,
              "refinements")
    return [None]+[rows[str(i)] for i in range(1,64)]


def envelope(f):
    opt = f.copy()
    for i in range(N):
        for s in range(ALL+1):
            if s>>i&1:
                opt[s] = max(opt[s],opt[s^1<<i])
    return opt


def shares(f,i):
    """The first occurrence of a role in a uniform ordering of five or six registrations."""
    normal = copy = F()
    for s in range(ALL+1):
        if s>>i&1:
            continue
        k = s.bit_count()
        d = f[s|1<<i]-f[s]
        normal += F(d,N*comb(N-1,k))
        copy += F(2*d,(N+1)*comb(N,k))
    return normal,copy


def deficits(v,x):
    return [v[s]-sum(t for i,t in enumerate(x) if s>>i&1) for s in range(ALL+1)]


def certify(v,x,epsilon,dual):
    check(len(x)==N and min(x)>=0 and sum(x)==v[ALL] and max(deficits(v,x))==epsilon,"allocation")
    check(sum(dual.values())==1 and all(type(k) is int and 0<=k<=ALL and a>0 for k,a in dual.items()),"weights")
    # For any feasible allocation y the expected shortfall is >= E[v(S)] - v(N) max_i Pr(i in S).
    avg = sum(v[s]*a for s,a in dual.items())
    participation = [sum(a for s,a in dual.items() if s>>i&1) for i in range(N)]
    check(avg-v[ALL]*max(participation)==epsilon,"certificate gap")
    return avg,participation


def least_core(v):
    check(len(v)==1<<N and v[0]==0 and v[ALL]>=0,"normalization")
    cuts = [ALL]
    while True:
        p,z,d = equilibrium([[(v[ALL] if s>>i&1 else 0)-v[s] for s in cuts] for i in range(N)])
        x = [t*v[ALL] for t in p]
        gaps = deficits(v,x)
        s = max(range(ALL+1),key=gaps.__getitem__)
        if gaps[s]<=-z:
            break
        check(s not in cuts,"violated cut")
        cuts.append(s)
    dual = {k:t for k,t in zip(cuts,d,strict=True) if t}
    avg,part = certify(v,x,-z,dual)
    return dict(epsilon=str(-z),allocation=list(map(str,x)),average=str(avg),participation=list(map(str,part)),
                tight=[s for s,r in enumerate(gaps) if r==-z],dual={str(s):str(t) for s,t in dual.items()})


def summarize(v):
    p,q = zip(*(shares(v,i) for i in range(N)),strict=True)
    check(sum(p)==v[-1],"efficiency")
    second = []
    delta = []
    for s in range(ALL+1):
        absent = [1<<i for i in range(N) if not s>>i&1]
        delta.extend(v[s|i]-v[s] for i in absent)
        second.extend(v[s|i|j]-v[s|i]-v[s|j]+v[s] for i,j in combinations(absent,2))
    check(len(delta)==len(second)==80,"five roles")
    def signs(vec):
        return dict(up=sum(x>0 for x in vec),same=vec.count(0),down=sum(x<0 for x in vec),
                    low=min(vec),high=max(vec))
    return dict(values=v,full=v[-1],singleton=[v[1<<i] for i in range(N)],
                withdraw=[v[-1]-v[ALL^1<<i] for i in range(N)],edges=signs(delta),second=signs(second),
                shapley=list(map(str,p)),group_after_copy=list(map(str,q)),
                extra=[str(b-a) for a,b in zip(p,q,strict=True)],gap_shapley=str(max(deficits(v,p))),
                optimum=least_core(v))


def process(doc):
    rows = validate(doc)
    games = {}
    for a in ARMS:
        for i,name in enumerate(("exact","perfect")):
            base = rows[1][a][i]
            v = [rows[(s<<1)|1][a][i]-base for s in range(ALL+1)]
            w = envelope(v)
            games[a+"/"+name] = dict(reference=base,forced=summarize(v),optional=summarize(w),
                top=[k for k,x in enumerate(v) if x==w[ALL]])
    return dict(commit=COMMIT,pin=PIN,games=games)


if __name__=="__main__":
    print(json.dumps(process(load(Path(sys.argv[1]))),sort_keys=True,separators=(",",":")))
