"""Deterministic conditional bounds in heights, work units and model ticks."""


def require(condition, message):
    if not condition:
        raise ValueError(message)


def natural(*values):
    require(all(type(x) is int and x >= 0 for x in values), "natural integer required")


def capacity(cap):
    r, b = cap
    natural(r, b)


def advance(groups, k, cap):
    """Number served so far after one maximal complete queued prefix."""
    r, b = cap
    while k < len(groups):
        a, c = groups[k]
        if a > r or c > b:
            break
        k += 1
        r -= a
        b -= c
    return k


def need(groups, high):
    """Return exact opportunities at the high floor, or None if insufficient."""
    capacity(high)
    require(groups, "nonempty target prefix required")
    for r, b in groups:
        natural(r, b)
        require(r and b, "positive group dimensions required")
    k = slots = 0
    while k < len(groups):
        end = advance(groups, k, high)
        if end == k:
            return None
        slots += 1
        k = end
    return slots


def high_only(slots, width, quota):
    """Last possible height of the slots-th high opportunity."""
    natural(slots, width, quota)
    require(slots and 1 <= quota <= width, "positive attainable service required")
    periods, rest = divmod(slots - 1, quota)
    return periods * width + width - quota + rest + 1


def guaranteed(groups, low, high, width, quota):
    """Exact latest packing height in a two-floor window model.

    Low applies at every height. At least quota out of every width
    successive heights also guarantee high. (0, 0) can model no service.
    The finite checker deliberately supports widths at most 12.
    """
    capacity(low)
    natural(width, quota)
    require(1 <= width <= 12 and quota <= width, "window outside finite checker")
    slots = need(groups, high)
    require(all(x <= y for x, y in zip(low, high)), "low must be nested")
    if quota == 0:
        return need(groups, low)
    if slots is None:
        return None
    states = {(1,) * (width - 1): 0}
    for h in range(1, high_only(slots, width, quota) + 1):
        after = {}
        for suffix, k in states.items():
            for bit, cap in enumerate((low, high)):
                recent = suffix + (bit,)
                if sum(recent) < quota:
                    continue
                end = advance(groups, k, cap)
                if end < len(groups):
                    key = recent[1:]
                    after[key] = min(after.get(key, len(groups)), end)
        if not after:
            return h
        states = after
    raise ArithmeticError("progress exceeded its high-only bound")


def credit(d, m, upper, width, total):
    """Minimum sum of first d successor credits in an extendible schedule."""
    natural(d, m, upper, width, total)
    require(width and 1 <= m <= upper and width*m <= total <= width*upper,
            "inconsistent successor service")
    a, r = divmod(d, width)
    return a * total + max(r*m, total - (width-r)*upper)


def depth_bound(depth, multiple, inclusion_upper, m, upper, width, total):
    """Both depth and work comparisons are inclusive."""
    natural(depth, multiple, inclusion_upper)
    require(inclusion_upper > 0, "positive inclusion work required")
    credit(0, m, upper, width, total)
    target = multiple * inclusion_upper
    left, right = depth, max(depth, (target + m-1) // m)
    while left < right:
        mid = (left + right) // 2
        if credit(mid, m, upper, width, total) >= target:
            right = mid
        else:
            left = mid + 1
    return left


def observation(height, startup, step, transmission, link, clock, validation, query):
    """Finite ordered FIFO receiver, releases t[h] <= startup + h*step."""
    natural(height, startup, step, transmission, link, clock, validation, query)
    require(height, "positive horizon")
    via_bytes = transmission + link + (height-1)*max(step, transmission, validation)
    via_clock = clock + (height-1)*max(step, validation)
    return startup + step + max(via_bytes, via_clock) + validation + query


def eligible_through(base_height, pack_height, earliest_expiry):
    """A sufficient horizon for the transaction expiry predicate only."""
    natural(base_height, earliest_expiry)
    if pack_height is None:
        return None
    natural(pack_height)
    require(pack_height, "positive horizon")
    return base_height + pack_height <= earliest_expiry
