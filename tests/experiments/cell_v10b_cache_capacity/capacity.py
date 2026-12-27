"""Offline finite placement and exact minimum pulls in a fixed size model."""
from itertools import combinations, product
from math import ceil
import json

# Groups are equal *decoded* payloads. Encoded pieces from distinct
# bindings within a group cannot be combined before decoding.
GROUPS = (
    ((0, 1), 59), ((2, 8), 27), ((3,), 34),
    ((4,), 16_384), ((5, 10), 16_384), ((6, 11), 16_384),
    ((7, 12), 16_384), ((9,), 16_384),
)
N = 3
K = 4
LANE = (22_890 + 4) // 2
SELECTOR = 35
W = {b: 81 + ceil(n / K) for group, n in GROUPS for b in group}
SHARED = tuple(g for g, _ in GROUPS if len(g) == 2)
# Pick one parent representative of each equal-content group.
PARENT = (1, 8, 3, 4, 5, 6, 7)
PARENT_GROUPS = tuple(g for g, _ in GROUPS if 9 not in g)
PAIR = tuple(combinations(range(N), 2))
BASE = (3, 12, 48)  # site bitmasks for labels 0,1 / 2,3 / 4,5
EMPTY = (0, 0, 0)


def width(group):
    return W[group[0]]


def full():
    return {b: BASE for b in W}


def storage(placement):
    """Data extents and one unwrapped control lane per site."""
    return tuple(LANE + sum(W[b] * mask[s].bit_count()
                            for b, mask in placement.items()) for s in range(N))


def pull(placement, online, raw=(), partial=None, lanes=(), demand=GROUPS):
    """A raw hit covers an entire group. Other hits carry a binding and slot.
    Control lanes are distinct by index. Return None for an infeasible pull.
    """
    partial = partial or {}
    available = set(online)
    if len(available | set(lanes)) < 2:
        return None
    costs = [max(0, 2 - len(set(lanes))) * LANE, 0, 0]
    for group, _ in demand:
        if set(group).intersection(raw):
            continue
        options = []
        for b in group:
            mask = partial.get(b, 0)
            known = mask.bit_count()
            for s in available:
                mask |= placement.get(b, EMPTY)[s]
            if mask.bit_count() >= K:
                options.append(max(0, K - known))
        if not options:
            return None
        m = min(options)
        costs[1] += m * width(group)
        costs[2] += m * SELECTOR
    return tuple(costs)


def sumcost(p):
    return sum(p) if p is not None else None


def auxiliary(k, light):
    """For fixed cache labels [0,k), put a cover on the second binding."""
    if k == 0:
        return EMPTY
    sizes = {1: [2, 2, 2], 2: [1, 1, 1], 3: [1, 1, 1]}[k]
    if k != 2:
        sizes[light] -= 1
    start = k
    row = []
    for count in sizes:
        row.append(((1 << count) - 1) << start)
        start += count
    return tuple(row)


def realize(loads, h):
    """Map a minimal count triple to two rows of slot masks.

    h=4 for one binding, h=4+q on a shared class. The second
    binding uses the complement of the known 4-q prefix when q>0.
    """
    sites = sorted(range(3),key=loads.__getitem__)
    t = loads[sites[0]]
    if not (4 <= h <= 8 and 0 <= 2*t <= h and
            sorted(loads)==[t,h-t,h-t]):
        raise ValueError("expected a minimal count triple")

    def block(q, r, offset):
        def bits(start, stop):
            return ((1 << stop)-(1 << start)) << offset
        row = [0,0,0]
        row[sites[0]] = bits(0,r)
        row[sites[1]] = bits(r,q)
        row[sites[2]] = bits(2*r,q+r)
        return tuple(row)

    x = min(t,2)
    return block(4,x,0),block(h-4,t-x,8-h)


def placement(k):
    """Pick an optimal balanced witness for the cold or fixed-prefix profile."""
    main = {b: BASE for b in PARENT + (9,)}
    choices = range(N) if k in (1, 3) else (0,)
    best = None
    for light in product(choices, repeat=len(SHARED)):
        test = main.copy()
        for group, s in zip(SHARED, light, strict=True):
            alternate, = set(group) - set(PARENT)
            test[alternate] = auxiliary(k, s)
        site = storage(test)
        key = max(site), site, light
        if best is None or key < best[0]:
            best = (key, test)
    return best[1]


def transfer(p, k):
    """Worst price with fixed cached pieces on one binding of each shared group.
    All three single-binding groups start empty. Both control lanes are needed.
    """
    costs = set()
    for cached in product(*SHARED):
        masks = dict.fromkeys(cached, (1 << k) - 1)
        for sites in PAIR:
            costs.add(pull(p, sites, partial=masks))
    expected = (2 * LANE,
                4 * sum(width(g) for g, _ in GROUPS if len(g) == 1)
                + (4 - k) * sum(width(g) for g in SHARED),
                (12 + 5 * (4 - k)) * SELECTOR)
    assert costs == {expected}
    return {"cases": len(PAIR) * 2**len(SHARED), "components": expected,
            "bytes": sum(expected)}


def row(k):
    p = placement(k)
    site = storage(p)
    extra = 0 if k == 0 else ceil(3 * (4 - k) / 2)
    floor = 3 * LANE + sum(6 * width(g) for g, _ in GROUPS)
    floor += extra * sum(width(g) for g in SHARED)
    assert sum(site) == floor
    return {"fixed_cache_length": k, "total_B": floor, "peak_B": max(site),
            "site_B": site, "extra_pieces_per_shared_group": extra,
            "transfer": transfer(p, k),
            "placement_masks": {str(i): p[i] for i in sorted(p)}}


def report():
    cold = placement(0)
    examples = {}
    for name, raw, demand in (
        ("both_empty", (), GROUPS),
        ("parent_only", (), tuple(x for x in GROUPS if x[0] in PARENT_GROUPS)),
        ("advance_parent", PARENT, GROUPS),
        ("return_from_child", (0, 2, 3, 9, 10, 11, 12), GROUPS),
        ("both_cached", tuple(W), GROUPS),
    ):
        costs = {}
        for n in range(3):
            possible = {sumcost(pull(cold, live, raw=raw, lanes=lanes, demand=demand))
                        for live in PAIR for lanes in combinations(range(3), n)}
            assert len(possible) == 1
            costs[str(n)] = possible.pop()
        examples[name] = costs
    return {"model": "three sites, one offline, raw extents plus selector and control lanes",
            "slot_B": [W[i] for i in sorted(W)], "control_lane_B": LANE,
            "fixed_prefix": [row(k) for k in range(4)],
            "all_bindings": {"total_B": sum(storage(full())), "site_B": storage(full())},
            "pull_B_by_cached_lane_count": examples}


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, sort_keys=True))
