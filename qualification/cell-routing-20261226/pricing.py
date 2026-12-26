"""Independent, exact feasibility bounds for one common linear error tariff."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

from replay import check

COMMIT = "93aee9f0a9f2398e53a01694031f636409ab5764"
FILES = {
    "dispatch_results": "7995843b7a1eedc0e9b9edbd3025513955f2ee4ff2d65d89757a00b3c3f4a64c",
    "dispatch_replay": "5790e0862a0cd0e9bcd05fb231b7c9506564ad0544f061a1ee8e92d5bbd91937",
    "dispatch_lock": "4184a013dfd37f29203333d6a509dd95d42a077a764700498a3b914f2751868f",
}
FIELDS = ("false_call", "missed", "wrong_tool")
PANELS = (("airline", "all", 1607, 10, 15), ("airline", "o4", 345, 10, 15),
          ("retail", "all", 4692, 23, 16), ("retail", "o4", 1207, 23, 16))


def read(root, label):
    with (root/(label+".json")).open("rb") as f:
        b = f.read(32769)
    check(len(b) <= 32768 and sha256(b).hexdigest() == FILES[label], "pinned input")
    return json.loads(b)


def dot(x, y):
    return sum((a*b for a, b in zip(x, y, strict=True)), F())


def solve(rows):
    a = [[F(v) for v in row] for row in rows]
    n = len(a)
    check(all(len(r) == n+1 for r in a), "augmented dimensions")
    for k in range(n):
        pivot = next((r for r in range(k, n) if a[r][k]), None)
        if pivot is None:
            return None
        a[pivot], a[k] = a[k], a[pivot]
        a[k] = [v/a[k][k] for v in a[k]]
        for i in range(n):
            if i != k:
                a[i] = [v-a[i][k]*w for v, w in zip(a[i], a[k], strict=True)]
    return tuple(r[-1] for r in a)


def minimax(a):
    """Find a simplex column distribution minimizing the largest expected row."""
    n = len(a[0])
    check(n and all(len(row) == n for row in a), "matrix")
    eq = [(*r, -1, 0) for r in a] + [
        tuple(int(i == j) for j in range(n))+(0, 0) for i in range(n)]
    choices = []
    for active in combinations(eq, n):
        candidate = solve([(*([1]*n), 0, 1), *active])
        if candidate is not None:
            x = candidate[:-1]
            if min(x) >= 0 and max(dot(x, row) for row in a) == candidate[-1]:
                choices.append((candidate[-1], x))
    check(choices, "no finite vertex")
    return min(choices)


def certify(a, x, y, value):
    check(sum(x) == sum(y) == 1 and min(*x, *y) >= 0, "simplex")
    check(max(dot(x, r) for r in a) == value, "upper bound")
    check(min(dot(y, c) for c in zip(*a, strict=True)) == value, "lower bound")


def bounds(a):
    v, x = minimax(a)
    minus, y = minimax([tuple(-v for v in col) for col in zip(*a, strict=True)])
    check(minus == -v, "value")
    certify(a, x, y, v)
    return dict(worst=str(v), tariff=list(map(str, x)), mixture=list(map(str, y)),
                equal_worst=str(max(sum(r, F())/len(r) for r in a)),
                uniform_strict_possible=v < 0)


def counts(r, reference, n, tasks):
    data = [r[f] for f in FIELDS]
    check(all(type(v) is int and 0 <= v <= n for v in [*data, r["correct"], r["rows"],
          r["gained"], r["lost"], r["tools"], r["tool_correct"]]), "count type")
    check(r["rows"] == n == sum(data)+r["correct"], "action partition")
    check(r["tools"] == reference["tools"] == r["tool_correct"]+data[1]+data[2]
          and data[0]+r["tools"] <= n, "tool partition")
    check(r["correct"] == reference["correct"]+r["gained"]-r["lost"]
          and r["gained"] <= n-reference["correct"] and r["lost"] <= reference["correct"],
          "paired mass")
    t = r["task_counts"]
    check(len(t) == tasks and all(
        len(row) == 3 and all(type(x) is int and 0 <= x <= row[0] for x in row) and
        row[0] > 0 and row[::2] == old[::2]
        for row, old in zip(t, reference["task_counts"], strict=True)), "task alignment")
    check(list(map(sum, zip(*t, strict=True))) == [n, r["correct"], reference["correct"]],
          "task totals")
    return data


def compute(root):
    raw, trace, lock = (read(root, k) for k in FILES)
    check(raw["lock"] == trace["lock"] == FILES["dispatch_lock"]
          and trace["code"]["dispatch_results.json"] == FILES["dispatch_results"], "cross-replay")
    result = dict(commit=COMMIT, error_order=FIELDS, panels=PANELS, settlement_eligible=False)
    for rule, width in (("source", 4), ("role", 2)):
        matrix, delta = [], []
        meets = True
        for d, label, n, tasks, actions in PANELS:
            panel = raw[d][label]
            base, candidate = panel["fixed"]["pool"], panel[rule]
            check(lock[d]["best"] == panel["dev_best"] == "pool", "baseline")
            a = counts(base, base, n, tasks)
            b = counts(candidate, base, n, tasks)
            check(panel["single_mac"] == 64*(actions+2)
                  and candidate["mac"] == 64*(actions+width+4), "dense cost")
            check(len(candidate["branch_sizes"]) == width and
                  sum(candidate["branch_sizes"]) == n, "dispatch totals")
            if label == "all":
                r = trace[d][rule]
                check(r["effects"] == 0 and r["decisions"] == n and
                      r["correct"] == candidate["correct"] and
                      r["branches"] == candidate["branch_sizes"], "durable replay")
            diff = [v-u for u, v in zip(a, b, strict=True)]
            delta.append(diff)
            matrix.append([F(c, n) for c in diff])
            ok = sum(diff) < 0 and max(diff[:2]) <= 0
            check(candidate["pass"] is ok, "panel declaration")
            meets &= ok
        check(raw["pass"][rule] is meets, "joint declaration")
        result[rule] = dict(bounds(matrix), delta=delta, dense_extra_mac=64*(width+2),
                            predeclared_pass=meets)
    return result


if __name__ == "__main__":
    print(json.dumps(compute(Path(sys.argv[1])), sort_keys=True, indent=2))
