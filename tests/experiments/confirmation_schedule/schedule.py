"""Finite costs of successful confirmation observations on one fixed branch.

No production execution, cryptographic operations, state writes or remote requests.
Run with Python 3.11 or later from a checkout containing the pinned public files.
"""
from collections import deque
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DEPTH = 6
LIMIT = 256
TICK = 10
PINS = {
    "config/pon/devnet-v1.json":
        "4491b96ead11a020e8d71f27713368b65e663eef5cfc6fd0800a166b0c2a20d4",
    "trillionnium/crates/trnm-pon-node/src/store.rs":
        "9d79fd3c37db4a664d0a01b89e943276e07d2800cc64cb4986a1452ccf8fb820",
    "trillionnium/crates/trnm-pon-node/src/store/growth/confirmation.rs":
        "b80069fdbe8c508b560838db8220ce2de3a519f4875de666bf8031248674d431",
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def check_inputs(root=ROOT):
    for name, digest in PINS.items():
        require(sha256((root / name).read_bytes()).hexdigest() == digest, name)
    cfg = json.loads((root / "config/pon/devnet-v1.json").read_bytes())
    require(cfg["not_mainnet"] is True and cfg["production_activation"] is False, "scope")
    require((cfg["confirmation_depth"], cfg["confirmation_work_multiplier"],
             cfg["target_spacing_seconds"], cfg["retarget_interval"],
             cfg["max_transactions"]) == (DEPTH, DEPTH, TICK, 16, LIMIT), "fixture")


def natural(n):
    return type(n) is int and n >= 0


def validate(counts, w, cap):
    require(natural(w) and natural(cap) and 1 <= cap <= LIMIT, "window or capacity")
    require(len(counts) > 0 and all(map(natural, counts)), "release counts")


def releases(counts, w, cap):
    """One release height per transaction. Here each release identifies one included body."""
    validate(counts, w, cap)
    return tuple(i + DEPTH for i, n in enumerate(counts, 1) for _ in range(n))


@dataclass(frozen=True)
class Batch:
    height: int
    eligible: tuple[int, ...]


def offline(counts, w, cap=LIMIT):
    """Pack backwards, with at most cap transactions per call."""
    items = releases(counts, w, cap)
    result = []
    end = len(items)
    while end:
        height = items[end - 1]
        start = end - 1
        while start and end - start < cap and items[start - 1] >= height - w:
            start -= 1
        result.append(Batch(height, items[start:end]))
        end = start
    return result[::-1]


def online(counts, w, cap=LIMIT):
    """No advance knowledge. Release arrivals first at each height, then flush batches."""
    validate(counts, w, cap)
    pending = deque()
    result = []
    for i in range(len(counts) + w):
        h = DEPTH + i + 1
        if i < len(counts):
            pending.extend([h] * counts[i])
        while pending and (len(pending) >= cap or pending[0] + w <= h):
            q = tuple(pending.popleft() for _ in range(min(cap, len(pending))))
            result.append(Batch(h, q))
    require(not pending, "unserved requests")
    return result


def score(plan, counts, w, cap=LIMIT):
    """Require one query per transaction in eligibility order for these two policies."""
    items = releases(counts, w, cap)
    require(tuple(r for b in plan for r in b.eligible) == items, "coverage")
    require(all(p.height <= q.height for p, q in zip(plan, plan[1:])), "order")
    links = bodies = wait = 0
    for b in plan:
        require(natural(b.height) and 1 <= len(b.eligible) <= cap, "batch size")
        require(all(0 <= b.height - r <= w for r in b.eligible), "deadline")
        links += b.height
        bodies += len(set(b.eligible))
        wait += sum(b.height - r for r in b.eligible)
    return links, len(plan), bodies, wait


def dense(n, w):
    """One call can hold all eligible items from w+1 consecutive heights."""
    require(natural(n) and n > 0 and natural(w), "dense fixture")
    stride = w + 1
    calls = (n + w) // stride
    return calls * (n + DEPTH) - stride * calls * (calls - 1) // 2, calls


def verify_dense():
    """Enumerate optional service heights. The last call is at the last release."""
    checks = candidates = feasible = 0
    for n, w in product(range(1, 15), range(4)):
        best = None
        ways = 0
        for mask in range(1 << (n - 1)):
            candidates += 1
            times = [k + DEPTH + 1 for k in range(n - 1) if mask & (1 << k)]
            times.append(n + DEPTH)
            if any(q - p > w + 1 for p, q in zip([DEPTH] + times, times)):
                continue
            feasible += 1
            links = sum(times)
            if best is None or links < best:
                best, ways = links, 1
            elif best == links:
                ways += 1
        require(best == dense(n, w)[0] and ways == 1, "closed form")
        checks += 1
    return dict(cases=checks, candidate_sets=candidates, feasible_sets=feasible)


def unrestricted(counts, w, cap):
    """Small reference. Enumerate all set partitions, including noncontiguous groups."""
    items = releases(counts, w, cap)
    require(len(items) <= 8, "finite reference size")

    @lru_cache(None)
    def optimum(mask):
        if mask == 0:
            return (0, 0, 0, 0)
        best = None
        group = mask
        while group:
            if group & (mask & -mask) and group.bit_count() <= cap:
                chosen = [r for i, r in enumerate(items) if group & (1 << i)]
                h = max(chosen)
                if h - min(chosen) <= w:
                    a, b, c, d = optimum(mask ^ group)
                    trial = (a + h, b + 1, c + len(set(chosen)),
                             d + sum(h - r for r in chosen))
                    best = trial if best is None else min(best, trial)
            group = (group - 1) & mask
        require(best is not None, "no reference partition")
        return best

    result = optimum((1 << len(items)) - 1)
    optimum.cache_clear()
    return result


def verify_capacity():
    cases = exact = tight = more_bodies = 0
    for counts in product(range(3), repeat=4):
        if not any(counts):
            continue
        for w, c in product(range(4), range(1, 5)):
            ref = unrestricted(counts, w, c)
            g = score(offline(counts, w, c), counts, w, c)
            o = score(online(counts, w, c), counts, w, c)
            require(g[:2] == ref[:2] and o[1] == ref[1], "minimum links or calls")
            require(ref[0] <= o[0] <= ref[0] + w * ref[1], "online excess")
            cases += 1
            exact += o[0] == ref[0]
            tight += w > 0 and o[0] == ref[0] + w * ref[1]
            more_bodies += g[2] > ref[2]
    return dict(cases=cases, online_exact_links=exact, online_tight_positive=tight,
                offline_more_bodies_than_tiebreak=more_bodies)


def supply_inputs(a, b, w, cap):
    validate(a, w, cap)
    require(len(b) == len(a) + w and all(map(natural, b)), "full service horizon")


def feasible(a, b, w, cap=LIMIT):
    """Every contiguous interval of releases fits its combined service window."""
    supply_inputs(a, b, w, cap)
    for start in range(len(a)):
        need = 0
        slots = cap * sum(b[start:start + w])
        for end in range(start, len(a)):
            need += a[end]
            slots += cap * b[end + w]
            if need > slots:
                return False
    return True


def minimum_batches(a, w, cap=LIMIT):
    validate(a, w, cap)
    bound = 0
    for start in range(len(a)):
        need = 0
        for end in range(start, len(a)):
            need += a[end]
            slots = cap * (end - start + 1 + w)
            bound = max(bound, (need + slots - 1) // slots)
    return bound


def earliest_deadline(a, b, w, cap=LIMIT):
    """Use all available service when needed. Do not wait to fill a batch."""
    supply_inputs(a, b, w, cap)
    queue = deque()
    for t, calls in enumerate(b):
        if t < len(a):
            queue.extend([t + w] * a[t])
        for _ in range(min(len(queue), calls * cap)):
            queue.popleft()
        if queue and queue[0] <= t:
            return False
    return not queue


def assignment(a, b, w, cap):
    """A separate finite reference. Place each unit directly into a service slot."""
    supply_inputs(a, b, w, cap)
    require(sum(a) <= 6, "finite supply size")
    free = [cap * x for x in b]
    jobs = [t for t, count in enumerate(a) for _ in range(count)]

    def place(i):
        if i == len(jobs):
            return True
        r = jobs[i]
        for t in range(r + w, r - 1, -1):
            if free[t] > 0:
                free[t] -= 1
                if place(i + 1):
                    return True
                free[t] += 1
        return False

    return place(0)


def verify_supply():
    cases = possible = 0
    for a in product(range(3), repeat=3):
        if not any(a):
            continue
        for w, cap in product(range(4), (1, 2)):
            m = minimum_batches(a, w, cap)
            require(earliest_deadline(a, [m] * (len(a) + w), w, cap), "constant upper")
            require(m > 0 and not earliest_deadline(a, [m - 1] * (len(a) + w), w, cap),
                    "constant lower")
            for b in product(range(3), repeat=len(a) + w):
                valid = feasible(a, b, w, cap)
                require(valid == earliest_deadline(a, b, w, cap) == assignment(a, b, w, cap),
                        "service allocation")
                cases += 1
                possible += valid
    return dict(cases=cases, feasible=possible, infeasible=cases - possible)


def describe(plan, counts, w):
    links, calls, bodies, extra = score(plan, counts, w)
    lateness = sorted(b.height - r for b in plan for r in b.eligible)
    return dict(links=links, calls=calls, body_checks=bodies, items=len(lateness),
                extra_transaction_blocks=extra,
                mean_logical_s=round(TICK * (DEPTH + extra / len(lateness)), 3),
                p95_logical_s=TICK * (DEPTH + lateness[(95 * len(lateness) - 1) // 100]),
                max_logical_s=TICK * (DEPTH + max(lateness)))


def record():
    check_inputs()
    mixed = [1, 2, 4, 8] * 16
    schedules = []
    for w in range(4):
        g = describe(offline(mixed, w), mixed, w)
        o = describe(online(mixed, w), mixed, w)
        require((g["links"], g["calls"]) == dense(len(mixed), w), "mixed dense condition")
        schedules.append(dict(extra_blocks=w, offline=g, online=o))
    volume = []
    for n in (1, 8, 64, 96, 128, 192, 256):
        a = [n] * 64
        volume.append(dict(per_height=n, extra_blocks=3,
                           offline=describe(offline(a, 3), a, 3),
                           online=describe(online(a, 3), a, 3)))
    profiles = [[512], [768], [1024], [512] * 4]
    return dict(scope="fixed-branch synthetic observation schedules", native_execution=False,
                production_qualification=False, wall_time_certified=False,
                source_sha256=PINS, limit=LIMIT, tick_seconds=TICK, depth=DEPTH,
                dense_enumeration=verify_dense(), capacity_enumeration=verify_capacity(),
                supply_enumeration=verify_supply(), mixed=schedules, volume=volume,
                constant_supply=[dict(eligible=a, calls_per_height_w0_to_w3=[
                    minimum_batches(a, w) for w in range(4)]) for a in profiles])


if __name__ == "__main__":
    print(json.dumps(record(), sort_keys=True, indent=2))
