"""Check fixed public inputs and prove a sample-specific joint upper envelope."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
from statistics import median
import sys

from replay import check

PIN = "28ccf20de503cf1f76912c503f857359bbe4593c"
FILES = {
    "scale_results": "93106377e268ba3df7bfeaca5642cbed3b35d0dd67ba0983286bb5e69bf5d9b2",
    "pointer_results": "25b83a5b4a825484b3c9c10263cd996fa688f6ea5dbda5e0be0362ece88e050f",
    "match_results": "7fdd3a4fc256011e9f735f313496e120ac7d9abedfba8221cf6b0e4658e20e30",
    "patch_results1": "e2c3dc6c04d929b4066ea7d7b86b0611530f2a97ac0fa471bc8aa9107e9b7a57",
    "patch_results2": "208a1ba91fff884fe3bc48de6069effe80a3c84c33b7a344313a0d6884210042",
}


def read(root, k):
    with (root/(k+".json")).open("rb") as f:
        b = f.read(65537)
    check(len(b) <= 65536 and sha256(b).hexdigest() == FILES[k], "pinned input")
    return json.loads(b)


def ints(a, n, lo, hi):
    check(len(a) == n and all(type(v) is int and lo <= v <= hi for v in a), "count vector")
    return a


def signs(a):
    n = sum(t < 0 for t in a)
    p = sum(t > 0 for t in a)
    return dict(net=sum(a), maximum=max(a), minimum=min(a), positive=p, negative=n,
                zero=len(a)-p-n)


def verify_scale(group, den):
    """Check exact pair effects, first and last marginals and available path identities."""
    parts = group["folds"]
    check(len(parts) == 6 and len(group["curve"]) == 31, "scale scope")
    effects, gains, last, rank, singles, joint = [], [], [], [], [], []
    switched = 0
    for n, f in enumerate(parts):
        z = sum(den[6*n:6*n+6])
        x = ints(f["sizes1"], 30, 0, z)
        xy = ints(f["pair_table"], 435, 0, z)
        empty, full = ints([f["empty"], f["full"]], 2, 0, z)
        s = ints(f["order_sum"], 30, -240*z, 240*z)
        m = ints(f["last"], 30, full-z, full)
        u = ints(f["full_by_owner"], 12, 0, z)
        check(sum(u[:6]) == full and all(0 <= u[i+6] <= u[i] <= den[n*6+i]
                                        for i in range(6)), "full row")
        check(sum(s) == 240*(full-empty), "permutation balance")
        cross, increase = [], []
        for (a, b), y in zip(combinations(x, 2), xy, strict=True):
            cross.append(y + empty - a - b)
            increase.extend((y-a, y-b))
        check(f["pair_interaction"] == signs(cross) and f["pair_gain"] == signs(increase)
              and sum(xy) == f["pair_sum"], "pair arithmetic")
        switched += sum(i > 0 and j < 0 for i, j in zip(s, m, strict=True))
        effects.extend(cross)
        gains.extend(increase)
        singles.extend(x)
        joint.extend(xy)
        last.extend(m)
        rank.extend(u[:6])
    curve = group["curve"]
    base = sum(f["empty"] for f in parts)
    check(curve[0]["hit_sum"] == 240*base and curve[1]["hit_sum"] == 8*sum(singles)
          and curve[30]["hit_sum"] == 240*sum(rank)
          and curve[29]["hit_sum"] == 240*sum(rank)-8*sum(last), "balanced endpoints")
    decline = []
    for k in range(1, 31):
        row = curve[k]
        diff = row["hit_sum"] - curve[k-1]["hit_sum"]
        inc = row["increments"]
        check(row["k"] == k and diff == inc["net"]
              and sum(inc[key] for key in ("positive", "negative", "zero")) == 240
              and row["minimum"]*240 <= row["hit_sum"] <= row["maximum"]*240, "steps")
        if diff < 0:
            decline.append(k)
    for key in ("positive", "negative", "zero", "net"):
        check(sum(row["increments"][key] for row in curve[1:]) == group["changes"][key],
              "step totals")
    return dict(interaction=signs(effects), ordered=signs(gains), last=signs(last),
                positive_mean_negative_last=switched, declines=decline, full=rank,
                pair_average=str(F(sum(joint), 435)), steps=group["changes"])


def verify_patch(runs, folds):
    static = [{k:v for k, v in r.items() if k not in ("setup_ns", "timing")} for r in runs]
    check(len(runs) == 2 and static[0] == static[1], "different runs")
    p = static[0]
    check(p["count"] == 180 and p["task_comparisons"] == 284*30, "patch scope")
    check([r["full"] for r in p["fold_deltas"]] == [f["last"] for f in folds],
          "marginal across experiments")
    mt = p["methods"]
    check(mt["full"]["hits"] == 30*sum(f["full"] for f in folds)
          and mt["full"]["complete"] == 30*sum(sum(f["full_by_owner"][6:]) for f in folds),
          "full endpoint")
    for k, v in mt.items():
        changes = [a for row in p["fold_deltas"] for a in ints(row[k], 30, -284, 284)]
        check(len(changes) == 180 and v["hits"] == mt["parent"]["hits"] + sum(changes)
              and v["wins"] == signs(changes)["positive"]
              and v["losses"] == signs(changes)["negative"], "delta reconstruction")
        check(F(v["fraction"]) == F(v["gain_numerator"], mt["full"]["gain_numerator"]),
              "objective ratio")
    timing = []
    for run in runs:
        t = {k:median(ints(row["samples_ns"], 5, 1, 10**12))
             for k, row in run["timing"].items()}
        check(all(v == run["timing"][k]["median_ns"] for k, v in t.items()), "time")
        timing.append({k:str(F(v, t["full"])) for k, v in t.items()})
    return dict(timing_vs_full=timing, steps=180, full_gain=sum(
        sum(row["full"]) for row in p["fold_deltas"]), retained=mt["blocks2"]["fraction"])


def endpoints(p, m, rank, den):
    cols = {}
    for k, row in p["1"].items():
        t = row["totals"]
        n, hits, full = zip(*row["by_owner"], strict=True)
        check(list(n) == den and sum(full) == t["task_complete"] and
              sum(hits) == t["task_any_each"] and t["calls"] == 482, "pointer panel")
        check(all(0 <= a <= b <= c for a,b,c in zip(full, hits, n, strict=True)),
              "pointer inclusion")
        cols[k] = list(hits)
        check(sum(F(h, d) for h, d in zip(hits, den, strict=True)) == 36*F(row["account_equal"]),
              "pointer macro")
    check(cols["rank30"] == rank and m["trials"] == den and m["calls"] == 482, "join")
    for k, col in zip(m["columns"], zip(*m["per_owner"], strict=True), strict=True):
        v = m["results"][k]
        check(sum(col) == F(v["hit"]) and all(0 <= a <= b for a,b in zip(col, den, strict=True))
              and sum(F(a, b) for a,b in zip(col, den, strict=True)) == 36*F(v["macro"]),
              "matching scores")
        check(k not in cols or (k == "rule" and list(col) == cols[k]), "shared baseline")
        cols[k] = list(col)
    check(len(cols) == 23 and sum(cols["rule"]) == 203, "endpoint scope")
    return {k:[x-y for x,y in zip(v, cols["rule"], strict=True)] for k, v in cols.items()}


def certificate(d, den, cost):
    """Cost is early-stopped head evaluation count across the panel, excluding rule."""
    w = d["singles"]
    g, c = sum(w), cost["singles"]
    check(g > 0 and c > 0 and set(cost) <= set(d), "witness")
    loss = [F(-x, n) for x, n in zip(w, den, strict=True)]
    r = max(loss)
    j = loss.index(r)
    check(r > 0, "trade-off")
    result = {}
    for k, row in d.items():
        delta = sum(row)
        check(delta <= g, "gain bound")
        check(delta*r <= g*F(-row[j], den[j]), "owner bound")
        # A zero lower bound suffices for every omitted head with nonpositive gain.
        check(cost.get(k, 0) >= 0 and c*delta <= g*cost.get(k, 0), "work bound")
        result[k] = dict(gain=delta, witness_delta=row[j], lower_work=cost.get(k, 0),
                         winners=sum(x > 0 for x in row), losers=sum(x < 0 for x in row))
    check(all(x == 0 for x in d["rule"]) and cost.get("rule", 0) == 0, "rule anchor")
    return dict(witness=j+1, witness_trials=den[j], top_gain=g, worst_loss=str(r),
                work=c, gain_per_loss=str(g/r), gain_per_work=str(F(g, c)),
                account_oracle=sum(map(max, zip(*d.values(), strict=True))), rows=result)


def frontier(root):
    s, p, m, a, b = [read(root, k) for k in FILES]
    den = ints(s["denominators"], 36, 1, 284)
    check(sum(den) == 284 and s["permutations"] == 240 and s["blocks"] == 8, "scope")
    scale = {k:verify_scale(s[k], den) for k in ("pairs", "equal")}
    check(s["code"]["scale.py"] == a["code"]["scale.py"] == m["code"]["scale.py"]
          and s["code"]["pointer_lock.json"] == a["code"]["pointer_lock.json"] == p["lock"],
          "fit contract")
    patch = verify_patch([a,b], s["pairs"]["folds"])
    d = endpoints(p, m, scale["pairs"]["full"], den)
    bound = certificate(d, den, m["evaluated_if_short"])
    return dict(pin=PIN, files=FILES, scale=scale, patch=patch, envelope=bound,
                independent_consumer_evidence=False, settlement=False)


if __name__ == "__main__":
    print(json.dumps(frontier(Path(sys.argv[1])), sort_keys=True, separators=(",", ":")))
