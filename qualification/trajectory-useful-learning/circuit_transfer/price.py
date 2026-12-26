"""Independent price intervals for fixed schedules. No simulation or settlement."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import sys

PINS = {
    "table_score": "4ff3cd29b84328a319abb75847c4fcd2f586869dcb9d7964542ce2bbe2932bf2",
    "stop_score": "25de05a6089b74844445b73e7bf9bd7203e2c2b5daf05ae493319dd3b6f1903e",
    "graph_native": "8e64755ea190cf41697b6de909c497197f983834f58c28d3563180b4ab05e104",
    "table_lock": "6ec7b45c443ed87560189a284bc45bd3f51c65aacd3dceada7f8f03cb169d10b",
}


def require(good, message):
    if not good:
        raise ValueError(message)


def read(folder, k):
    raw = (folder/(k+".json")).read_bytes()
    require(sha256(raw).hexdigest() == PINS[k], "input "+k)
    return json.loads(raw)


def metric(row, n, histogram=False):
    good, reads, net = (row[k] for k in ("correct", "calls", "net"))
    require(all(type(i) is int for i in (good, reads, net)), "integer")
    require(0 <= good <= n and n <= reads <= 6*n and net == 10*good-reads, "totals")
    if histogram:
        total, wrong = row["by_calls"], row["wrong_by_calls"]
        require(len(total) == len(wrong) == 6 and all(type(x) is int for x in total+wrong)
                and all(0 <= y <= x for x, y in zip(total, wrong)), "histogram")
        require(sum(total) == n and sum(wrong) == n-good and wrong[-1] == 0
                and sum(k*v for k, v in enumerate(total, 1)) == reads, "histogram totals")
    return good, reads


def point(scores, p):
    values = {name: a-p*b for name, (a, b) in scores.items()}
    top = max(values.values())
    return sorted(k for k, v in values.items() if v == top)


def interval(scores, name):
    """Intersection of exact half-intervals over the closed price range [0,1]."""
    a, b = scores[name]
    lo, hi = Q(0), Q(1)
    for x, y in scores.values():
        if b == y:
            if a < x:
                return None
        elif b > y:
            hi = min(hi, Q(a-x, b-y))
        else:
            lo = max(lo, Q(a-x, b-y))
    return None if hi < lo else (lo, hi)


def envelope(scores):
    feasible = {}
    for name in scores:
        pair = interval(scores, name)
        if pair is not None:
            lo, hi = pair
            require(all(name in point(scores, p) for p in (lo, (lo+hi)/2, hi)), "winner")
            feasible.setdefault(pair, []).append(name)
    ordered = sorted(feasible)
    require(ordered and ordered[0][0] == 0 and ordered[-1][1] == 1, "missing boundaries")
    require(all(a[1] == b[0] for a, b in zip(ordered, ordered[1:])), "interval coverage")
    return [dict(left=str(k[0]), right=str(k[1]), policies=sorted(feasible[k])) for k in ordered]


def check_panel(data, panel, n):
    t, s, h = (data[k][panel] for k in ("table_score", "stop_score", "graph_native"))
    require(n == t["count"] == s["cases"] == h["cases"], "case count")
    scores = {"dp/"+k: metric(v, n) for k, v in t["metrics"].items()}
    scores.update({"stop/"+k: metric(v, n, True) for k, v in s["methods"].items()})
    for k, v in (("all", "all_six"), ("crossfit", "crossfit/transfer_first"),
                 ("step", "step/transfer_first")):
        require(scores["dp/"+k] == scores["stop/"+v], "past control")
    require(scores["dp/all"] == (n, 6*n), "exact search")
    a, b = scores["dp/dedup"]
    require((a, b) == metric(h, n) and h["native_invocations"] == 2*b+n
            and h["observed_calls"] == t["active"]["calls"] and sum(h["observed_calls"]) == b
            and t["active"]["transitions"] == b and t["active"]["terminals"] == n, "active")
    groups = {}
    for name, v in t["comparisons"].items():
        x, y = scores["dp/"+name]
        z = v["group"]
        require(len(z) == 88 and all(type(q) is int and abs(q) <= 15*(n//88) for q in z),
                "group bound")
        require(sum(z) == v["gain"] == 10*(a-x)-(b-y) and v["wins"] == sum(q > 0 for q in z)
                and v["losses"] == sum(q < 0 for q in z) and v["ties"] == z.count(0), "paired")
        groups[name] = z
    require([x-y for x, y in zip(groups["all"], groups["crossfit"])]
            == s["comparisons"]["all_six"]["group_tenths"], "cross-panel identity")
    return scores, groups


def result(scores, groups):
    good, calls = scores["dp/dedup"]
    step_good, step_calls = scores["dp/step"]
    margins = {}
    for key, z in groups.items():
        total = sum(z)
        desc = sorted(z, reverse=True)
        retained = total
        removed = 0
        for q in desc:
            if retained <= 0:
                break
            retained -= q
            removed += 1
        margins[key] = dict(net_tenths=total, wins=sum(q > 0 for q in z), ties=z.count(0),
                            losses=sum(q < 0 for q in z), leave_one_min=total-max(z),
                            leave_one_max=total-min(z), erase_positive_at=removed)
    return dict(count=len(scores), unique=len(set(scores.values())), envelope=envelope(scores),
                reference=point(scores, Q(1, 10)), dedup_interval=interval(scores, "dp/dedup"),
                dedup_step_intersection=str(Q(good-step_good, calls-step_calls)),
                dominates_dedup=sorted(k for k, (x, y) in scores.items() if
                                       x >= good and y <= calls and (x, y) != (good, calls)),
                sensitivity=margins)


def run(folder):
    data = {k: read(folder, k) for k in PINS}
    s, g, m = data["table_score"], data["graph_native"], data["table_lock"]
    require(s["lock_sha256"] == g["lock_sha256"] == PINS["table_lock"]
            and s["prior_sha256"] == PINS["stop_score"], "bindings")
    v = m["choices"]["dedup"]["validation"]
    q = g["qualification"]
    require(v["paths"] == q["worlds"] == 3**6 and v["transitions"] == q["decisions"]
            and (v["nodes"]-1)*4+1 == q["accepted"]
            and q["invalid"]+q["accepted"] == 65536, "graph")
    a, x = check_panel(data, "old", 2112)
    b, y = check_panel(data, "shifted", 3168)
    require(a.keys() == b.keys() and x.keys() == y.keys(), "policy coverage")
    joint = {k: (a[k][0]+b[k][0], a[k][1]+b[k][1]) for k in a}
    paired = {k: [p+r for p, r in zip(x[k], y[k], strict=True)] for k in x}
    return dict(inputs=PINS, old=result(a, x), shifted=result(b, y), joint=result(joint, paired))


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), indent=2, sort_keys=True, default=str))
