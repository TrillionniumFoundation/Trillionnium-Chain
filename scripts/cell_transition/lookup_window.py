"""Offline cost model for stable, synthetic compact-IPv4 directory records.

Age counts request positions. This module does not look up any peers,
change an actual lease, verify availability or authorize an operation.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Estimate:
    events: tuple
    keys: int
    announcements: int
    calls: int
    application_bytes: int


def _validate(requests, copies, lifetime):
    if type(lifetime) is not int or lifetime <= 0:
        raise ValueError("positive lifetime in positions")
    rows = tuple(frozenset(row) for row in requests)
    if any(type(copies.get(k)) is not int or copies[k] not in (1, 2)
           for row in rows for k in row):
        raise ValueError("one or two fixed local listeners per key")
    return rows


def _measure(events, copies):
    keys = sum(map(len, events))
    copies_used = sum(copies[k] for event in events for k in event)
    # Observed closed fixture only. Every query is repeated at two local entries.
    return Estimate(tuple(events), keys, copies_used, 3*copies_used + 4*keys,
                    580*copies_used + 739*keys)


def online(requests, copies, lifetime, *, aligned=False):
    """At first need, look up a missing key. Optionally reset all leases together."""
    rows = _validate(requests, copies, lifetime)
    valid_before = {}
    events = []
    for t, row in enumerate(rows):
        if aligned and t % lifetime == 0:
            valid_before.clear()
        missing = frozenset(k for k in row if valid_before.get(k, 0) <= t)
        for k in missing:
            valid_before[k] = t + lifetime
        events.append(missing)
    return _measure(events, copies)


def partition(requests, copies, lifetime):
    """Offline minimum for epochs of at most lifetime slots with a joint reset.

    Boundaries are selected with knowledge of the complete trace.
    Inside an epoch only the first occurrence of each key has a cost.
    """
    rows = _validate(requests, copies, lifetime)
    costs = [0]
    previous = []
    for stop in range(1, len(rows)+1):
        seen = set()
        weight = 0
        best = None
        for start in range(stop-1, max(0, stop-lifetime)-1, -1):
            for k in rows[start]:
                if k not in seen:
                    seen.add(k)
                    weight += 580*copies[k] + 739
            pair = (costs[start]+weight, start)
            if best is None or pair < best:
                best = pair
        costs.append(best[0])
        previous.append(best[1])
    boundaries = []
    j = len(rows)
    while j:
        j = previous[j-1]
        boundaries.append(j)
    starts = frozenset(boundaries)
    seen = set()
    events = []
    for t, row in enumerate(rows):
        if t in starts:
            seen.clear()
        events.append(row - seen)
        seen.update(row)
    report = _measure(events, copies)
    if report.application_bytes != costs[-1]:
        raise ValueError("reconstruction")
    return tuple(reversed(boundaries)), report
