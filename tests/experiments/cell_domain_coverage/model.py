"""Deterministic delivery model over the existing two-generation synthetic Cell fixture."""
from collections import Counter, deque
from itertools import combinations, product
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"cell_multisource_delivery"))
import materials

DOMAINS = "ABCD"
PAIRS = tuple(a | b for a, b in combinations((1, 2, 4, 8), 2))
ROLES = materials.PATHS+("runtime.bin",)
PROFILE = {"cold": 34, "update": 11, "separate": 68, "joint": 45}
LAYOUTS = {
    "cluster": (3, 3, 3, 3, 3),
    "bottleneck": (3, 3, 12, 12, 12),
    "aligned": (3, 5, 10, 12, 12),
    "star": (3, 5, 9, 6, 12),
}


ROTATED = (3, 9, 6, 12, 12)


def label(mask):
    return "".join(c for i, c in enumerate(DOMAINS) if mask >> i & 1)


def fixture():
    old, a = materials.release(2)
    new, b = materials.release(3, bytes.fromhex(a["root"]))
    seen, by_role, objects = {}, [], []
    for role, (u, v) in enumerate(zip(old, new, strict=True)):
        left, right = (materials.pieces(f["data"]) for f in (u, v))
        by_role.append((left, right))
        objects.append(dict(name=ROLES[role], sizes=[len(f["data"]) for f in (u, v)],
                            pieces=[len(left), len(right)], common=len(set(left) & set(right))))
        for piece in left+right:
            previous = seen.setdefault(piece, role)
            if previous != role:
                raise ValueError("cross-role piece reuse changes the fixture")
    jobs = {name: [] for name in PROFILE}
    offsets = {"common": 0, "old": 2, "new": 5}
    for role, (left, right) in enumerate(by_role):
        if len(set(left)) != len(left) or len(set(right)) != len(right):
            raise ValueError("repeated bytes within one member")
        for payload in dict.fromkeys(left+right):
            group = "common" if payload in left and payload in right else (
                "old" if payload in left else "new")
            pair = PAIRS[offsets[group] % 6]
            offsets[group] += 1
            item = (role, len(payload), pair)
            jobs["joint"].append(item)
            if group != "old":
                jobs["cold"].append(item)
            if group == "new":
                jobs["update"].append(item)
            jobs["separate"].extend([item]*(2 if group == "common" else 1))
    payloads = [f["data"] for f in old+new]
    storage = dict(separate_files=2*sum(map(len, payloads)),
                   equal_files=2*sum(map(len, set(payloads))),
                   equal_pieces=2*sum(map(len, seen)))
    facts = dict(roles=objects, roots=[a["root"], b["root"]], storage_bytes=storage,
                 manifests=len({f["key"] for f in old+new}),
                 work={k: dict(pieces=len(v), payload=sum(x[1] for x in v),
                               per_role=[sum(r == j for r, _, _ in v) for j in range(5)])
                       for k, v in jobs.items()})
    return facts, jobs


def placement(work, mapping):
    return Counter(pair if mapping is None else mapping[role] for role, _, pair in work)


