"""Independent rational reconstruction of the synthetic SDK experiment."""
from fractions import Fraction as F
from hashlib import sha1, sha256
from itertools import combinations
import json
from pathlib import Path
import struct
import sys

PIN = "e210879320a5c750bacfd5429c38f9d1f8aee754"
TOOLS = ["get_order_details", "get_product_details", "get_user_details", "calculate"]
ACTION = [6, 7, 8, 1]
CUE = [6, 8, 20, 5]
MODES = ("bag", "union", "first", "unique", "manual")
STATES = ("forward", "opposite", "reverse", "empty", "same", "left", "complement", "right")


def check(ok):
    if not ok:
        raise ValueError("SDK evidence mismatch")


def read(path):
    data = Path(path).read_bytes()
    check(sha1(b"blob %d\0" % len(data)+data).hexdigest() == PIN)
    return json.loads(data)


def learn(rows, count):
    # Inactive coordinates have a positive diagonal only and zero RHS.
    keys = sorted(set().union(*(x for x, _ in rows)))
    size = len(keys)
    m = [[F(4*(i == j)) for j in range(size+count)] for i in range(size)]
    for active, labels in rows:
        for i in active:
            v = m[keys.index(i)]
            for j in active:
                v[keys.index(j)] += 1
            for y in labels:
                v[size+y] += 1
    # Positive leading principal minors by construction.
    for j in range(size):
        scale = m[j][j]
        check(scale > 0)
        m[j] = [x/scale for x in m[j]]
        for i in range(size):
            if i != j and m[i][j]:
                c = m[i][j]
                m[i] = [x-c*y for x, y in zip(m[i], m[j])]
    return [{k: round(m[i][size+t]*(1 << 24)) for i, k in enumerate(keys)} for t in range(count)]


def features(z, past):
    count = len(past)
    active = {64, *(40+c for c in z)}
    if count < 2:
        active.add(1)
    if count >= 4:
        active.add(2)
    if past:
        active |= {0, 8+ACTION[past[-1]], *(24+ACTION[p] for p in past)}
    return active


def curriculum(name):
    full = [0, 1, 2, 3]
    parts = {"forward": [full], "opposite": [full, full[::-1]], "reverse": [full[::-1]],
             "empty": [], "same": [full, full], "left": [[0, 1]], "right": [[3, 2]],
             "complement": [[0, 1], [3, 2]]}
    for subset in parts[name]:
        for depth in (1, 2):
            for plan in combinations(subset, depth):
                for noise in (None, 21, 17, 16):
                    z = {CUE[t] for t in plan}
                    if noise is not None:
                        z.add(noise)
                    yield z, plan


def heads(name):
    demand = list(curriculum(name))
    stages = [[], []]
    table = {}
    for z, plan in demand:
        if len(z) == 1:
            table[next(iter(z))] = plan[0]
        for i in range(len(plan)+1):
            label = ACTION[plan[i]] if i < len(plan) else 0
            stages[int(i > 0)].append((features(z, plan[:i]), [label]))
    return len(demand), table, learn(demand, 4), [learn(rows, 16) for rows in stages]


def score(matrix, active):
    return [sum(w.get(i, 0) for i in active) for w in matrix]


def path(method, target, models):
    seen, table, bag, stages = models
    z = {15, *(CUE[i] for i in target)}
    if method == "manual":
        return sorted((CUE.index(k) for k in z if k in CUE), key=ACTION.__getitem__), False
    if not seen:
        return [], True
    if method == "union":
        return sorted([v for k, v in table.items() if k in z], key=ACTION.__getitem__), False
    if method == "bag":
        s = score(bag, z)
        return sorted([i for i, v in enumerate(s) if v >= 1 << 23],
                      key=lambda i: (-s[i], ACTION[i])), False
    visited = []
    for _ in range(5):
        s = score(stages[int(bool(visited))], features(z, visited))
        if method == "unique" and s.count(max(s)) != 1:
            return visited, True
        t = s.index(max(s))
        if t == 0:
            return visited, False
        if t not in ACTION or ACTION.index(t) in visited:
            return visited, True
        visited.append(ACTION.index(t))
    raise AssertionError("impossible fifth distinct tool")


def panel(method, sizes, models):
    r = dict(calls=0, correct=0, changed=0, missed=0, extra=0, count=0, refused=0,
             paths=[], rejected=[])
    for depth in sizes:
        for plan in combinations(range(4), depth):
            items, abstain = path(method, plan, models)
            got, target = set(items), set(plan)
            other = target ^ {3} if depth >= 3 else target
            if abstain:
                r["rejected"].append(r["count"])
            r["paths"].append(items)
            r["missed"] += len(target-got)
            r["extra"] += len(got-target)
            r["calls"] += len(items)
            r["refused"] += abstain
            r["count"] += 1
            r["correct"] += not abstain and target == got
            r["changed"] += not abstain and other == got
    return r


def verify(data):
    rows = {}
    check(data["tools"] == TOOLS and data["sdk_runs"] == 600 and data["lessons"] == 184)
    check([v["name"] for v in data["states"]] == list(STATES))
    for info in data["states"]:
        key = info["name"]
        models = heads(key)
        packed = b"".join(struct.pack("<q", row.get(k, 0)) for row in models[2] for k in range(24))
        check(info["received"] == models[0] and info["singletons"] == len(models[1]))
        check(sha256(packed).hexdigest() == info["counts"])
        check(set(info["results"]) == set(MODES))
        item = {}
        for mode in MODES:
            a, b = panel(mode, (1, 2), models), panel(mode, (3, 4), models)
            check(info["results"][mode] == dict(familiar=a, compose=b))
            item[mode] = [a[k]+b[k] for k in ("correct", "changed", "calls")]
        rows[key] = item
    return rows


if __name__ == "__main__":
    print(json.dumps(verify(read(sys.argv[1])), sort_keys=True))
