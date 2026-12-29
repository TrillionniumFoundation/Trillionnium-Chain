"""Exact sliding-window inequalities for a finite cumulative service trace.

Each point is an integer cut with right-continuous cumulative initial-inclusive
arrivals and completed service in the same scalar unit. All samples belong to
one serial lineage. This arithmetic assumes the supplied bounds.
"""
from bisect import bisect_right
from dataclasses import dataclass


@dataclass(frozen=True)
class Point:
    at: int
    lower: int
    upper: int
    done: int


class Trace:
    def __init__(self, points, end):
        self.points = tuple(points)
        self.end = end
        self.cuts = tuple(p.at for p in self.points)
        if not self.points or self.cuts[0] != 0 or type(end) is not int or end < 1:
            raise ValueError("finite coverage from cut zero required")
        previous = Point(-1, 0, 0, 0)
        for p in self.points:
            if (not all(type(i) is int for i in (p.at, p.lower, p.upper, p.done))
                    or not previous.at < p.at <= end
                    or not previous.lower <= p.lower <= p.upper
                    or p.upper < previous.upper
                    or not previous.done <= p.done <= p.upper):
                raise ValueError("ordered cumulative bounds and service required")
            previous = p

    def at(self, t):
        if not 0 <= t <= self.end:
            raise ValueError("cut outside evidence")
        return self.points[bisect_right(self.cuts, t)-1]

    def pieces(self):
        for p, nxt in zip(self.points, self.cuts[1:]+(self.end+1,)):
            yield p, nxt

    def gap(self, t):
        p = self.at(t)
        return max(0, p.lower - p.done), p.upper - p.done

    def measure(self, s, width):
        """Increments on (s,s+w]. Busy test uses cuts in [s,s+w)."""
        if width <= 0 or s < 0 or s+width > self.end:
            raise ValueError("window outside evidence")
        left, right = self.at(s), self.at(s+width)
        certain = possible = True
        for p, nxt in self.pieces():
            if p.at >= s + width:
                break
            if nxt <= s:
                continue
            certain &= p.lower > p.done
            possible &= p.upper > p.done
        return dict(start=s, low=max(0, right.lower-left.upper),
                    high=right.upper-left.lower, done=right.done-left.done,
                    possible=possible, certain=certain)

    def candidates(self, width):
        if type(width) is not int or not 0 < width <= self.end:
            raise ValueError("invalid width")
        # The increment endpoints change at x and x-w. A new piece enters
        # [s,s+w) at x-w+1. It leaves when s reaches its exclusive end.
        return sorted({0, self.end-width} | {
            z for x in self.cuts for z in (x, x-width, x-width+1)
            if 0 <= z <= self.end-width
        })

    def envelope(self, width):
        """Extrema over all integer starts without iterating through nanoseconds."""
        rows = [self.measure(t, width) for t in self.candidates(width)]
        possible = [x for x in rows if x["possible"]]
        certain = [x for x in rows if x["certain"]]
        return dict(width=width, eligible_starts=self.end-width+1, tested_cuts=len(rows),
                    arrival_max_lower=max(x["low"] for x in rows),
                    arrival_max_upper=max(x["high"] for x in rows),
                    delivery_min=min(x["done"] for x in rows),
                    delivery_max=max(x["done"] for x in rows),
                    busy_min_lower=min((x["done"] for x in possible), default=None),
                    busy_min_upper=min((x["done"] for x in certain), default=None),
                    has_certain_busy=bool(certain), has_possible_busy=bool(possible))
