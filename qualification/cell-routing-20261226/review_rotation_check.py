"""Independent reserve lottery verification over all 128 possible permitted task sets."""
from fractions import Fraction as F
from functools import reduce
import json
from operator import and_

from payout_check import get, need

PLAN = "37885a34321f1e271a980e09012d00e26f5d7e9e"
TASKS = range(7)
MASKS = range(128)


def number(value):
    need(type(value) is str and len(value) <= 32)
    q = F(value)
    need(q >= 0 and str(q) == value)
    return q


def distribution(rows, allowed):
    need(type(rows) is list and len(rows) <= 7)
    values = {}
    for index, q in rows:
        need(type(index) is int and index in allowed and index not in values)
        values[index] = number(q)
        need(values[index] > 0)
    return values


def verify(row, permitted):
    need(bool(permitted))
    minimum = sorted(m for m in permitted if not any(a != m and a & m == a for a in permitted))
    required = reduce(and_, permitted)
    need(minimum == row["choices"] and row["mandatory"] == required)
    optional = [i for i in TASKS if not required >> i & 1]
    weights = distribution(row["weights"], minimum)
    need(sum(weights.values()) == 1)
    prob = [sum((q*((m >> i) % 2) for m, q in weights.items()), F()) for i in TASKS]
    need(prob == list(map(number, row["marginal"])))
    need(number(row["mean_count"]) == sum(prob) == sum(q*m.bit_count() for m, q in weights.items()))
    bound = max((prob[i] for i in optional), default=F())
    need(bound == number(row["optional"]))
    need(number(row["worst"]) == max(prob) == (1 if required else bound))
    y = distribution(row["lower"], optional)
    if bound:
        need(sum(y.values()) == 1)
        for mask in permitted:
            need(sum(q*((mask >> i) % 2) for i, q in y.items()) >= bound)
    else:
        need(not y and required in permitted)
    uniform = [F(sum((m >> i) % 2 for m in minimum), len(minimum)) for i in TASKS]
    need(max(uniform) == number(row["uniform"]))
    need(max((uniform[i] for i in optional), default=F()) == number(row["uniform_optional"]))
    need(row["adaptive"] == sum(q for m, q in weights.items() if m) == int(0 not in permitted))
    return max(prob)


def options(history, price, tags):
    idx = max(j for j, (b, _) in enumerate(history) if b <= price)
    minimal = history[idx][1][tags-1][0]
    return {m for m in MASKS if any((m | b) == m for b in minimal)}


def run():
    d = get("review_rotation.json")
    need(d["schema"] == "review-rotation-v1" and d["plan"] == PLAN and not d["settlement"] and not d["external"])
    need(d["source"] == "0a2aa12d9948fd6435c27654309e6dfda476202801a1796070cf3fa19927400a"
         and d["before_supply"] == "51cbf070433f3a9863d8a571eb38a7599c29839ada0f9827dfe57037b3c1920e")
    old = get("review_exposure.json", d["source"])["data"]
    before = get("exposure_common.json", d["before_supply"])["results"]
    certs = {tuple(v["choices"]): v for v in d["certificates"]}
    need(len(certs) == len(d["certificates"]) and set(old) == set(before) == {"bit", "exact", "five"})
    used, results = set(), []
    budgets = valid = masks = families = 0
    for kind in sorted(old):
        need(len(old[kind]) == 16)
        for p in range(5):
            for k in (5, 6):
                sets = [options(hist, p, k) for hist in old[kind]]
                sets.append(set.intersection(*sets))
                reference = before[kind][p][k-5]
                need(sets[-1] == {m for m in MASKS if any(a & m == a for a in reference["choices"])})
                values = []
                for allowed in sets:
                    curve, previous = [], None
                    for cap in range(8):
                        pool = {m for m in allowed if m.bit_count() <= cap}
                        budgets += 1
                        if not pool:
                            need(previous is None)
                            curve.append(None)
                            continue
                        minimum = tuple(sorted(m for m in pool
                                        if not any((m ^ 1 << j) in pool for j in TASKS if m >> j & 1)))
                        used.add(minimum)
                        worst = verify(certs[minimum], pool)
                        need(previous is None or worst <= previous)
                        curve.append(worst)
                        previous = worst
                        valid += 1
                        masks += len(pool)
                    families += 1
                    values.append(curve)
                summary = []
                for cap in range(8):
                    seen = [v[cap] for v in values[:16]]
                    common = values[-1][cap]
                    after = max(seen) if None not in seen else None
                    if common is not None:
                        need(after is not None and common >= after)
                    summary.append([str(z) if z is not None else None for z in (after, common)])
                results.append([kind, p, k, summary])
    need(used == set(certs) and families == 510 and budgets == 4080)
    return dict(plan=PLAN, by_price=results, allocations=masks, unique=len(used), families=families,
                budgets=budgets, feasible=valid, source=d["source"], external=False, settlement=False)


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
