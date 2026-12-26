"""Count source visibility as well as payload and repeated solves. No chain state changes."""
from fractions import Fraction as Q
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

from peer_audit import PINS, load, require, schedules

COUNT = "caff0d9d9a42ab4b6c0646b94b21268c0cf1452354608a49a2e6500d8ab33a69"
ROUTES = ("direct", "tree")
RULES = ("models", "replicate", "bytes", "price")
NAMES = tuple("/".join(pair) for pair in product(ROUTES, RULES))


def read(folder):
    raw = (folder/"mixed_counts.json").read_bytes()
    require(sha256(raw).hexdigest() == COUNT, "delivery identity")
    doc = json.loads(raw)
    require(doc["files"]["gather_counts.json"] == PINS["gather_counts"], "baseline")
    for name, value in doc["files"].items():
        require(sha256((folder/name).read_bytes()).hexdigest() == value, name)
    require(doc["jobs"] == 56*len(NAMES)*4 and set(doc["cases"]) == set(doc["summary"]) == set(NAMES),
            "arm coverage")
    return doc


def interval(constraints):
    lo, hi = Q(0), None
    for a, b in constraints:
        if not a:
            if b < 0:
                return None
        elif a < 0:
            lo = max(lo, Q(b, a))
        else:
            v = Q(b, a)
            hi = v if hi is None else min(v, hi)
    return None if hi is not None and lo > hi else (lo, hi)


def feasible(costs, target):
    """Find a nonnegative price pair minimizing bytes + p*extra solves + r*all fresh reads."""
    wire, solve, read = costs[target]
    limits = [(solve-s, read-r, w-wire) for w, s, r in costs.values()]+[(0, -1, 0)]
    lower = [v for v in limits if v[1] < 0]
    upper = [v for v in limits if v[1] > 0]
    inequalities = [(a, c) for a, b, c in limits if b == 0]
    for a, b, c in lower:
        for u, v, w in upper:
            inequalities.append((a*v-u*b, c*v-w*b))
    span = interval(inequalities)
    if span is None:
        return None
    p = span[0]
    r = max((c-a*p)/b for a, b, c in lower)
    require(p >= 0 and r >= 0 and all(a*p+b*r <= c for a, b, c in limits), "witness")
    return dict(solve_projection=span, witness=(p, r),
                solve_only=interval([(a, c) for a, b, c in limits]),
                read_only=interval([(b, c) for a, b, c in limits]))


def options(table):
    return {k: feasible(table, k) for k in table}


def audit(row, ref, m, hops, pairs, sizes, rule):
    require(row["changed"] == 0 and row["actions"] == ref["actions"] and
            row["roots"] == len(sizes) and sum(sizes.values()) == m+len(sizes), "assignment")
    wire, copied, added = (row[k] for k in ("bytes", "added_solves", "additional_receivers"))
    up, model, stats, ack = row["stages"]
    require(all(type(t) is int and t >= 0 for t in (wire, copied, added, up, model, stats, ack)),
            "integer cost")
    require(ack == 24*m and up == ref["stages"][0] and wire == up+model+stats+ack, "ledger")
    require(0 <= copied <= m and copied <= added <= min(3*copied, pairs-hops)
            and (stats == 0) == (copied == 0) and (model == 0) == (copied == m), "copy bounds")
    require(stats >= 18*copied and model >= 18*(m-copied), "header floor")
    if rule == "models":
        require(wire == ref["bytes"] and added == copied == 0, "models")
    if rule == "replicate":
        require(copied == m and added == pairs-hops, "all readers")
    return wire, copied, hops+added


def price(cost, p=0, r=0):
    return cost[0]+p*cost[1]+r*cost[2]


def run(folder, original):
    data, claims = load(original), read(folder)
    plan = list(schedules(data))
    require(len(plan) == 56 and all(set(t) == {v[0] for v in plan} for t in claims["cases"].values()),
            "coverage")
    cases = {}
    for label, _, edges, depth, size, _ in plan:
        pairs = sum(v*(v-1) for v in size.values())
        cases[label] = bank = {}
        for path in ROUTES:
            for rule in RULES:
                key = path+"/"+rule
                record = claims["cases"][key][label]
                base = data["gather_counts"]["details"][path][label]
                h = edges if path == "direct" else depth
                bank[key] = audit(record, base, edges, h, pairs, size, rule)
            for k, p in (("bytes", 0), ("price", 1000)):
                require(price(bank[path+"/"+k], p) ==
                        min(price(bank[path+"/"+x], p) for x in RULES), "observed lower cost")
    total = {}
    for k, r in claims["summary"].items():
        entries = [b[k] for b in cases.values()]
        total[k] = tuple(sum(column) for column in zip(*entries))
        base = sum(plan_row[2 if k.startswith("direct") else 3] for plan_row in plan)
        require(total[k] == (r["bytes"], r["added_solves"], r["additional_receivers"]+base),
                "summary")
    cross = {k: bank["direct/bytes"][0]-bank["tree/bytes"][0] for k, bank in cases.items()}
    restricted = {p: options({k: c for k, c in total.items() if k.startswith(p+"/")}) for p in ROUTES}
    return dict(inputs=dict(mixed=COUNT, peer=PINS), totals=total, combined=options(total),
                restricted=restricted, first_leg_pairs=dict(direct=sum(v[2] for v in plan),
                                                            tree=sum(v[3] for v in plan)),
                tree_saves={k: d for k, d in cross.items() if d > 0},
                tree_spends_more=sum(v < 0 for v in cross.values()),
                tree_equal=sum(v == 0 for v in cross.values()),
                best_if_route_free=sum(min(v[0] for v in b.values()) for b in cases.values()),
                visibility_is_permission=False, internal_prices_are_rewards=False)


if __name__ == "__main__":
    print(json.dumps(run(*map(Path, sys.argv[1:])), sort_keys=True, default=str, indent=2))
