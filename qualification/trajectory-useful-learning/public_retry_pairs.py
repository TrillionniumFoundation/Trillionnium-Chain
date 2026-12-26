"""Exact certificates for a hypothetical two-stage retry protocol. No live transport."""
from fractions import Fraction as F
from itertools import combinations_with_replacement,product
from math import comb
import json

# Early prefixes with 4, 8 or 12 failures and late prefixes with 1, 2 or 3.
GROUPS = (939,4,4,26,1,1)
PAIRS = tuple((i,j) for i,j in combinations_with_replacement(range(6),2)
              if i!=j or GROUPS[i]>1)


def check(value):
    if not value:
        raise ValueError("retry certificate mismatch")


def patterns():
    out = []
    for b in range(4):
        a = 12-4*b
        for x in product(range(a+1),range(5),range(5),range(b+1),range(2),range(2)):
            if sum(x[:3])!=a or sum(x[3:])!=b:
                continue
            if b>0 and x[2] or b>1 and x[1]:
                continue
            if b<3 and x[5] or b<2 and x[4]:
                continue
            out.append(x)
    return out


def sizes(x):
    return [comb(x[i],2) if i==j else x[i]*x[j] for i,j in PAIRS]


# Nonzero weights from a finite packing and its dual. Check in exact arithmetic below.
PACK = {19:6,20:16,22:316,23:F(2880,11),24:F(329605,66),27:6,
        28:92,29:F(10567,4),30:25,31:F(625,2),32:1,33:F(25,2)}
COVER = {(0,0):F(1,66),(0,1):F(1,66),(0,2):F(1,66),(1,1):F(1,66),
         (1,2):F(1,66),(2,2):F(1,66),(0,3):F(19,264),(1,3):F(19,264),
         (3,3):F(1,3),(3,4):F(41,66),(3,5):F(1,3),(4,5):F(1,22)}


def certificate(masses=PACK,costs=COVER):
    rows = patterns()
    check(len(set(rows))==len(rows)==36 and len(PAIRS)==19)
    check(set(costs)<=set(PAIRS) and set(masses)<=set(range(len(rows))))
    check(all(isinstance(x,(F,int)) and x>=0 for x in (*masses.values(),*costs.values())))
    budget = sizes(GROUPS)
    weights = [costs.get(k,0) for k in PAIRS]
    check(all(sum(w*n for w,n in zip(weights,sizes(x)))>=1 for x in rows))
    for j,b in enumerate(budget):
        check(sum(m*sizes(rows[i])[j] for i,m in masses.items())<=b)
    value = sum(masses.values())
    check(value==sum(w*b for w,b in zip(weights,budget)))
    marginal = [sum(F(m*rows[i][j],n) for i,m in masses.items()) for j,n in enumerate(GROUPS)]
    return value,max(marginal)


def tight(pair):
    check(isinstance(pair,F) and pair>=0)
    gain,maximum = certificate()
    check(gain*pair<=1 and maximum*pair<=F(1,1000))
    return 1-gain*pair


def report():
    gain,maximum = certificate()
    cutoff = F(1,20)/gain
    check(tight(cutoff)==F(19,20))
    return dict(potential_slots=GROUPS,pair_classes=len(PAIRS),minimal_patterns=len(patterns()),
                single_cap="1/1000",failure_coefficient=str(gain),max_slot_multiplier=str(maximum),
                largest_pair_cap_for_95=str(cutoff),at_one_per_million=str(tight(F(1,10**6))),
                measured_network=False,production=False,payment=False)


if __name__=="__main__":
    print(json.dumps(report(),indent=2,sort_keys=True))
