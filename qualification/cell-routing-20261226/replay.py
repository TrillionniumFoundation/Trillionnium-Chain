"""Pure offline recomputation of a particular public development panel.

No training code, network I/O, reward, peer identity, or installation path.
"""

from fractions import Fraction as F
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import sys

PIN = "2debe5e2f61fdc00d252d2461b03d4e057e9dd3b"
LOCK = "249cff012740842220ce9dc4192129606a7341aab8fa8be9052a27b656709b63"
INPUT = {
    "airline": "a1aaf6867b19694da5f70f9a190415c51105a7b52e9fa82e849f63d56a0d5472",
    "retail": "ca01457a954ffe26f08fefb6f05b8adb0897413fbd316a2033efd4e58dc5436c",
    "results": "5889168935c11338c24f74f04d5eff20125c74a10502fcf83ea44c7e6d94b743",
}
TEACHERS = ("claude", "gpt", "mini", "o4")
ARMS = ("chosen", "shared", "all", "uniform", "single", "reply")
SIZES = {"airline": 10, "retail": 23}


def check(ok, cause):
    if not ok:
        raise ValueError(cause)


def load(root, label):
    with (root / (label + ".json")).open("rb") as f:
        b = f.read(32769)
    check(len(b) <= 32768 and sha256(b).hexdigest() == INPUT[label], "unbound bytes")
    return json.loads(b)


def avg(v):
    v = list(v)
    check(len(v) > 0, "empty population")
    return sum(v, F())/len(v)


def table(rows, support, scale=1):
    check(len(rows) == len(support), "length")
    rates = []
    for row, (r, t) in zip(rows, support, strict=True):
        check(len(row) == 5 and all(type(x) is int and 0 <= x <= 10**7 for x in row), "count")
        a, b, c, d, missed = row
        check(a == scale*r and b == scale*t and a > 0 and b > 0, "support")
        check(c <= a and d+missed <= b, "mass")
        rates.append((F(c+d, a+b), F(d, b), F(c, a)))
    return tuple(avg(x) for x in zip(*rates, strict=True)), [v[0] for v in rates]


def evaluate(data, name, expected):
    check(data["model_lock"] == LOCK and data["domain"] == name, "study")
    check(data["fields"] == ["reply","tool","reply_hit","tool_hit","miss_tool"], "schema")
    folds = data["folds"]
    check(set(folds) == set(TEACHERS), "teachers")
    support = {t: [r[:2] for r in folds[t]["held"]["shared"]] for t in TEACHERS}
    n = SIZES[name]
    check(all(len(a) == n for a in support.values()), "groups")
    task = {arm: [[] for _ in range(n)] for arm in ARMS}
    decisions = {}
    for teacher, fold in folds.items():
        edges = fold["edge_ids"]
        check(len(edges) <= 2 and all(type(i) is int and 0 <= i < 10 for i in edges)
              and edges == sorted(set(edges)), "edge identity")
        size = comb(10, len(edges))
        check(size == fold["uniform_size"], "uniform size")
        held = fold["held"]
        check(set(held) == set(ARMS), "missing comparison")
        truth = expected[name+"_"+teacher]
        scores = {}
        for arm in ARMS:
            metrics, hits = table(held[arm], support[teacher], size if arm == "uniform" else 1)
            check(list(map(str, metrics)) == truth["new"][arm], "reported quality")
            scores[arm] = metrics
            for i, hit in enumerate(hits):
                task[arm][i].append(hit)
        check(all(r == hr and ht == 0 and missed == t for r,t,hr,ht,missed in held["reply"]),
              "reply semantics")
        others = [s for s in TEACHERS if s != teacher]
        check(len(fold["old"]) == 6, "old coverage")
        old = [avg(table(fold["old"][offset+i], support[s])[0][0]
                   for i,s in enumerate(others)) for offset in (0,3)]
        check(list(map(str, old)) == truth["old"], "retention")
        failures = [arm for arm in ARMS[1:] if scores["chosen"][0] <= scores[arm][0]]
        failures.extend(k for i,k in enumerate(("tools","replies"),1)
                        if scores["chosen"][i] < scores["shared"][i])
        if old[0] < old[1]:
            failures.append("old")
        check((not failures) is truth["pass"], "joint decision")
        check(n == truth["groups"] and sum(a+b for a,b in support[teacher]) == truth["rows"],
              "row total")
        check([sum(r-c for r,_,c,_,_ in held[k]) for k in ARMS[:2]] == truth["false_calls"],
              "incorrect calls")
        decisions[teacher] = failures
    utility = {a: [avg(v) for v in task[a]] for a in ARMS}
    comparisons = {}
    for arm in ARMS[1:]:
        diff = [u-v for u,v in zip(utility["chosen"], utility[arm], strict=True)]
        comparisons[arm] = {
            "macro_delta": str(avg(diff)), "wins": sum(v > 0 for v in diff),
            "losses": sum(v < 0 for v in diff), "ties": diff.count(0),
            "minimum_leave_one_task_out": str(min((sum(diff)-d)/(n-1) for d in diff)),
            "worst_task_delta": str(min(diff)),
        }
    return {"groups": n, "failure_reasons": decisions, "versus": comparisons,
            "positions": sum(a+b for rows in support.values() for a,b in rows)}


def replay(root):
    reference = load(root, "results")
    check(set(reference) == {d+"_"+t for d in SIZES for t in TEACHERS}, "expected folds")
    domains = {d: evaluate(load(root, d), d, reference) for d in SIZES}
    return {
        "source": PIN, "verified_inputs": INPUT, "domains": domains,
        "groups": sum(SIZES.values()), "positions": sum(v["positions"] for v in domains.values()),
        "equal_domain_delta": {a: str(avg(F(v["versus"][a]["macro_delta"])
                                         for v in domains.values())) for a in ARMS[1:]},
        "joint_passes": sum(not reasons for v in domains.values()
                            for reasons in v["failure_reasons"].values()),
        "status": "historical_simulation_only",
        "missing": ["fresh_challenges", "consumer_outcomes", "priced_resources",
                    "independent_execution_and_permissions", "installation_readback"],
    }


if __name__ == "__main__":
    print(json.dumps(replay(Path(sys.argv[1])), indent=2, sort_keys=True))
