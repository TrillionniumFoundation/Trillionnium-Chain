"""Exact, optimizer-free checker for the two reserve objectives."""
from fractions import Fraction as F
import json
from pathlib import Path

from available_check import ROOT, integer, original, verify
from information_check import table
from query_price_check import reconstruct, tabulate, audit as price_audit
from signal_check import BITS, EPS, lower, q, search, upper
from sunk_check import need

HERE = Path(__file__).resolve().parent
FEES = (0,1,2,4,8,16,32,64,128)


def restricted(costs, cap):
    allowed = [{g:v for g,v in t.items() if max(v)<=cap} for t in costs]
    need(all(allowed))
    return allowed


def inspect(tables, record, optimum):
    t = record["fee"]
    costs = tabulate(tables,t)
    minimum = record["minimum"]
    threshold = record["threshold"]
    need(integer(minimum) and integer(threshold) and minimum<=threshold)
    need(max(min(max(col) for col in m.values()) for m in costs)==minimum)
    first = search(restricted(costs,minimum),record["least"])
    target = q(optimum["expected"])
    need(minimum==optimum["minimum_peak"] and target<=first<=minimum)
    mask = record["mask"]
    need(integer(mask) and mask in BITS)
    win = [upper(m,mask,EPS,r) for m,r in
           zip(restricted(costs,threshold),record["plans"],strict=True)]
    need(max(u for u,h in win)==target and max(h for u,h in win)==threshold)
    need(threshold<=optimum["expected_plan_peak"])
    if threshold==minimum:
        need(first==target and "strict" not in record)
        return 0
    need(first>target and [c[0] for c in record["strict"]]==list(BITS))
    # All gaps, charges and fees at these knots are integral. A cap just
    # below threshold admits exactly the support available at threshold-1.
    before = restricted(costs,threshold-1)
    for m,d,x,proof in record["strict"]:
        need(integer(m) and integer(d) and 0<=d<16)
        need(lower(before[d],m,EPS,proof)==q(x)>target)
    return len(BITS)


def forced(tables, state, excess):
    # Only filter charged outcomes. This is a superset even when the uncharged
    # rows also impose a binding cap. A common adverse panel suffices.
    kept = [cols for cols in tables[state].values()
            if all(not charged or gap<=excess for gap,charged in cols)]
    need(kept)
    worst,j = max((min(col[k][0] for col in kept),k) for k in range(7)
                  if all(col[k][1] for col in kept))
    return dict(state=state,excess=excess,rows=len(kept),panel=j,surcharge=worst)


def probabilities(e,d,t):
    if d==8:
        a,c = (1,2,12,8),(9,2,4,8)
        p = F(80,9*t+74)
        return [[(c,F(1))],[(a,p),(c,1-p)]],9*t+74
    need(e==1 and d==4)
    a,c = (1,6,4,8),(1,2,4,12)
    p = F(20,9*t+20)
    return [[(c,1-p),(a,p)],[(c,F(1))]],9*t+20


def continuous(tables, row, e):
    # At t>=32 the minimum reserve is t+6. At that minimum the value
    # equals the reserve. The smallest cap retaining the unconstrained
    # optimum is instead t+20 or t+16, depending on the cost.
    add = (20,16)[e]
    need(row["fee"]==32 and row["threshold"]==32+add and row["mask"]==17)
    tight = forced(tables,8,6)
    blocked = forced(tables,(2,4)[e],add-1)
    need(tight["surcharge"]==6 and blocked["surcharge"]>=2)
    need(max(min(max(a+32*b for a,b in v) for v in m.values()) for m in tables)==38)
    # The reserve lower bound t+6 also follows directly from D=8.
    need(all(any(b and a>=6 for a,b in v) for v in tables[8].values()))
    check = tabulate(tables,32)
    moving = (8,) if e==0 else (4,8)
    for d,p in enumerate(row["plans"]):
        if d not in moving:
            u,h = upper(check[d],17,EPS,p)
            need(u<=32 and h<=32+add)
    tests = 0
    for d in moving:
        base,_ = probabilities(e,d,32)
        for mass in base:
            need(sum(p for g,p in mass)==1)
            for g,p in mass:
                need(p>0 and max(check[d][g])<=32+add)
        for j in range(7):
            for flip in (F(0),EPS):
                # Multiply by the positive common denominator. The nominal
                # t term cancels one degree, leaving a polynomial of degree
                # at most three. Test its exact coefficients in s=t-32.
                def slack(s):
                    t = s+32
                    plans,h = probabilities(e,d,t)
                    true = 0 if 17>>j&1 else 1
                    cost = F(0)
                    for message,prob in ((true,1-flip),(1-true,flip)):
                        for g,p in plans[message]:
                            a,b = tables[d][g][j]
                            cost += prob*p*(a+b*t)
                    return (t+F(16,9*t+74)-cost)*h*(9*t+74)
                vals = [slack(i) for i in range(5)]
                a,b,c,r,z = vals
                cubic = (r-3*c+3*b-a)/6
                quad = (c-2*b+a-6*cubic)/2
                lin = b-a-cubic-quad
                need(min(a,lin,quad,cubic)>=0 and z==a+4*lin+16*quad+64*cubic)
                tests += 1
    return dict(minimum=tight,strict=blocked,threshold_add=add,
                moving=list(moving),inequalities=tests)


def audit(legal, data, e, baseline):
    prior = price_audit(legal,baseline,e)
    tables = reconstruct(legal)
    need(integer(data["cost"]) and data["cost"]==e)
    rows = []
    count = 0
    for t,record,old in zip(FEES,data["cases"],prior["rows"][1:],strict=True):
        need(integer(record["fee"]) and record["fee"]==old["fee"]==t)
        count += inspect(tables,record,old)
        rows.append(dict(t=t,minimum=record["minimum"],at_minimum=record["least"]["value"],
                         optimum=old["expected"],threshold=record["threshold"],
                         previous_witness=old["expected_plan_peak"]))
    return dict(cost=e,rows=rows,strict_cuts=count,
                upper_count=16*len(rows),minimum_cuts=63*len(rows),
                continuous=continuous(tables,data["cases"][6],e))


def main():
    data = original()
    prior = json.loads((ROOT/"available_offer.json").read_bytes())
    deviations = verify(prior,data)
    records = []
    for e in (0,1):
        new = json.loads((HERE/f"reserve_threshold_{e}.json").read_bytes())
        baseline = json.loads((ROOT/f"query_price_{e}.json").read_bytes())
        records.append(audit(table(data,prior,e),new,e,baseline))
    return dict(costs=records,withdrawal_comparisons=sum(deviations))


if __name__=="__main__":
    print(json.dumps(main(),sort_keys=True,separators=(",",":")))
