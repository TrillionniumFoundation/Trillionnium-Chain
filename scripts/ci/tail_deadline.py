"""Minimum integer deadline for required full pieces and one optional short tail."""
from collections import Counter
from math import gcd
from pathlib import Path
import runpy

replica = runpy.run_path(str(Path(__file__).with_name("replica_deadline.py")))
equal_plan = replica["plan"]
require = replica["require"]
NS = 10**9


def plan(unit, masks, tail, tail_mask, senders, pools, membership,
         sender_fee=0, reply_fee=0, pool_reply_fee=0):
    """Return (deadline_ns, sender_indices, proof) or None for missing coverage.

    Each full piece has its own replica mask. The mandatory short tail, if
    present, goes last. Use zero length and zero mask for an absent tail.
    Each resource is (bytes_per_second, startup_ns). The sender pays one
    local sender_fee when used, plus reply_fee per piece. The pool sees
    payload plus pool_reply_fee per piece. All amounts are integer bytes.
    """
    n, b = len(senders), len(pools)
    require(1 <= n <= 64 and 1 <= b <= 64 and len(membership) == n, "topology")
    require(all(type(j) is int and 0 <= j < b for j in membership), "pool index")
    specs = list(senders) + list(pools)
    for rate, delay in specs:
        require(type(rate) is int and rate > 0 and type(delay) is int
                and delay >= 0, "rate or latency")
    require(type(unit) is int and type(tail) is int and 0 <= tail < unit, "bytes")
    require(all(type(f) is int and f >= 0 for f in (sender_fee, reply_fee, pool_reply_fee)),
            "fee")
    masks = tuple(masks)
    require(all(type(m) is int and 0 <= m < 1 << n for m in (*masks, tail_mask)),
            "mask")
    require(tail or not tail_mask, "absent tail")
    if 0 in masks or (tail and not tail_mask):
        return None

    # A single grid suffices even with pairwise coprime rates. Rounding a
    # fixed offset down by less than one tick preserves every whole-ns test.
    scale = max(r // gcd(r, NS) for r, _ in specs) if sender_fee or tail else 1
    local, pooled = unit + reply_fee, unit + pool_reply_fee
    width = local // gcd(local, pooled) * pooled
    stripes = [([m], 1) for m in masks]
    counts = Counter(masks)

    def transform(resources, charge, extra):
        return [(r * (width // charge), scale*d + scale*NS*e//r)
                for (r, d), e in zip(resources, extra)]

    def shortage(at, cut, reserved):
        # Extract a sender subset from the source side of the full-piece cut.
        # Report its deficit directly in physical units at the prior deadline.
        subset = sum(1 << (v-2) for v in cut["source_side"] if 2 <= v < 2+n)
        needed = sum(c for m, c in counts.items() if (m & ~subset) == 0)
        slots = []
        for (r, d), e, u in zip(specs, reserved, [local]*n + [pooled]*b):
            slots.append(max(0, ((at-d)*r//NS-e)//u))
        by_pool = [0]*b
        for j in range(n):
            if subset >> j & 1:
                by_pool[membership[j]] += slots[j]
        capacity = sum(min(a, c) for a, c in zip(by_pool, slots[n:]))
        require(capacity < needed, "prior shortage")
        return dict(reason="full", sender_mask=subset, required=needed, capacity=capacity)

    branches = []
    best, order = None, []
    for j in (replica["bits"](tail_mask) if tail else [None]):
        reserved = [sender_fee]*n + [0]*b
        floor_ns = 0
        if j is not None:
            pool = n + membership[j]
            reserved[j] += tail + reply_fee
            reserved[pool] += tail + pool_reply_fee
            for i in (j, pool):
                r, d = specs[i]
                floor_ns = max(floor_ns, d + (NS*reserved[i]+r-1)//r)
        # A resource carrying only the tail is invisible to the full-piece flow.
        lanes = transform(senders, local, reserved[:n])
        groups = transform(pools, pooled, reserved[n:])
        ticks, rows, proof = equal_plan(scale*width, 0, lanes, groups, membership, stripes)
        t = max(floor_ns, (ticks+scale-1)//scale)
        if not t:
            prior = None
        elif t == floor_ns:
            prior = dict(reason="tail", finish_ns=floor_ns)
        else:
            prior = shortage(t-1, proof["prior_cut"], reserved)
        branches.append(dict(tail_sender=j, minimum_ns=t, prior=prior))
        if best is None or t < best:
            best = t
            order = [row[0][1] for row in rows]
            if j is not None:
                order.append(j)
    return best, order, dict(branches=branches)
