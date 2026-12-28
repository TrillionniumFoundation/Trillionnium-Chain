"""Exact whole-batch partitions. Requires Python 3.10+ and no external packages."""
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
import argparse
import json


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def positive(x):
    return type(x) is int and x > 0


def components(records):
    """Each row is a pair of positive integer IDs (batch, source equivalence class)."""
    parent, first = {}, {}
    sizes = Counter()

    def find(b):
        while parent[b] != b:
            parent[b] = parent[parent[b]]
            b = parent[b]
        return b

    for b, s in records:
        require(positive(b) and positive(s), "missing batch or source identity")
        sizes[b] += 1
        parent.setdefault(b, b)
        x, y = find(b), find(first.setdefault(s, b))
        if x != y:
            parent[max(x, y)] = min(x, y)
    require(bool(sizes), "empty records")
    batches = defaultdict(list)
    for b in sorted(sizes):
        batches[find(b)].append(b)
    counts = Counter(find(b) for b in first.values())
    return [{"batches": ids, "rows": sum(sizes[b] for b in ids),
             "sources": counts[r]} for r, ids in sorted(batches.items())]


def validate(groups):
    seen = set()
    for g in groups:
        require(positive(g["rows"]) and positive(g["sources"]) and
                g["sources"] <= g["rows"], "component size")
        require(0 < len(g["batches"]) <= g["rows"], "component membership")
        for b in g["batches"]:
            require(positive(b) and b not in seen, "batch identity")
            seen.add(b)
    require(bool(seen), "empty groups")


def masks(sizes, targets):
    """List exact subsets, including multiplicities from distinct equal-size items."""
    wanted = set(targets)
    require(all(map(positive, sizes)) and wanted and all(map(positive, wanted)), "sizes")
    cap = max(wanted)
    out = {k: [] for k in wanted}

    def extend(start, total, mask):
        if total in wanted:
            out[total].append(mask)
        for i in range(start, len(sizes)):
            if total + sizes[i] <= cap:
                extend(i + 1, total + sizes[i], mask | 1 << i)
    extend(0, 0, 0)
    return out


def selected(groups, mask):
    indices = [i for i in range(len(groups)) if mask & 1 << i]
    return {"components": [i + 1 for i in indices],
            "batches": sorted(b for i in indices for b in groups[i]["batches"]),
            **{k: sum(groups[i][k] for i in indices) for k in ("rows", "sources")}}


def nearest(groups, targets=(3000, 1000, 1000), radius=1, fixed_train=False, equal=False):
    """Find all nearest sizes within a bounded integer box. Empty search stays explicit."""
    validate(groups)
    sizes = [g["rows"] for g in groups]
    n = sum(sizes)
    require(len(targets) == 3 and all(map(positive, targets)) and sum(targets) == n,
            "three positive targets summing to the row count required")
    require(type(radius) is int and radius >= 0, "radius")
    a, b, c = targets
    by_vol = {}
    full = (1 << len(groups)) - 1
    for r in range(radius + 1):
        vs = range(max(1, b-r), min(n-2, b+r)+1)
        ts = range(max(1, c-r), min(n-2, c+r)+1)
        absent = (set(vs) | set(ts)) - set(by_vol)
        if absent:
            by_vol.update(masks(sizes, absent))
        found = []
        for v in vs:
            for t in ts:
                u = n - v - t
                if u <= 0 or (fixed_train and u != a) or (equal and v != t):
                    continue
                if max(abs(u-a), abs(v-b), abs(t-c)) != r:
                    continue
                num, best = 0, None
                for mv in by_vol[v]:
                    for mt in by_vol[t]:
                        if mv & mt:
                            continue
                        num += 1
                        xv = selected(groups, mv)["sources"]
                        xt = selected(groups, mt)["sources"]
                        rank = (-min(xv, xt), -(xv+xt), mv, mt)
                        if best is None or rank < best:
                            best = rank
                if num:
                    _, _, mv, mt = best
                    witness = [selected(groups, z) for z in (full ^ (mv | mt), mv, mt)]
                    found.append({"sizes": [u, v, t], "ordered": num, "witness": witness})
        if found:
            return {"distance": r, "ordered": sum(f["ordered"] for f in found),
                    "solutions": sorted(found, key=lambda q: q["sizes"])}
    return {"distance": None, "ordered": 0, "excluded_through": radius, "solutions": []}


def packing(groups, allowed=(1000,)):
    """Count unordered disjoint families, leaving a nonempty training complement."""
    validate(groups)
    rows = [g["rows"] for g in groups]
    pool = sorted(m for v in masks(rows, allowed).values() for m in v)
    full = (1 << len(rows)) - 1
    count = Counter()
    example = ()

    def search(start, used, family):
        nonlocal example
        if family:
            count[len(family)] += 1
            if len(family) > len(example):
                example = family
        for j in range(start, len(pool)):
            if not (used & pool[j]) and (used | pool[j]) != full:
                search(j + 1, used | pool[j], family + (pool[j],))

    search(0, 0, ())
    common_rows = common_sources = None
    for i, j in combinations(pool, 2):
        item = selected(groups, i & j)
        if common_rows is None or item["rows"] < common_rows:
            common_rows = item["rows"]
        if common_sources is None or item["sources"] < common_sources:
            common_sources = item["sources"]
    return {"allowed": sorted(set(allowed)), "single": len(pool),
            "pairs_checked": len(pool) * (len(pool) - 1) // 2, "max_packed": len(example),
            "minimum_common_rows": common_rows,
            "minimum_common_sources": common_sources,
            "families": sorted([k, v] for k, v in count.items()),
            "witness": [selected(groups, i) for i in example]}


def three_count(rows, validation, test):
    """Packed polynomial coefficients. No carry since every coefficient <= 3**n."""
    require(all(map(positive, rows)) and positive(validation) and positive(test), "sizes")
    w = (3**len(rows)).bit_length()
    mask = (1 << ((validation+1)*w)) - 1
    f = [1] + [0]*test
    for x in rows:
        for j in range(test, -1, -1):
            left = (f[j] << (x*w)) & mask if x <= validation else 0
            f[j] = f[j] + left + (f[j-x] if j >= x else 0)
    return (f[test] >> (validation*w)) & ((1 << w) - 1)


def subset_count(rows, target):
    ways = [1] + [0]*target
    for x in rows:
        for j in range(target, x-1, -1):
            ways[j] += ways[j-x]
    return ways[target]


def protected(groups, batch_rows, size):
    """Number of equal-size ordered holdouts with train separated from their union."""
    unions = masks([g["rows"] for g in groups], [2*size])[2*size]
    counts = [subset_count([batch_rows[b-1] for b in selected(groups, m)["batches"]], size)
              for m in unions]
    return {"unions": len(unions), "splittable_unions": sum(bool(k) for k in counts),
            "ordered": sum(counts)}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("file", type=Path)
    p.add_argument("--targets", type=int, nargs=3, default=(3000, 1000, 1000))
    p.add_argument("--radius", type=int, default=1)
    p.add_argument("--equal", action="store_true")
    p.add_argument("--fixed-train", action="store_true")
    args = p.parse_args()
    payload = json.loads(args.file.read_text(encoding="utf-8"))
    groups = components(payload) if isinstance(payload, list) else payload["groups"]
    answer = nearest(groups, args.targets, args.radius, args.fixed_train, args.equal)
    print(json.dumps(answer, indent=2, sort_keys=True))
