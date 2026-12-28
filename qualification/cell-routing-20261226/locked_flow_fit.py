"""Discover allocations for the seven public worth tables under frozen eligibility.

This file may use a numeric optimizer. The verifier and replay do not.
"""
from fractions import Fraction
import json
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import linprog

from coalition_data import body, guard
from exit_floor import inputs

ROOT = Path(__file__).resolve().parent
BAD = ("t_seen", 15)
PLAYERS = (1, 2, 4, 8)
IDS = [(s, i) for s in range(1, 16) for i in PLAYERS if s & i]
# Pay the tight marginal bounds (2,0) on state 9, retaining one unit each.
BASE = [0,0,7,3,0,1,0,1,0,7,3,0,0,2,0,0,0,7,3,0,1,2,2,1,2,6,1,2,7,6,1,2]


def joint(w, floor, eligible, deficit, capacity):
    size = len(IDS)
    eye = np.eye(size * (2 if capacity else 1))
    rows = []
    def require(lhs,rhs):
        rows.append((-lhs,-float(rhs)))
    for part in range(2 if capacity else 1):
        x = {pos:eye[part*size+j] for j,pos in enumerate(IDS)}
        values = [u+part*capacity*v for u,v in zip(w,deficit,strict=True)]
        for s in range(1,16):
            require(-sum(x[s,i] for i in PLAYERS if s&i),-values[s])
            for t in range(1,16):
                if t&s==t:
                    require(sum(x[s,i] for i in PLAYERS if t&i),values[t])
        for j,(s,i) in enumerate(IDS):
            if (eligible&s).bit_count()>=3 and eligible&i:
                require(x[s,i],floor)
            for b in PLAYERS:
                if not s&b:
                    require(x[s|b,i]-x[s,i],0)
            if part:
                require(x[s,i]-eye[j],0)
                require(x[s,i],capacity*BASE[j])
                # A restricted arrival must not increase any ineligible payout.
                if not eligible&i:
                    require(-x[s,i],-capacity*BASE[j])
    a,b = zip(*rows,strict=True)
    res = linprog(np.zeros(len(eye)),a,b,bounds=(0,None),method="highs")
    guard(res.success,"incompatible allocation")
    return [str(Fraction(float(x)).limit_denominator(10000)) for x in res.x]


def run():
    game = {k:v["worth"] for k,v in inputs().items()}
    floors = json.loads((ROOT/"exit_floor.json").read_bytes())["panels"]
    single = {}
    paired = {}
    for k,v in sorted(game.items()):
        for a in range(1,16):
            tag = f"{k}/{a}"
            if (k,a)==BAD:
                single[tag] = list(map(str,BASE))
                continue
            w = [v[a&s] for s in range(16)]
            c = Fraction(w[13]-w[12]+w[11]-w[3]-w[9],2)
            guard(c>=0,"another deficit")
            result = joint(w,Fraction(floors[k]["conditional_floor"]),a,game[BAD[0]],c)
            single[tag] = result[:32]
            if c:
                paired[tag] = result[32:]
    return dict(single=single,paired=paired)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run())+b"\n")
