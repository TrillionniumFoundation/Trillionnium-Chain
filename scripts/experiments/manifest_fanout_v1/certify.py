"""Integer certificate for a static layout shared by several readers."""
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PREV = HERE.parent / "manifest_packing_v1"
sys.path.insert(0, str(PREV))
from cohort import N
from reference import require
from robust import choose
from solve import dp, tables

TRAFFIC = ("point", "mixed")
READERS = (1, 16)
DIRS = (1, 4)


def compute(rows, readers, directories):
    # Publications follow the provider, independent of subscriber count.
    result = tables(rows, directories)
    return {e: readers * (q + h + b) + p for e, (q, p, h, b) in result.items()}


def train():
    data = json.loads((PREV / "counts.json").read_bytes())
    require(data["schema"] == "single-record-interval-trace-v1", "source")
    vals = {name: row for name, split, _, row in data["cohorts"] if split == 0 and name in TRAFFIC}
    require(set(vals) == set(TRAFFIC), "fit data")
    return vals


def price(c, ends):
    require(ends and ends[-1] == N, "incomplete")
    edges = list(zip((0,) + ends[:-1], ends, strict=True))
    require(all(e in c for e in edges), "infeasible")
    return sum(c[e] for e in edges)


def excess(costs, ends):
    return {s: Fraction(price(c, ends), dp(c)[0]) - 1 for s, c in costs.items()}


def certify(costs, first, second):
    # These two corner objectives suffice only if the candidate also satisfies
    # all other corners. An unsuccessful check is inconclusive.
    a, b = costs[first], costs[second]
    require(all(set(tab) == set(a) for tab in costs.values()), "feasible sets")
    plan, lower, frontier_size = choose({e: (a[e], b[e]) for e in a})
    gap = excess(costs, plan)
    upper = max(gap.values())
    require(lower == upper, "pair lower bound not attained over all corners")
    return dict(ends=plan, frontier=frontier_size, pair=[first, second],
                corner_costs=[[key, price(c, plan), dp(c)[0]] for key, c in costs.items()],
                excess=[lower.numerator, lower.denominator])


def bounds(vals, dirs):
    return {(k, n, d): compute(vals[k], n, d) for k, n, d in product(TRAFFIC, READERS, dirs)}


def build():
    vals = train()
    cert = {}
    for name, dirs in [("shared", DIRS)] + [(f"d{i}", (i,)) for i in range(1, 5)]:
        corners = bounds(vals, dirs)
        cert[name] = certify(corners, ("point", 16, dirs[0]), ("mixed", 16, dirs[-1]))
    plans = {k: tuple(v["ends"]) for k, v in cert.items()}
    for d in range(1, 5):
        a, b = (compute(vals[k], 1, d) for k in TRAFFIC)
        plans[f"one{d}"] = choose({e: (a[e], b[e]) for e in a})[0]
    for w in (1, 3, 6):
        plans[f"fixed{w}"] = tuple(range(w, N + 1, w))
    return dict(schema="shared-reader-layout-certificate-v1",
                input_sha256=sha256((PREV / "counts.json").read_bytes()).hexdigest(),
                certificates=cert, plans=plans)


if __name__ == "__main__":
    print(json.dumps(build(), sort_keys=True, indent=2))
