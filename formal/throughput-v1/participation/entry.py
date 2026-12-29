"""Earliest continuous entry in a finite nondecreasing score-floor model.

Values are nonnegative integer cuts and scores. Resolve same-cut observations
before each deadline. Every row is a supplied fact. No consensus, network,
clock or participant authentication is performed by this arithmetic.
"""
from dataclasses import dataclass
from bisect import bisect_left


@dataclass(frozen=True)
class Entry:
    earliest: int | None
    completion: tuple[int | None, ...]
    after_deadline: tuple[int, ...]
    outstanding: tuple[int, ...]
    censored: tuple[int, ...]


def _ordered(rows, end, strict_time):
    last_time, last_score = -1, -1
    for t, score in rows:
        if (type(t) is not int or type(score) is not int or
                not 0 <= t <= end or score < 0 or
                t < last_time + int(strict_time) or score < last_score):
            raise ValueError("ordered finite cuts and nondecreasing scores required")
        last_time, last_score = t, score


def _times(views, barriers, end):
    if not views or type(end) is not int or end < 0:
        raise ValueError("a first observed view and finite end are required")
    _ordered(views, end, True)
    _ordered(barriers, end, False)
    scores = [s for _, s in views]
    for _, target in barriers:
        i = bisect_left(scores, target)
        yield views[i][0] if i < len(views) else None


def entry(views, barriers, grace, end):
    """Compute the earliest admissible suffix through end, retaining every miss.

    views contains (observation_cut, retained_score) for one continuous span.
    barriers contains (release_cut, cumulative_floor). Relative deadlines are
    release_cut + grace. A deadline beyond end remains censored.
    """
    if type(grace) is not int or grace < 0:
        raise ValueError("grace must be a nonnegative integer")
    times = tuple(_times(views, barriers, end))
    start = views[0][0]
    late, outstanding, censored = [], [], []
    for i, ((release, _), done) in enumerate(zip(barriers, times, strict=True)):
        due = release + grace
        if due > end:
            censored.append(i)
        elif done is None:
            outstanding.append(i)
        elif done > due:
            late.append(i)
            start = max(start, done)
    return Entry(None if outstanding else start, times, tuple(late),
                 tuple(outstanding), tuple(censored))


def minimum_grace(views, barriers, start, end):
    """Smallest integer grace satisfying the finite suffix at the supplied cut.

    If an unseen floor would have to be pushed beyond the record, this returns
    the censoring threshold. The caller must keep that censoring flag.
    """
    times = tuple(_times(views, barriers, end))
    if type(start) is not int or not views[0][0] <= start <= end:
        raise ValueError("candidate entry must be within the observed span")
    needed = 0
    for (release, _), done in zip(barriers, times, strict=True):
        t = end + 1 if done is None else done
        if t > start:
            needed = max(needed, t - release)
    return needed


def critical_graces(views, barriers, end):
    """All integer grace values where a reported classification may change."""
    times = tuple(_times(views, barriers, end))
    cuts = {0}
    for (release, _), done in zip(barriers, times, strict=True):
        cuts.add(end + 1 - release)
        if done is not None and done >= release:
            cuts.add(done - release)
    return tuple(sorted(cuts))


@dataclass(frozen=True)
class Ready:
    """One supplied distinct complete post-startup output in the same episode."""
    identity: str
    bound: int
    ready: int
    weight: int


def excluded_range(tasks, startup, end, first, last):
    """Exact extrema of pre-entry ready credit over a bracket of entry cuts.

    The tasks must be a disjoint subset from one current generation only.
    Binding on an entry cut means binding after qualification in that cut.
    No other participation or resource condition is evaluated here.
    """
    if (any(type(x) is not int for x in (startup, end, first, last)) or
            not 0 <= startup <= end or not 0 <= first <= last <= end):
        raise ValueError("integer cut window required")
    seen = set()
    lower = upper = 0
    for t in tasks:
        if (not isinstance(t.identity, str) or not t.identity or t.identity in seen or
                any(type(x) is not int for x in (t.bound, t.ready, t.weight)) or
                not 0 <= t.bound <= t.ready <= end or
                not startup < t.ready or t.weight <= 0):
            raise ValueError("distinct supplied post-startup tasks required")
        seen.add(t.identity)
        lower += t.weight if t.bound < first else 0
        upper += t.weight if t.bound < last else 0
    return lower, upper
