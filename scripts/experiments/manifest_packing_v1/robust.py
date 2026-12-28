"""Post hoc sensitivity. Select a single layout against two possible traffic mixes."""
from fractions import Fraction
import json
from pathlib import Path
import sys

from cohort import N
from reference import require
from solve import DIRECTORIES, HERE, dp, solve, tables, total


def frontier(cost, length=N):
    # Row entries are (point bytes, mixed bytes, number of groups, endpoint tuple).
    rows = [[(0, 0, 0, ())]]
    for j in range(1, length + 1):
        entries = []
        for i in range(j):
            if (i, j) not in cost:
                continue
            x, y = cost[i, j]
            entries.extend((a + x, b + y, m + 1, ends + (j,))
                           for a, b, m, ends in rows[i])
        kept = []
        for row in sorted(entries):
            if not kept or row[1] < kept[-1][1]:
                kept.append(row)
        require(kept, "gap in feasible layouts")
        rows.append(kept)
    return rows


def choose(cost, length=N):
    rows = frontier(cost, length)
    points = rows[-1]
    a, b = [dp({k: v[i] for k, v in cost.items()}, length)[0] for i in (0, 1)]
    require(a > 0 and b > 0 and a == points[0][0] and b == points[-1][1], "minima")
    # Common denominator a*b. Break ties by max-regret numerator, then
    # sum of normalized costs, number of manifests, and endpoints.
    value, _, m, ends = min((max(x*b, y*a), x*b + y*a, k, cuts)
                            for x, y, k, cuts in points)
    require(m == len(ends), "group count")
    return ends, Fraction(value, a*b) - 1, len(points)


def regrets(costs, plans):
    low = dp({k: sum(v) for k, v in costs.items()})[0]
    return {name: Fraction(sum(total(shape, costs)), low) - 1 for name, shape in plans.items()}


def report(data):
    solve(data)
    records = []
    for d in DIRECTORIES:
        scenarios = {(k, s): tables(rows, d) for k, s, _, rows in data["cohorts"]}
        a, b = scenarios["point", 0], scenarios["mixed", 0]
        joint = {k: (sum(a[k]), sum(b[k])) for k in a}
        layout, training, size = choose(joint)
        plans = {"separate": tuple(range(1, N+1)), "module": tuple(range(3, N+1, 3)),
                 "paired": tuple(range(6, N+1, 6)), "robust": layout}
        training_worst = max(regrets(scenarios[k, 0], plans)["robust"] for k in ("point", "mixed"))
        require(training_worst == training, "replay")
        tests = {k: regrets(scenarios[k, 1], plans) for k in ("point", "mixed", "module", "shift")}
        worst = {p: max(tests[k][p] for k in ("point", "mixed")) for p in plans}
        records.append({"d": d, "frontier": size, "layout": layout, "train": training,
                        "test": tests, "worst": worst})
    return records


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "counts.json"
    for row in report(json.loads(path.read_bytes())):
        print(row["d"], row["frontier"], row["layout"], round(float(row["train"])*100, 4),
              {k: round(float(v)*100, 4) for k, v in row["worst"].items()},
              {k: round(float(v["robust"])*100, 4) for k, v in row["test"].items()})
