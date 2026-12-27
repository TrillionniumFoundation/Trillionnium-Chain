"""Deterministic FIFO service at fixed nominal cuts. All arithmetic is exact."""
import argparse
from dataclasses import dataclass
from fractions import Fraction as F
from hashlib import sha256
import json
from math import ceil, floor
from pathlib import Path


PATH = Path(__file__).resolve().parent
PLAN = "d5a29dbf66d14b99c226cf120f68bbac4576e510af8230c81f9d9c6da148c3f4"
DEADLINES = (6, 60, 66, 76, 90, 120, 130, 136)
LAG = 6


def check(value, why):
    if not value:
        raise ValueError(why)


@dataclass(frozen=True)
class Pattern:
    k: int
    empty: int
    batch: int = 256
    tick: int = 10
    depth: int = 6

    def __post_init__(self):
        check(self.k > 0 and self.batch > 0 and self.tick > 0 and
              self.empty >= 0 and self.depth >= 0, "positive service")

    @property
    def slots(self):
        return self.k + self.empty

    @property
    def period(self):
        return self.slots * self.tick

    @property
    def capacity(self):
        return F(self.batch * self.k, self.period)

    def open(self, j):
        return (j - 1) % self.slots < self.k

    def wait_bound(self, rate, whole):
        check(0 < rate <= self.capacity, "sustainable rate required")
        assembly = F(self.batch - 1, rate) if whole else F(0)
        return self.tick * (self.empty + 1) + assembly


@dataclass(frozen=True)
class Trace:
    offered: int
    admitted: int
    initial_needed: int
    groups: tuple


def cells(pattern, rate, stop):
    """Cutoff ownership is constant on each [a,b) for theta in [0,1)."""
    edges = {F(0), F(1)}
    for j in range(1, stop + 1):
        edges.add((-rate * pattern.tick * j) % 1)
    edges = sorted(edges)
    return list(zip(edges, edges[1:]))


def trace(pattern, rate, theta, horizon, stop, whole):
    """FIFO rank intervals [first,last]. Intake stops just after the stop cut."""
    check(rate > 0 and 0 <= theta < 1 and 0 < stop <= horizon, "domain")
    admitted = stock = offered = slots = 0
    groups = []
    for j in range(1, horizon + 1):
        offered = floor(rate * pattern.tick * min(j, stop) + theta)
        if not pattern.open(j):
            continue
        slots += 1
        stock = max(stock, slots * pattern.batch - offered)
        taken = min(pattern.batch, offered - admitted)
        if taken and (not whole or taken == pattern.batch):
            groups.append((j, admitted + 1, admitted + taken))
            admitted += taken
    return Trace(offered, admitted, stock, tuple(groups))


def hit(groups, pattern, rate, theta, deadline, lag):
    """Count inclusive customer deadlines, also valid at the open right limit."""
    count = 0
    for j, first, last in groups:
        target = (j + pattern.depth) * pattern.tick + lag - deadline
        earliest_rank = ceil(rate * target + theta)
        count += max(0, last - max(first, earliest_rank) + 1)
    return count


def ages(groups, pattern, rate, left, right):
    # The oldest arrival in a served group is the one with smallest rank.
    worst = max(pattern.tick * j - F(first, rate) for j, first, last in groups)
    return worst + left / rate, worst + right / rate


def spread(values):
    return [min(values), max(values)]


def span(pairs):
    return [min(a for a, b in pairs), max(b for a, b in pairs)]


