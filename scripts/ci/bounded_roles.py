"""Bound active lanes without sacrificing the exact grouped delivery time."""
from fractions import Fraction
from itertools import combinations
from math import ceil
from pathlib import Path
import runpy

g = runpy.run_path(str(Path(__file__).resolve().with_name("grouped_delivery.py")))
require = g["require"]


def bits(mask):
    while mask:
        bit = mask & -mask
        yield bit.bit_length()-1
        mask ^= bit


def union(masks):
    result = 0
    for mask in masks:
        result |= mask
    return result


def components(stripes, available):
    # With the global deadline fixed, disjoint lane sets can be solved separately.
    groups = {}
    parts = []
    for i, (mask, q) in enumerate(stripes):
        if not q:
            continue
        mask &= available
        groups.setdefault((mask, q), []).append(i)
        keep = []
        for part in parts:
            if part & mask:
                mask |= part
            else:
                keep.append(part)
        parts = keep + [mask]
    for part in sorted(parts):
        yield part, sorted((key, ids) for key, ids in groups.items() if key[0] & part)


def solve_part(part, classes, caps, plan, exact_limit):
    ids = [i for _, indices in classes for i in indices]
    need = sum(q*len(rows) for (_, q), rows in classes)
    best = union(plan[i] for i in ids)
    forced = union(mask for (mask, q), _ in classes if mask.bit_count() == q)
    optional = list(bits(part ^ forced))
    count = forced.bit_count()
    lower = max(count, max(q for (_, q), _ in classes))
    cover = {j:sum(len(rows) for (mask, _), rows in classes if mask >> j & 1) for j in bits(part)}
    limit = {j:min(caps[j], degree) for j, degree in cover.items()}
    unconstrained = all(cover[j] == limit[j] for j in cover)
    calls = 0
    proof = []
    checked = 0

    def flow(s, target):
        nonlocal calls
        calls += 1
        return g["feasible"](classes, [c if s >> j & 1 else 0 for j, c in enumerate(caps)], target)

    def full(s):
        return rank(s) == need if unconstrained else flow(s, need) is not None

    def rank(s, lo=0, hi=need):
        # Feasibility for any integral target, including a partial flow.
        if unconstrained:
            return sum(min(q, (s & m).bit_count())*len(rows) for (m, q), rows in classes)
        hi = min(hi, need, sum(limit[j] for j in bits(s)))
        if lo < hi and flow(s, hi) is not None:
            return hi
        while hi-lo > 1:
            mid = (hi+lo)//2
            if flow(s, mid) is None:
                hi = mid
            else:
                lo = mid
        return lo

    # A lane can occur at most once in each incident stripe.
    def first_cover(amount, gains):
        if amount <= 0:
            return 0
        for i, gain in enumerate(sorted(gains, reverse=True), 1):
            amount -= gain
            if amount <= 0:
                return i
        raise ValueError("insufficient marginal bound")

    lower = max(lower, count + first_cover(need-sum(limit[j] for j in bits(forced)),
                                           [limit[j] for j in optional]))
    initial_bound = lower
    nested = sorted(optional, key=lambda j: (-limit[j], -cover[j], j))
    chain = all(limit[a] >= limit[b] and all(not (mask >> b & 1) or mask >> a & 1
                for (mask, _), _ in classes) for a, b in zip(nested, nested[1:]))
    method = "capacity"
    dual = 0
    if lower < best.bit_count() and chain:
        # Every smaller prefix dominates every other equal-size optional set.
        method = "nested"
        left, right = lower-count, best.bit_count()-count
        first = True
        while left < right:
            k = left if first else (left+right)//2
            first = False
            candidate = forced | sum(1 << j for j in nested[:k])
            if full(candidate):
                right, best = k, candidate
            else:
                left = k+1
        lower = count+left
    elif lower < best.bit_count():
        method = "marginals"
        s, value = forced, rank(forced)
        bounds = {j:limit[j] for j in optional}
        load = dict.fromkeys(optional, Fraction(0))
        previous = total = Fraction(0)
        while value < need:
            gain, winner = 0, None
            # Cached marginals are upper bounds by diminishing returns.
            for j in sorted(bounds, key=lambda k: (-bounds[k], k)):
                if bounds[j] <= gain:
                    break
                add = rank(s | (1 << j), value, value+bounds[j])-value
                bounds[j] = add
                if add > gain:
                    gain, winner = add, j
            require(gain > 0, "positive progress")
            residual = need-value
            lower = max(lower, count+first_cover(residual, bounds.values()))
            # Nonnegative combination of coverage inequalities.
            weight = Fraction(1, gain)-previous
            require(weight >= 0, "diminishing returns")
            previous += weight
            total += weight*residual
            for j, cap in bounds.items():
                load[j] += weight*cap
            proof.append([winner, gain, residual])
            del bounds[winner]
            s |= 1 << winner
            value += gain
        if s.bit_count() < best.bit_count():
            best = s
        if proof:
            dual = count+ceil(total/max(load.values()))
            lower = max(lower, dual)
        if lower < best.bit_count() and len(optional) <= exact_limit:
            method = "small_exact"
            for k in range(lower-count, best.bit_count()-count):
                for selection in combinations(optional, k):
                    candidate = forced | sum(1 << j for j in selection)
                    checked += 1
                    if full(candidate):
                        best = candidate
                        break
                else:
                    continue
                break
            lower = best.bit_count()

    # Materialize only if a smaller feasible support has been found.
    if best.bit_count() < union(plan[i] for i in ids).bit_count():
        allocation = flow(best, need)
        require(allocation is not None, "chosen support must carry demand")
        for i in ids:
            plan[i] = 0
        for ((_, q), indices), shares in zip(classes, allocation, strict=True):
            offset = 0
            for lane, qty in shares:
                for _ in range(qty):
                    plan[indices[offset % len(indices)]] |= 1 << lane
                    offset += 1
            require(offset == q*len(indices), "complete allocation")
    actual = union(plan[i] for i in ids)
    require(lower <= actual.bit_count() <= best.bit_count(), "consistent bounds")
    return dict(component=part, forced=forced, method=method, capacity_bound=initial_bound,
                dual_bound=dual if proof else None, greedy_steps=proof, lower=lower,
                upper=actual.bit_count(), active=actual, subset_checks=checked, flow_calls=calls)


