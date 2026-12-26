"""Robust optimality for public scheduling with a single read due at the target."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

GRID = 4096
TABLE = (2445,3040,3636)
M = 20*GRID
U = 800
N = 3981312
GUARD = F(1,1<<36)


def require(ok,note):
    if not ok:
        raise ValueError(note)


def compress():
    times = {0:1}
    for _ in range(6):
        tmp = Counter()
        for a,b in times.items():
            for t in (1,2,3,6):
                tmp[a+t] += b
        times = tmp
    costs = Counter()
    # Out of 36 two-slot pairs the cheapest price is 1, 5, 12 cents
    # in 36-25, 25-16, 16-9 cases. Nine have no on-time observation.
    for duration,count in times.items():
        for latency in (1,2,4):
            for read,reps in [(8,11),(40,9),(96,7)]:
                costs[duration*latency+read] += count*reps
    require(sum(costs.values())*9==N*3//4,"time compression")
    return costs


def utility(x,t):
    return x-5*max(-x-t,0)


def deltas(u,t,b,f):
    """Integer (F(t) of a read and submit) less (F(t) of immediate STOP)."""
    correct = (20-f)*b
    wrong = (20-f)*(GRID-b)
    fail = f*GRID
    return (correct*utility(U-u,t)+wrong*utility(-U-u,t)+fail*utility(-u,t)
            -M*(utility(0,t)+48))


def envelope(costs,t,table=TABLE):
    # Gain vs J(STOP), including F_t(STOP)-F_0(STOP). Money is in 1/800.
    g = N*M*(4*utility(0,t)-t)//4
    for u,count in costs.items():
        yes = utility(U-u,t)
        no = utility(-U-u,t)
        fail = utility(-u,t)
        base = M*(utility(0,t)+48)
        for b in table:
            h = b*yes+(GRID-b)*no
            for f in (0,2,5):
                g += count*max(0,(20-f)*h+f*GRID*fail-base)
    return g


def solve(table=TABLE):
    require(type(table)==tuple and len(table)==3 and
            all(type(b)==int and GRID//2<=b<=GRID for b in table),"binary channel")
    costs = compress()
    knots = {0} | {u+x for u in costs for x in (-U,0,U)}
    curve = {t:envelope(costs,t,table) for t in sorted(knots)}
    best = max(curve.values())
    opt = [k for k,g in curve.items() if g==best]
    norm = N*M*U
    return dict(points=len(knots),prices=len(costs),argmax=opt,gain=str(F(best,norm)),
                fixed0=str(F(curve[0],norm)),next_knot=str(F(max(
                    (v for v in curve.values() if v<best),default=0),norm)),
                curve=sha256(json.dumps(list(curve.items()),separators=(",",":")).encode()).hexdigest())


def check_schedule():
    counts = Counter()
    gain = slope = F()
    worst = F(1)
    clip = {}
    for u,w in compress().items():
        for i,b in enumerate(TABLE):
            for f in (0,2,5):
                raw = F(deltas(u,0,b,f),M*U)
                # Charge uncertainty affects every branch and the submitted upside.
                a = F((20-f)*b,M)
                net = raw-(6-5*a)*GUARD
                require((raw>0)==(net>0),"guard changes a decision")
                if net<=0:
                    continue
                counts["active"] += w
                counts["submitted"] += w*(20-f)
                count = str(i)+"-"+str(f)
                clip[count] = max(clip.get(count,0),u)
                derivative = F(20-f,20)*(7+5*(F(u,U)+GUARD))
                gain += w*net
                slope += w*derivative
                worst = min(worst,net/derivative)
    return dict(worlds=N,table=list(TABLE),active=counts["active"],rate=str(F(counts["active"],N)),
                coverage=str(F(counts["submitted"],20*N)),mean_calls=str(1+F(6*counts["active"],N)),
                lower=str(gain/N),sensitivity=str(slope/N),break_even=str(gain/slope),
                uniform_slack=str(worst)),clip


def check(theory):
    direct,cutoffs = check_schedule()
    for k,v in direct.items():
        require(type(theory.get(k))==type(v) and theory[k]==v,"independent value "+k)
    answer = solve()
    return dict(public_law=direct,maximum_cost_units=cutoffs,minimax=answer,
                guard_gap=str(F(answer["gain"])-F(direct["lower"])),
                actual_signal_verified=False,training_verified=False,accepted_for_payment=False)


def verify_file(path):
    raw = Path(path).read_bytes()
    require(sha256(raw).hexdigest()=="96148bedefeed8776476c8346a6946835e1513c22485dce205e65dd5856a54b4","pinned Hepta record")
    return check(json.loads(raw)["theory"])


if __name__=="__main__":
    print(json.dumps(verify_file(sys.argv[1]),sort_keys=True,separators=(",",":")))