def robust(supply, lost, ingress=3, n=4):
    """Exact integer transfer horizon for any up to lost simultaneous domain losses."""
    horizon = 0
    for subset in range(1 << n):
        demand = sum(q for mask, q in supply.items() if not mask & ~subset)
        rate = min(ingress, max(0, subset.bit_count()-lost))
        if demand and not rate:
            return None
        if demand:
            horizon = max(horizon, (demand+rate-1)//rate)
    return horizon


def dispatch(supply, online, ingress):
    """Capacitated bipartite matching via shortest augmenting paths. One unit is one piece."""
    origin, sink = ("source",), ("sink",)
    residual = {}

    def arc(a, b, capacity):
        residual.setdefault(a, {})[b] = capacity
        residual.setdefault(b, {})[a] = 0

    for mask, count in supply.items():
        arc(origin, ("need", mask), count)
    for t, (active, quota) in enumerate(zip(online, ingress, strict=True)):
        arc(("slot", t), sink, quota)
        for d in range(active.bit_length()):
            if active & (1 << d):
                seat = ("upload", t, d)
                arc(seat, ("slot", t), 1)
                for mask in supply:
                    if mask & (1 << d):
                        arc(("need", mask), seat, 1)
    while True:
        path, queue = {origin: None}, deque([origin])
        while queue and sink not in path:
            v = queue.popleft()
            for w, cap in residual[v].items():
                if cap and w not in path:
                    path[w] = v
                    queue.append(w)
        if sink not in path:
            break
        v = sink
        while v != origin:
            u = path[v]
            residual[u][v] -= 1
            residual[v][u] += 1
            v = u
    schedule = []
    for tag, edges in residual.items():
        if tag[0] == "upload":
            for key, amount in edges.items():
                if key[0] == "need" and amount:
                    schedule.append((tag[1], tag[2], key[1]))
    return sorted(schedule)


def window(supply, active, ingress, n=4):
    """Compute an exact cut with time-varying domain availability and receiver capacity."""
    value, witness = 0, {}
    for subset in range(1 << n):
        need = sum(q for mask, q in supply.items() if not mask & ~subset)
        room = sum(min(q, (state & subset).bit_count())
                   for state, q in zip(active, ingress, strict=True))
        if need-room > value:
            value = need-room
            witness = dict(domains=label(subset), required=need, available=room)
    count = len(dispatch(supply, active, ingress))
    if count != sum(supply.values())-value:
        raise ValueError("cut disagrees with time-expanded scheduling")
    return dict(pieces_scheduled=count, shortfall=value, witness=witness,
                aggregate=sum(min(q, s.bit_count()) for q, s in zip(ingress, active, strict=True)))


def aligned_search(facts):
    """Enumerate all six choices of pair independently for each of five roles."""
    weights = {k: v["per_role"] for k, v in facts["work"].items()}
    hist = {k: Counter() for k in weights}
    simultaneous = 0
    file_optima = 0
    coverage = Counter()
    # For four domains and f=1, cuts with one pair, one triple and all four suffice.
    for layout in product(PAIRS, repeat=5):
        subsets = [[j for j, mask in enumerate(layout) if not mask & ~s]
                   for s in PAIRS+(7, 11, 13, 14)]
        good = file_good = True
        for name, w in weights.items():
            delays = [sum(w[j] for j in row) for row in subsets]
            horizon = max(max(delays[:6]), (max(delays[6:])+1)//2, (sum(w)+2)//3)
            hist[name][horizon] += 1
            good &= horizon == PROFILE[name]
            file_good &= horizon == max(PROFILE[name], max(w))
        simultaneous += int(good)
        file_optima += int(file_good)
        coverage[6-len(set(layout))] += 1
    return dict(count=len(PAIRS)**5, all_volume_minima=simultaneous,
                all_file_aligned_minima=file_optima,
                two_loss_live_pairs={str(k): v for k, v in sorted(coverage.items())},
                horizons={k: {str(t): q for t, q in sorted(h.items())} for k, h in hist.items()})


def intact(demands, masks):
    """One complete member per source. Minimize peak assigned peer-response bytes."""
    cases = {}
    for lost in range(4):
        choices = [[d for d in range(4) if d != lost and masks[r] & (1 << d)]
                   for r, amount in enumerate(demands) if amount]
        best = None
        for assignment in product(*choices):
            load = [0]*4
            for provider, cost in zip(assignment, filter(None, demands), strict=True):
                load[provider] += cost
            option = (max(load), assignment)
            if best is None or option < best:
                best = option
        if best is None:
            return None
        cases[DOMAINS[lost]] = dict(peak=best[0], sources="".join(DOMAINS[i] for i in best[1]))
    return dict(worst=max(x["peak"] for x in cases.values()), by_missing_domain=cases)


def rotate(facts, jobs):
    """Both copies of each version are complete files. Common pieces can use either version."""
    x, y = LAYOUTS["aligned"], ROTATED
    counts = {k: Counter() for k in ("cold2", "cold3", "update", "joint", "separate")}
    added = [0]*4
    for role, (p, q) in enumerate(zip(x, y, strict=True)):
        common = facts["roles"][role]["common"]
        old, new = facts["roles"][role]["pieces"]
        counts["cold2"][p] += old
        counts["cold3"][q] += new
        counts["update"][q] += new-common
        counts["separate"][p] += old
        counts["separate"][q] += new
        counts["joint"][p | q] += common
        counts["joint"][p] += old-common
        counts["joint"][q] += new-common
        def mass(name):
            return sum(size for r, size, _ in jobs[name] if r == role)
        old_bytes = mass("joint")-mass("update")
        new_bytes = mass("cold")
        shared_bytes = old_bytes-mass("joint")+new_bytes
        for d in range(4):
            bit = 1 << d
            added[d] += old_bytes*bool(p & bit)+new_bytes*bool(q & bit)
            added[d] -= shared_bytes*bool(p & q & bit)
    buckets = {k: {label(mask): q for mask, q in supply.items() if q}
               for k, supply in counts.items()}
    return dict(first=list(map(label, x)), second=list(map(label, y)),
                groups=buckets, one_loss={k: robust(c, 1) for k, c in counts.items()},
                payload_by_domain=added, storage_bytes=sum(added))


def report():
    facts, jobs = fixture()
    designs = {}
    for name, layout in dict(**LAYOUTS, striped=None).items():
        slots = {}
        for profile, work in jobs.items():
            supply = placement(work, layout)
            slots[profile] = dict(groups={label(k): v for k, v in sorted(supply.items())},
                                  no_loss=robust(supply, 0), one_loss=robust(supply, 1),
                                  two_loss_intact=sum(mask not in supply for mask in PAIRS))
        storage = [sum(size for role, size, pair in jobs["joint"]
                       if (layout[role] if layout else pair) & (1 << d)) for d in range(4)]
        designs[name] = dict(slots=slots, payload_by_domain=storage)
    # Sizes reconstructed independently from the multi-source frame oracle in verify.py.
    intact_costs = {"cold": [525140, 525140, 525140, 384, 370],
                    "update": [0, 262687, 262687, 0, 370]}
    files = {layout: {profile: intact(costs, masks) for profile, costs in intact_costs.items()}
             for layout, masks in LAYOUTS.items()}
    shifted = rotate(facts, jobs)
    both = LAYOUTS["aligned"]+ROTATED
    shifted["fixed_member_sources"] = dict(
        response_bytes=intact(intact_costs["cold"]+intact_costs["update"], both),
        piece_slots=intact(facts["work"]["cold"]["per_role"]+
                           facts["work"]["update"]["per_role"], both))
    active = [11]*12+[13]*12+[9]*16
    star = placement(jobs["cold"], LAYOUTS["star"])
    example = {str(t): window(star, active+[9]*(t-40), [3]*t) for t in (40, 42, 43)}
    return dict(fixture=facts, plans=designs, rotated=shifted, search=aligned_search(facts),
                per_domain_response_budget=files, windows=example)


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True, indent=2))
