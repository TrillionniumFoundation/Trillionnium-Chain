from fractions import Fraction
import json
from pathlib import Path
import sys

from demand import EPOCHS, KINDS, READERS, SEEDS, SIZES, STEPS, spans
from certify import HERE, build, dp, price, require


def actual(counts, readers, d):
    limit = EPOCHS * STEPS
    tab = {}
    for (i, j), (r, p, m) in zip(spans(), counts, strict=True):
        require(all(type(x) is int for x in (r, p, m)), "integer counters")
        require(EPOCHS <= p <= limit and 0 <= m <= min(readers*p, r) and r <= readers*limit,
                "bounds")
        tab[i, j] = d*(7257*r + 10597*p) + (358 + sum(SIZES[i:j]))*m
    return tab


def evaluate(data):
    c = build()
    require(json.loads(json.dumps(c)) == json.loads((HERE/"certificates.json").read_bytes()),
            "fit certificate")
    p = c["plans"]
    require(data["schema"] == "fanout-intervals-v1" and data["intervals"] == list(map(list, spans()))
            and data["readers"] == list(READERS), "coverage")
    wanted = [(seed, name) for seed in SEEDS for name in KINDS]
    require([(r[0], r[1]) for r in data["observations"]] == wanted, "panel order")
    values = []
    for seed, kind, h, table in data["observations"]:
        require(len(bytes.fromhex(h)) == 32, "window digest")
        for n, rows in zip(READERS, table, strict=True):
            require(all(x[1] == y[1] and x[0] >= y[0] and x[2] >= y[2]
                        for x, y in zip(rows, table[0], strict=True)), "shared revisions")
            for d in range(1, 5):
                costs = actual(rows, n, d)
                oracle = dp(costs)[0]
                plans = dict(single=p[f"one{d}"], aware=p[f"d{d}"], shared=p["shared"],
                             separate=p["fixed1"], module=p["fixed3"], paired=p["fixed6"])
                gap = {k: Fraction(price(costs, cuts), oracle)-1 for k, cuts in plans.items()}
                require(min(gap.values()) >= 0, "oracle")
                values.append((seed, kind, n, d, oracle, gap))
    return values


def stats(values):
    result = []
    for seed in SEEDS:
        for hot in (False, True):
            subset = [r for r in values if r[0] == seed and (r[1] == "hot") == hot]
            worst = {k: max((r[-1][k], r[1], r[2], r[3]) for r in subset) for k in subset[0][-1]}
            result.append((seed, "hot" if hot else "primary", worst))
    return result


if __name__ == "__main__":
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "fanout.json"
    results = evaluate(json.loads(src.read_bytes()))
    for panel, group, winners in stats(results):
        print(panel, group, {k: round(float(row[0])*100, 4) for k, row in winners.items()})
        print("maximizers", {k: row[1:] for k, row in winners.items()})
    if "--rows" in sys.argv[2:]:
        for seed, kind, n, d, oracle, gaps in results:
            print(seed, kind, n, d, oracle, {k: int(oracle*(1+v)) for k, v in gaps.items()})