def finite(pattern, rate, horizon, stop, whole):
    runs = []
    waits = []
    for left, right in cells(pattern, rate, stop):
        z = trace(pattern, rate, left, horizon, stop, whole)
        def available(extra):
            return sum(b - a + 1 for j, a, b in z.groups
                       if (j + pattern.depth) * pattern.tick + extra <= horizon * pattern.tick)
        certain, mature = available(LAG), available(0)
        queued = z.offered - z.admitted
        flying = z.admitted - mature
        check(queued + flying + mature == z.offered and certain <= mature, "mass")
        runs.append(dict(offered=z.offered, included=z.admitted, waiting=queued,
                         needs_successors=flying, at_end_min=certain,
                         at_end_optimistic=mature, start_stock=z.initial_needed,
                         full_groups=sum(b - a + 1 == pattern.batch for j, a, b in z.groups)))
        if z.groups:
            waits.append(ages(z.groups, pattern, rate, left, right))
    result = {k: spread([r[k] for r in runs]) for k in runs[0]}
    result["max_cut_wait_s"] = list(map(str, span(waits))) if waits else None
    result["phase_cells"] = len(runs)
    return result


def stationary(pattern, whole):
    """At capacity, observe arrivals of period two through their service in period three."""
    r = pattern.capacity
    n = pattern.batch * pattern.k
    m = pattern.slots
    bound = pattern.wait_bound(r, whole)
    backlog = []
    worst = []
    success = {d: [] for d in DEADLINES}
    for left, right in cells(pattern, r, m):
        z = trace(pattern, r, left, 3*m, 3*m, whole)
        completed = [sum(b - a + 1 for j, a, b in z.groups if j <= period*m)
                     for period in (1, 2, 3)]
        q = n - completed[0]
        check(completed == [i*n - q for i in (1, 2, 3)], "periodic backlog")
        backlog.append(q)
        groups = [(j, max(a, n+1), min(b, 2*n)) for j, a, b in z.groups
                  if b > n and a <= 2*n]
        check(sum(b-a+1 for j, a, b in groups) == n, "all period-two arrivals")
        window = ages(groups, pattern, r, left, right)
        check(0 <= window[0] < window[1] <= bound, "wait proof")
        worst.append(window)
        for d in DEADLINES:
            low = hit(groups, pattern, r, right, d, LAG)
            high = hit(groups, pattern, r, left, d, 0)
            check(0 <= low <= high <= n, "inclusive deadline extremes")
            success[d].append((low, high))
    return dict(offered=n, backlog=spread(backlog), max_cut_wait_s=list(map(str, span(worst))),
                wait_bound_s=str(bound), positive_bound_s=str(bound+pattern.depth*pattern.tick+LAG),
                hits={str(d): span(pairs) for d, pairs in success.items()})


def collect():
    check(sha256((PATH / "PLAN.md").read_bytes()).hexdigest() == PLAN, "plan")
    modes = [("partial", False), ("full", True)]
    definitions = {
        "sparse": (Pattern(10, 6), 80, 80),
        "interior": (Pattern(74, 6), 80, 80),
        "closed": (Pattern(80, 6), 86, 80),
        "repeat": (Pattern(80, 6), 86, 86),
        "open": (Pattern(80, 0), 80, 80),
    }
    table = {}
    steady = {}
    for name, (p, h, stop) in definitions.items():
        rates = sorted({F(16), F("23.68"), F("25.6"), p.capacity})
        fixed = {str(r): {m: finite(p, r, h, stop, w) for m, w in modes} for r in rates}
        table[name] = dict(k=p.k, empty=p.empty, height=h, intake=stop, ceiling=str(p.capacity),
                           mature_slot_ceiling=p.batch*sum(p.open(i) for i in range(1, h-p.depth+1)),
                           absolute_slots=p.batch*sum(p.open(i) for i in range(1, h+1)),
                           at_rate=fixed)
        if name != "closed":
            steady[name] = {m: stationary(p, w) for m, w in modes}
    return dict(measured_customers=None, hypothetical_positive_lag_s=[0, LAG],
                finite=table, stationary_at_capacity=steady)


def compact(data):
    return (json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n").encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    opt = parser.parse_args()
    data = compact(collect())
    if opt.out:
        with opt.out.open("xb") as stream:
            stream.write(data)
    else:
        check(data == (PATH/"calendar.json").read_bytes(), "frozen calendar")
        print("checked finite calendars, phase envelopes and stationary arrivals")
