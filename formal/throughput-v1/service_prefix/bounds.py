"""Exact conditional whole-job bounds with parallel branches. Stdlib, Python 3.11.

Stage indices are topological, predecessors are 0-based. All jobs require all
stages. Empty predecessors use the common provider-ready arrival stream.
Use int/Fraction only. c is time per workload unit, t is one service slack.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import accumulate
from typing import NamedTuple


def require(condition, message):
    if not condition:
        raise ValueError(message)


@dataclass(frozen=True)
class Stage:
    parents: tuple[int, ...]
    c: int | F
    t: int | F = 0


class Bounds(NamedTuple):
    delay: int | F
    pending: int | F
    single_path_time: int | F


def bounds(stages, size, burst, rate):
    """O(vertices + edges) exact arithmetic operations. No empirical fitting."""
    values = (size, burst, rate, *(v.c for v in stages), *(v.t for v in stages))
    require(all(type(x) in (int, F) for x in values), "use exact int or Fraction inputs")
    require(stages and 0 < size <= burst and rate >= 0, "domain")
    single, delay = [], []
    for i, v in enumerate(stages):
        require(all(type(k) is int and 0 <= k < i for k in v.parents), "topological order")
        require(v.c >= 0 and v.t >= 0 and rate * v.c <= 1, "nonnegative stable service")
        p = v.t + size * v.c
        prev = max((single[k] for k in v.parents), default=0)
        prev_d = max((delay[k] for k in v.parents), default=0)
        single.append(p + prev)
        delay.append(p + max(prev_d, prev + (burst - size) * v.c))
    return Bounds(max(delay), burst + rate * max(single), max(single))


def prefix(ends):
    """First j jobs all completed by this instant, including unordered service."""
    return list(accumulate(ends, max))


def virtual(arrivals, weights, cost):
    """max_i{arrival_i + cost * weight(i..j)} in linear time for all j."""
    out = []
    for a, w in zip(arrivals, weights, strict=True):
        out.append((max(a, out[-1]) if out else a) + cost * w)
    return out


def required_slack(arrivals, ends, weights, cost):
    require(len(ends) == len(arrivals) and all(x <= y for x, y in zip(arrivals, ends)),
            "job causality or length")
    return max([0] + [d - u for d, u in zip(prefix(ends),
                                            virtual(prefix(arrivals), weights, cost), strict=True)])


def required_burst(arrivals, weights, rate):
    """Exact minimum burst for this finite submission sequence in the closed-index convention."""
    require(arrivals and len(arrivals) == len(weights) and arrivals == prefix(arrivals) and
            min(weights) > 0 and rate >= 0, "ordered arrivals and positive weights")
    peak = current = weights[0]
    for i in range(1, len(arrivals)):
        current = weights[i] + max(0, current - rate * (arrivals[i] - arrivals[i-1]))
        peak = max(peak, current)
    return peak


def peak_pending(arrivals, ends, weights):
    """Exact finite peak. A completion at t has left; an arrival at t has entered."""
    events = {}
    for a, d, w in zip(arrivals, ends, weights, strict=True):
        require(a <= d and w > 0, "causality")
        events[a] = events.get(a, 0) + w
        events[d] = events.get(d, 0) - w
    values = list(accumulate(events[t] for t in sorted(events)))
    require(min(values) >= 0 and values[-1] == 0, "pending balance")
    return max(values)
