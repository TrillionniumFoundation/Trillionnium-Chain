"""Minimum integer deadline under replica, per-sender and shared pool quotas.

Every input is a finite sequence. This planner does not send requests, establish
availability, or change version selection. All masks refer to sender indices.
"""
from collections import deque
from pathlib import Path
import runpy

base = runpy.run_path(str(Path(__file__).with_name("grouped_delivery.py")))
require = base["require"]
finish = base["finish"]
capacities = base["capacities"]


def bits(mask):
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit


def augment(adj, start, end, demand):
    """Integral path augmentation. On failure return the source side of a cut."""
    sent = 0
    while sent < demand:
        pred = {start: None}
        queue = deque([start])
        while queue and end not in pred:
            i = queue.popleft()
            for e in adj[i]:
                j, residual, _ = e
                if residual and j not in pred:
                    pred[j] = (i, e)
                    queue.append(j)
        if end not in pred:
            return sorted(pred)
        quantity = demand - sent
        j = end
        while j != start:
            i, e = pred[j]
            quantity = min(quantity, e[1])
            j = i
        j = end
        while j != start:
            i, e = pred[j]
            e[1] -= quantity
            adj[j][e[2]][1] += quantity
            j = i
        sent += quantity
    return None


def plan(share, sender_fee, senders, pools, membership, stripes):
    """Choose distinct share identities, then an available sender per share.

    Each stripe is (sequence of replica masks in role order, missing demand).
    A sender can provide multiple roles. Each sender uses exactly one pool.
    The result is (deadline_ns, assignment, certificate) or None. The (role,
    sender) indices in each row are zero-based, including rows with no demand.
    """
    n, b = len(senders), len(pools)
    require(1 <= b <= 64 and 1 <= n <= 64 and len(membership) == n, "topology")
    require(type(share) is int and share > 0 and type(sender_fee) is int
            and sender_fee >= 0, "bytes")
    for rate, delay in list(senders) + list(pools):
        require(type(rate) is int and rate > 0 and type(delay) is int
                and delay >= 0, "rate or latency")
    require(all(type(p) is int and 0 <= p < b for p in membership), "pool index")
    groups = {}
    total = 0
    unavailable = False
    for row, (masks, q) in enumerate(stripes):
        masks = tuple(masks)
        require(len(masks) <= 64 and type(q) is int and 0 <= q <= 64, "demand")
        require(all(type(m) is int and 0 <= m < (1 << n) for m in masks), "mask")
        unavailable |= sum(bool(m) for m in masks) < q
        if q:
            groups.setdefault((masks, q), []).append(row)
            total += q
    if unavailable:
        return None
    result = [[] for _ in stripes]
    if not total:
        return 0, result, dict(groups=0, shares=0, prior_cut=None)
    classes = sorted(groups.items())
    # Node indices are stable. Source 0, sink 1, then senders, pools,
    # and a group node followed by its role nodes for each nonempty class.
    offset = 2 + n + b
    width = offset + sum(1 + len(masks) for (masks, _), _ in classes)

    def solve(t):
        adj = [[] for _ in range(width)]
        arcs = []
        recover = []

        def edge(i, j, c):
            forward = [j, c, len(adj[j])]
            adj[j].append([i, 0, len(adj[i])])
            adj[i].append(forward)
            arcs.append((i, j, c))
            return forward

        for j, cap in enumerate(capacities(senders, share, sender_fee, total, t)):
            edge(j + 2, 2 + n + membership[j], cap)
        for p, cap in enumerate(capacities(pools, share, 0, total, t)):
            edge(2 + n + p, 1, cap)
        k = offset
        for (masks, q), indices in classes:
            m = len(indices)
            edge(0, k, m*q)
            by_role = []
            for r, mask in enumerate(masks):
                u = k + r + 1
                edge(k, u, m)
                for j in bits(mask):
                    by_role.append((r, j, edge(u, 2 + j, m)))
            k += len(masks) + 1
            recover.append(by_role)
        side = augment(adj, 0, 1, total)
        if side is not None:
            part = set(side)
            cap = sum(c for i, j, c in arcs if i in part and j not in part)
            require(0 in part and 1 not in part and cap < total, "cut")
            return None, dict(at_ns=t, capacity=cap, source_side=side)
        return recover, None

    # A deadline allowing every resource to carry all requested units is feasible.
    hi = max([finish(r, d, share, sender_fee, total) for r, d in senders] +
             [finish(r, d, share, 0, total) for r, d in pools])
    lo = 0
    while hi - lo > 1:
        mid = (hi + lo) // 2
        if solve(mid)[0] is None:
            lo = mid
        else:
            hi = mid
    allocation, _ = solve(hi)
    cut = solve(lo)[1]
    require(cut is not None and allocation is not None, "tight deadline")
    for ((_, q), indices), rows in zip(classes, allocation):
        ptr = 0
        m = len(indices)
        # All units for a role are consecutive, across all its senders.
        for role, sender, arc in rows:
            for _ in range(m - arc[1]):
                result[indices[ptr % m]].append((role, sender))
                ptr += 1
        require(ptr == m*q, "delivery")
    return hi, result, dict(groups=len(classes), shares=total, prior_cut=cut)
