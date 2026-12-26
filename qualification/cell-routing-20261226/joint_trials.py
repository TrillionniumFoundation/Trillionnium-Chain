"""Independent enumeration of shared tree policies. No imports from the producer."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

SOURCE = "0c5deffc41925dd6c0853a7390b423e6084cb242"
FILES = {
    "whole_dev_airline.json": "6998f902d38a44361b4c14f2f5e85a79d344e8a57019743f951bbcac5ba3df32",
    "whole_dev_retail.json": "af6e9c7423c6bd6799747cc6c3ad45f0394f29dc10f4e535394493b22388f2e5",
    "whole_test_airline.json": "bb9cfac5dedcb690e9653828c269bb1c99f81757362c8ae7599547407042b480",
    "whole_test_retail.json": "ad150eb20a7236c708555f0d8b705ad5ea7e679d8fc9641dd0350f8e08d751b7",
    "support_airline.json": "a4c455275d4c5c1b1cba1b986dd02da7c1eee2c069dcf2a42432e975d917d990",
    "support_retail.json": "45b77435b875f8a3431f8d549c5319808a82915c5058216db468974097081dee",
    "split_device.json": "cdd3386a975305de66d6b41f3849b76793893db997bf8756f0837b4d923ddc30"
}
LIMIT = 15


def check(ok,why):
    if not ok:
        raise ValueError(why)


def serial(x):
    return json.dumps(x,sort_keys=True,separators=(",",":")).encode()


def subsets(items):
    for k in range(len(items)+1):
        yield from combinations(items,k)


def ends(opened):
    return ({1}|{j for i in opened for j in (2*i,2*i+1)})-set(opened)


def plans(branches):
    check(len(branches)<=LIMIT and list(branches)==sorted(set(branches)),"size")
    check(all(type(i) is int and 1<=i<=15 and (i==1 or i//2 in branches) for i in branches),
          "branches")
    return sorted(c for c in subsets(branches) if all(i==1 or i//2 in c for i in c))


def validate(s,branches,groups):
    nodes = set(branches)|ends(branches)
    bits = sum(1<<j for j in nodes)
    check(s["groups"]==groups and type(s["divisor"]) is int and s["divisor"]>0,"groups")
    check(set(s["nodes"])==set(map(str,nodes)),"nodes")
    check(all(type(m)==type(n)==int and n>0 and m&~bits==0 for m,n in s["items"]),"mask")
    check(sum(v for _,v in s["items"])==4*groups and
          s["items"]==[list(v) for v in sorted(dict(s["items"]).items())],"mass")
    for j in nodes:
        n,h,w = s["nodes"][str(j)]
        check(all(type(v) is int for v in (n,h,w)) and 0<=h<=n and 0<=w<=s["divisor"]
              and (h==0)==(w==0),"node counts")
        flaws = sum(v for m,v in s["items"] if m>>j&1)
        check(flaws<=n-h and bool(flaws)==bool(n-h),"error count")
        if j in branches:
            check(sum(s["nodes"][str(2*j+k)][0] for k in (0,1))==n,"flow")


def table(cuts,stats):
    out = {}
    for c in cuts:
        stop = ends(c)
        dead = sum(1<<i for i in stop)
        rows = []
        for panel in stats:
            correct = 4*panel["groups"]-sum(n for m,n in panel["items"] if m&dead)
            score = Fraction(sum(panel["nodes"][str(i)][2] for i in stop),panel["divisor"])
            work = sum((i.bit_length()-1)*panel["nodes"][str(i)][0] for i in stop)
            check(0<=score<=1,"score")
            rows.append([correct,str(score),work])
        out[c] = rows
    return out


def rank(board,step,full):
    def key(c):
        a = board[c]
        return (sum(u[0] for u in a),sum(Fraction(u[1]) for u in a),-len(c),tuple(-j for j in c))
    choices,counts = {},{}
    for count in range(1,len(full)+2):
        possible = [c for c in board if len(c)<count]
        accepted = [c for c in possible if all(v[0]>=u[0] for v,u in zip(board[c],board[()],strict=True))]
        choice = {"main":list(max(accepted,key=key)), "free":list(max(possible,key=key))}
        choices[str(count)] = choice
        counts[str(count)] = [len(accepted),len(possible)]
    return dict(by_limit=choices,feasible=counts,
                selection=dict(choice,full=full,step=step,root=[]))


def path_bits(j):
    v = 0
    while j:
        v += 1<<j
        j >>= 1
    return v


def union(rows):
    b = 0
    for r in rows:
        b |= r
    return b


def joint(mass,branches,cuts):
    # A trial with mask m succeeds at every pruning whose terminal set avoids m.
    terminal = {c:sum(1<<j for j in ends(c)) for c in cuts}
    allowed = {m:sum(1<<t for t,c in enumerate(cuts) if not (m&terminal[c])) for m in sorted(mass)}
    ok = [m for m in allowed if allowed[m]]
    check(len(ok)<=16,"bounded diagnostic")
    patterns = {sum(1<<j for j,m in enumerate(ok) if not (m&terminal[c])) for c in cuts}
    dp = {0}
    target = (1<<len(ok))-1
    weights = [mass[m] for m in ok]
    curve = []
    while True:
        best = max(sum(n for j,n in enumerate(weights) if s>>j&1) for s in dp)
        curve.append(best)
        if target in dp:
            break
        nxt = dp | {a|b for a in dp for b in patterns}
        check(dp<nxt,"cover stagnation")
        dp = nxt
    paths = [path_bits(j) for j in ends(branches)]
    core = []
    for family in subsets(ok):
        feasible = (1<<len(cuts))-1
        for m in family:
            feasible &= allowed[m]
        witness = union(family)
        check(bool(feasible)==(not any(p&witness==p for p in paths)),"conflict path")
        if feasible or any(s.issubset(family) for s in core):
            continue
        check(len(family)<=max(p.bit_count() for p in paths),"minimal witness")
        core.append(set(family))
    count = Counter(len(s) for s in core)
    return dict(types=len(ok),eligible=sum(weights),minimum_policies=len(curve)-1,
                cover_curve=curve,conflict_sizes={str(k):v for k,v in sorted(count.items())},
                conflicts_sha256=sha256(serial([sorted(s) for s in core])).hexdigest()),allowed
def support_check(s,score,individual):
    n = 4*s["groups"]
    cases = score["trials"]
    ok = sum(j for k,j in individual if k)
    check(ok==cases.get("reachable",0) and sum(cases.values())==n,"support trials")
    both = score["no_reader"]-cases.get("no_reader",0)
    check(0<=both<=cases.get("inconsistent_key",0),"overlap")
    a = score["counts"]
    for subset in (score["depth"], score["per_action"], [a["reply"],a["tool"]],
                   [a["first"],a["next_3"],a["later"]]):
        rows = list(subset.values()) if isinstance(subset,dict) else subset
        check([sum(col) for col in zip(*rows,strict=True)]==a["all"],"margins")
        check(all(0<=c<=b<=x and 0<=e<=d<=b for x,b,c,d,e in rows),"ordering")
    q,b,c,d,e = a["all"]
    check(q==s["nodes"]["1"][0] and b<=q-s["nodes"]["1"][1],"no reader")
    check(0<=score["unanimous_miss"]<=min(c,score["no_reader"]) and
          score["no_reader"]<=min(b,n) and n-score["no_reader"]<=score["each_top2"]
          <=score["each_top3"]<=n,"ceilings")
    return both


def audit(info,report,support,domain,panel,choice=None):
    branches = info["picked"]["full"]
    cuts = plans(branches)
    check(len(cuts)==report["compared"]==info["plans"],"cut count")
    stats = report["summary"]
    check(len(stats)==len(support)==(3 if panel=="dev" else 4),"sources")
    mass = Counter()
    for s in stats:
        validate(s,branches,10 if domain=="airline" else 23)
        mass.update(dict(s["items"]))
    board = table(cuts,stats)
    records = list(board.items())
    check(sha256(serial(records)).hexdigest()==report["all_grades"],"joint grades")
    if panel=="dev":
        choice = rank(board,info["picked"]["main"],branches)
    check(choice is not None and choice==report["choices"],"locked decisions")
    named = {k:board[tuple(c)] for k,c in choice["selection"].items()}
    check(named==report["named"],"locked scores")
    common,allowed = joint(mass,branches,cuts)
    endsizes = {m:min((len(c)+1 for i,c in enumerate(cuts) if allowed[m]>>i&1),default=0) for m in mass}
    both = []
    for s,d,hist in zip(stats,support,report["individual"],strict=True):
        a = Counter()
        for m,n in s["items"]:
            a[endsizes[m]] += n
        check(sorted(a.items())==list(map(tuple,hist)),"single trial")
        both.append(support_check(s,d,hist))
    any_shared = max(sum(v[0] for v in score) for score in board.values())
    check(any_shared==common["cover_curve"][1 if common["eligible"] else 0],"best shared")
    def project(k):
        return [v[0] for v in named[k]]
    gain = [a-b for a,b in zip(project("main"),project("step"),strict=True)]
    free = [max(v[j][0] for v in board.values()) for j in range(len(stats))]
    all_front = {tuple(v[0] for v in score) for score in board.values()}
    front = sorted(x for x in all_front if not any(y!=x and all(
        a>=b for a,b in zip(y,x,strict=True)) for y in all_front))
    budget = [max(sum(v[0] for v in board[c]) for c in cuts if len(c)<i) for i in range(1,len(branches)+2)]
    return dict(main=project("main"),step=project("step"),full=project("full"),
                gain=gain,overlap=both,source_oracles=free,shared_max=any_shared,
                budget_max=budget,nondominated=[list(row) for row in front],**common),choice


def run(where):
    files = {}
    for n,z in FILES.items():
        b = (where/n).read_bytes()
        check(sha256(b).hexdigest()==z,n)
        files[n] = json.loads(b)
    out = dict(source=SOURCE,production=False,settlement=False)
    for d in ("airline","retail"):
        out[d] = {}
        chosen = None
        for p in ("dev","test"):
            out[d][p],chosen = audit(files["split_device.json"]["policy"][d],files[f"whole_{p}_{d}.json"],
                                     files[f"support_{d}.json"][p],d,p,chosen)
    return out


if __name__=="__main__":
    print(serial(run(Path(sys.argv[1]))).decode())
