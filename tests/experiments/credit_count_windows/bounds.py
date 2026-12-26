"""Conditional deterministic bounds given positive integer weights. No label observations."""
from itertools import accumulate
from math import gcd


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def ratio(p, q):
    need(type(q) is int and type(p) is int and 0 <= p <= q and q > 0, "fraction")
    g = gcd(p, q)
    return p//g, q//g


def positive(weights):
    w = tuple(weights)
    need(w and all(type(x) is int and x > 0 for x in w), "positive integer weights")
    return w


def min_items(w, p, q):
    """Exact single-interval count bound, given at least p/q of its total weight."""
    w = positive(w)
    p, q = ratio(p, q)
    required = p*sum(w)
    return next(i for i, v in enumerate(accumulate(sorted(w, reverse=True), initial=0))
                if v*q >= required)


def range_bound(w, p, q):
    """Ceiling of the weight-range-only conversion, equation 13 of the work contract."""
    w = positive(w)
    p, q = ratio(p, q)
    top = len(w)*p*min(w)
    bot = p*min(w)+(q-p)*max(w)
    return (top+bot-1)//bot


def pack(w, p, q, width, all_lengths):
    """Use only disjoint constrained intervals. No double-counting overlapping labels."""
    w = positive(w)
    p, q = ratio(p, q)
    need(type(width) is int and 1 <= width <= len(w) and type(all_lengths) is bool, "lengths")
    best = [0]
    for h in range(1, len(w)+1):
        value = best[-1]
        for size in range(width, (h if all_lengths else min(h, width))+1):
            value = max(value, best[h-size]+min_items(w[h-size:h], p, q))
        best.append(value)
    return best[-1]


def exact(w, p, q, width, all_lengths):
    """Finite sliding-window count floor. No assignments or protocol actions are emitted."""
    w = positive(w)
    p, q = ratio(p, q)
    need(type(width) is int and 1 <= width <= len(w) and type(all_lengths) is bool, "lengths")
    span = min(len(w), 2*width-1 if all_lengths else width)
    need(span <= 16, "finite analysis limited to span 16")
    # Low bit denotes the most recent label. The key retains at most span-1 labels.
    mask = (1 << (span-1))-1
    states = {0: 0}
    peak = 1
    for h in range(1, len(w)+1):
        # Use signed integer excesses. Test every newly closed primitive interval.
        layer = {}
        tail = w[max(0, h-span):h][::-1]
        for key, cost in states.items():
            for bit in (0, 1):
                word = (key << 1) | bit
                excess = 0
                for i, weight in enumerate(tail):
                    excess += weight*(q*((word >> i) & 1)-p)
                    if i+1 >= width and excess < 0:
                        break
                else:
                    suffix = word & mask
                    score = cost+bit
                    if score < layer.get(suffix, h+1):
                        layer[suffix] = score
        need(layer, "no states")
        states = layer
        peak = max(peak, len(states))
    return min(states.values()), peak
