"""Exact lotteries over already pathwise-feasible reserve sets on seven tasks."""
from fractions import Fraction as Q
from functools import reduce
import json
from operator import and_

from payout_check import get, need

PLAN = "37885a34321f1e271a980e09012d00e26f5d7e9e"
SOURCE = "0a2aa12d9948fd6435c27654309e6dfda476202801a1796070cf3fa19927400a"
COMMON = "51cbf070433f3a9863d8a571eb38a7599c29839ada0f9827dfe57037b3c1920e"
TASKS = range(7)


def packing(masks, active):
    # Maximize total column mass, each active task gets capacity one.
    n = len(masks)
    q = len(active)
    basis = list(range(n, n+q))
    rows = [[Q((m >> t) & 1) for m in masks]+[Q(j == i) for j in range(q)]+[Q(1)]
            for i, t in enumerate(active)]
    rows.append([Q(-1)]*n+[Q(0)]*(q+1))
    seen = set()
    while True:
        state = tuple(basis)
        need(state not in seen)
        seen.add(state)
        # Bland's rule, including a tie on the leaving variable.
        col = next((j for j, c in enumerate(rows[-1][:-1]) if c < 0), None)
        if col is None:
            break
        _, _, i = min((r[-1]/r[col], basis[i], i)
                      for i, r in enumerate(rows[:-1]) if r[col] > 0)
        pivot = [v/rows[i][col] for v in rows[i]]
        rows = [[a-r[col]*b for a, b in zip(r, pivot, strict=True)] for r in rows]
        rows[i] = pivot
        basis[i] = col
    total = rows[-1][-1]
    x = {masks[j]: rows[i][-1]/total for i, j in enumerate(basis) if j < n and rows[i][-1]}
    y = {t: rows[-1][n+i]/total for i, t in enumerate(active) if rows[-1][n+i]}
    need(sum(x.values()) == sum(y.values()) == 1 and total >= 1)
    return x, y, 1/total


def marginal(weights):
    return [sum((p for m, p in weights.items() if m >> t & 1), Q()) for t in TASKS]


def solve(masks):
    need(len(masks) == len(set(masks)) > 0 and all(type(m) is int and 0 <= m < 128 for m in masks))
    required = reduce(and_, masks)
    active = [t for t in TASKS if not required >> t & 1]
    if required in masks:
        x, y, floor = {required: Q(1)}, {}, Q()
    else:
        x, y, floor = packing(masks, active)
    prob = marginal(x)
    uniform = marginal(dict.fromkeys(masks, Q(1, len(masks))))
    upper = max((prob[i] for i in active), default=Q())
    need(upper == floor and len(x) <= 7)
    return dict(choices=list(masks), mandatory=required,
                weights=[[i, str(v)] for i, v in sorted(x.items())],
                lower=[[i, str(v)] for i, v in sorted(y.items())],
                marginal=list(map(str, prob)), worst=str(max(prob)), mean_count=str(sum(prob)),
                optional=str(floor), uniform_optional=str(max((uniform[i] for i in active), default=Q())),
                uniform=str(max(uniform)), adaptive=int(any(x)))


def scope(source, common):
    for mode, supplies in source.items():
        for i, p in enumerate(range(5)):
            for k in (5, 6):
                for slot, history in enumerate(supplies):
                    row = next(v[k-1][0] for start, v in reversed(history) if start <= p)
                    yield (mode, p, k, slot), row
                yield (mode, p, k, 16), common[mode][i][k-5]["choices"]


def run():
    source = get("review_exposure.json", SOURCE)["data"]
    common = get("exposure_common.json", COMMON)["results"]
    basis = sorted({tuple(sorted(m for m in row if m.bit_count() <= cap))
                    for _, row in scope(source, common) for cap in range(8)}-{()})
    return dict(schema="review-rotation-v1", plan=PLAN, source=SOURCE, before_supply=COMMON,
                certificates=[solve(masks) for masks in basis], settlement=False, external=False)


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
