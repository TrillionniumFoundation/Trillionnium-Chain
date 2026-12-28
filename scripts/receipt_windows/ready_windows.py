"""Exact readiness bounds for one worker clock and a bracketed observer.

All readings are integer nanoseconds. All arithmetic inside the envelope uses
millionths of a nanosecond. The returned bounds round outward. The point of
interest must occur after request issuance and before response observation.
An elapsed-time contract is optional. It applies to differences on ONE worker
over ONE continuous clock epoch. There is no attempt to infer clock trust.
"""
from dataclasses import dataclass


SCALE = 1_000_000


class Inconsistent(ValueError):
    """The supplied brackets and elapsed-time contract cannot all hold."""


@dataclass(frozen=True)
class Sample:
    issued: int
    started: int
    ready: int
    received: int


@dataclass(frozen=True)
class Window:
    lower: int
    upper: int


def _exact(samples, ppm):
    """Tight simultaneous earliest and latest times in scaled units."""
    if type(ppm) is not int or not 0 <= ppm < SCALE:
        raise ValueError("elapsed error must be an integer in [0, 1000000)")
    points = []
    for i, sample in enumerate(samples):
        a, b, c, d = sample.issued, sample.started, sample.ready, sample.received
        if any(type(x) is not int for x in (a, b, c, d)):
            raise TypeError("integer nanoseconds required")
        if a > d or b > c:
            raise Inconsistent("reversed bracket")
        # Both points are inside the same inclusive client bracket.
        points.extend([(b, 2*i, a*SCALE, d*SCALE), (c, 2*i+1, a*SCALE, d*SCALE)])
    points.sort()
    if not points:
        return []
    low = [p[2] for p in points]
    high = [p[3] for p in points]

    def difference(i):
        elapsed = points[i][0] - points[i-1][0]
        return elapsed * (SCALE - ppm), elapsed * (SCALE + ppm)

    for i in range(1, len(points)):
        least, most = difference(i)
        low[i] = max(low[i], low[i-1] + least)
        high[i] = min(high[i], high[i-1] + most)
    for i in range(len(points)-1, 0, -1):
        least, most = difference(i)
        low[i-1] = max(low[i-1], low[i] - most)
        high[i-1] = min(high[i-1], high[i] - least)
    ordered = [None] * len(points)
    for i, (_, index, _, _) in enumerate(points):
        if low[i] > high[i]:
            raise Inconsistent("no common elapsed-time envelope")
        ordered[index] = (low[i], high[i])
    return ordered


def ready_bounds(samples, ppm):
    """Return one outward-rounded readiness window per input, in input order."""
    scaled = _exact(samples, ppm)
    return [Window(lo // SCALE, -(-hi // SCALE)) for lo, hi in scaled[1::2]]


def kth_ready(windows, k):
    """Bound the k-th available result. Membership is fixed by the caller."""
    if type(k) is not int or not 1 <= k <= len(windows):
        raise ValueError("k must be in 1..len(windows)")
    if any(w.lower > w.upper for w in windows):
        raise Inconsistent("empty window")
    return Window(sorted(w.lower for w in windows)[k-1],
                  sorted(w.upper for w in windows)[k-1])
