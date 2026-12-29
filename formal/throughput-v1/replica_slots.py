"""Offline whole-release scheduling. No network, custody or model authority.

A job is one indivisible download, costing one reserved slot even for a short
tail. Each set bit denotes an eligible failure domain, not a peer identity.
The caller must supply the complete release demand and certified domain data
separately. A model result is never evidence of transfer or qualification.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from collections import deque

MAX_DOMAINS = 16
MAX_JOBS = 65536


@dataclass(frozen=True)
class Window:
    ticks: int | None
    limiting_domains: int
    offline: int
    demand: int
    slots_per_tick: int


def _inputs(holders, rates, receiver):
    if not (type(rates) is tuple and 1 <= len(rates) <= MAX_DOMAINS
            and all(type(r) is int and r >= 0 for r in rates)
            and type(receiver) is int and receiver > 0):
        raise ValueError("positive receiver and nonnegative domain rates required")
    if not (type(holders) is tuple and len(holders) <= MAX_JOBS
            and all(type(m) is int and 0 <= m < 1 << len(rates) for m in holders)):
        raise ValueError("bounded tuple of domain masks required")


def minimum_window(holders: tuple[int, ...], rates: tuple[int, ...],
                   receiver: int, losses: int) -> Window:
    """Exact worst minimum for adaptive scheduling after a static loss.

    For every set S count jobs whose ENTIRE holder set is in S. Remove
    S's largest k rates. All these jobs must still fit, and the receiver
    must service the full demand. See REPLICA_SLOTS.md for sufficiency.
    """
    _inputs(holders, rates, receiver)
    n = len(rates)
    if type(losses) is not int or not 0 <= losses <= n:
        raise ValueError("loss count")
    counts = [0] * (1 << n)
    for mask in holders:
        counts[mask] += 1
    for i in range(n):
        bit = 1 << i
        for mask in range(1 << n):
            if mask & bit:
                counts[mask] += counts[mask ^ bit]
    result = Window((len(holders) + receiver - 1) // receiver,
                    0, 0, len(holders), receiver)
    order = sorted(range(n), key=lambda i: -rates[i])
    for mask, demand in enumerate(counts):
        if not demand:
            continue
        members = [i for i in order if mask & (1 << i)]
        remaining = sum(rates[i] for i in members[losses:])
        offline = sum(1 << i for i in members[:losses])
        if not remaining:
            return Window(None, mask, offline, demand, 0)
        ticks = (demand + remaining - 1) // remaining
        if ticks > result.ticks:
            result = Window(ticks, mask, offline, demand, remaining)
    return result


def assign(holders: tuple[int, ...], rates: tuple[int, ...], receiver: int,
           ticks: int, offline: int) -> tuple[int, ...] | None:
    """Construct a domain assignment by augmenting paths; no unit expansion.

    Each job has a fixed index. Return one serving domain per job in that
    order. Within the window, one domain can supply rate*ticks slots. The
    shared receiver additionally bounds total completed jobs.
    """
    _inputs(holders, rates, receiver)
    n = len(rates)
    if (type(ticks) is not int or ticks < 0 or type(offline) is not int
            or not 0 <= offline < 1 << n):
        raise ValueError("window or unavailable domains")
    if receiver * ticks < len(holders):
        return None
    # moves[i][d] holds the ordered set of jobs currently at i that could
    # move to d. One witness per directed edge suffices on a simple path.
    moves = [[{} for _ in rates] for _ in rates]
    load = [0] * n
    selected = [-1] * len(holders)
    for job in range(len(holders)):
        # Visit each reachable domain once. A full domain can free a slot
        # by redirecting any one of its earlier assignments.
        queue = deque([-1])
        incoming = {}
        target = None
        while queue and target is None:
            source = queue.popleft()
            for i in range(n):
                if i in incoming or offline & (1 << i):
                    continue
                if source == -1:
                    if not holders[job] & (1 << i):
                        continue
                    incoming[i] = job
                elif moves[source][i]:
                    incoming[i] = next(iter(moves[source][i]))
                else:
                    continue
                if load[i] < rates[i] * ticks:
                    target = i
                    break
                queue.append(i)
        if target is None:
            return None
        while target != -1:
            node = incoming[target]
            old = selected[node]
            for d in range(n):
                if holders[node] & (1 << d):
                    if old != -1:
                        del moves[old][d][node]
                    moves[target][d][node] = None
            if old != -1:
                load[old] -= 1
            load[target] += 1
            selected[node] = target
            target = old
    return tuple(selected)


def schedules(assignment: tuple[int, ...], rates: tuple[int, ...],
              receiver: int, ticks: int) -> tuple[tuple[int, ...], ...]:
    """Schedule an assignment without per-tick receiver overbooking.

    Place each domain's consecutive jobs cyclically across all ticks, keeping
    the cursor between domains. Every domain and the union are balanced to
    within one. Do not allocate a list proportional to an unbounded window.
    """
    _inputs((), rates, receiver)
    if (type(assignment) is not tuple or len(assignment) > MAX_JOBS or
            any(type(i) is not int or not 0 <= i < len(rates) for i in assignment)
            or type(ticks) is not int or not 0 <= ticks <= MAX_JOBS
            or len(assignment) > receiver * ticks):
        raise ValueError("invalid schedule")
    groups = [[] for _ in rates]
    for job, i in enumerate(assignment):
        groups[i].append(job)
    slots = [[] for _ in range(ticks)]
    cursor = 0
    for group, rate in zip(groups, rates):
        if len(group) > rate * ticks:
            raise ValueError("domain capacity")
        for job in group:
            slots[cursor % ticks].append(job)
            cursor += 1
    return tuple(map(tuple, slots))


def outages(n, k):
    if type(n) is not int or type(k) is not int or not 0 <= k <= n <= MAX_DOMAINS:
        raise ValueError("outage dimensions")
    for size in range(k + 1):
        for indices in combinations(range(n), size):
            yield sum(1 << i for i in indices)