def bounded_roles(share, overhead, lanes, stripes, *, exact_limit=10):
    """Return ((minimum_ns, stripe_masks), report), or (None, report).

    Limit local exhaustive search to at most ten optional lanes per component.
    A gap leaves the lane count open. Completion time is always exact.
    """
    require(type(exact_limit) is int and 0 <= exact_limit <= 10, "component cutoff")
    stripes = list(stripes)
    scheduled = g["schedule"](share, overhead, lanes, stripes)
    if scheduled is None:
        return None, dict(reason="infeasible", certified=False)
    deadline, plan = scheduled
    original = union(plan).bit_count()
    caps = g["capacities"](lanes, share, overhead, len(stripes), deadline)
    live = sum(1 << j for j, cap in enumerate(caps) if cap)
    parts = [solve_part(mask, groups, caps, plan, exact_limit)
             for mask, groups in components(stripes, live)]
    lower = sum(p["lower"] for p in parts)
    upper = union(plan).bit_count()
    require(upper == sum(p["upper"] for p in parts) <= original, "valid support")
    loads = [0]*len(lanes)
    for choice, (mask, q) in zip(plan, stripes, strict=True):
        require(choice & mask == choice and choice.bit_count() == q, "distinct allowed roles")
        for j in bits(choice):
            loads[j] += 1
    require(max(g["finish"](r, d, share, overhead, n)
                for (r, d), n in zip(lanes, loads, strict=True)) == deadline, "unchanged minimum")
    return (deadline, plan), dict(baseline_roles=original, lower=lower, upper=upper,
                                  certified=lower == upper, active=union(plan),
                                  control_bytes=upper*overhead, payload_bytes=sum(loads)*share,
                                  components=parts)
