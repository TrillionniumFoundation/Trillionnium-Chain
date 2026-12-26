"""Exact integer correction of one abstention score for complete action traces.

A trace is a nonempty sequence of (target, scores) pairs. Label zero is
abstention. Traces contain only the observations actually used for scoring.
The correction must not change subsequent inputs in those traces.
"""
from collections import Counter


def integer(n):
    if type(n) is not int:
        raise ValueError("expected integer")
    return n


def point(gold, scores):
    if not isinstance(scores, (tuple, list)) or len(scores) < 2:
        raise ValueError("scores")
    if not 0 <= integer(gold) < len(scores):
        raise ValueError("label")
    for v in scores:
        integer(v)
    action = max(range(1, len(scores)), key=scores.__getitem__)
    gap = scores[action] - scores[0]
    return gap, gold == 0, gold == action


def summarize(traces, limit):
    if integer(limit) < 0:
        raise ValueError("domain")
    n = possible = total = width = 0
    events = Counter()
    positions = Counter()
    for trace in traces:
        a, b = -limit, limit + 1
        length = 0
        for gold, scores in trace:
            gap, zero, hit = point(gold, scores)
            if not width:
                width = len(scores)
            if width != len(scores):
                raise ValueError("inconsistent action space")
            length += 1
            if zero:
                l, r = max(-limit, gap), limit + 1
            elif hit:
                l, r = -limit, min(limit + 1, gap)
            else:
                l = r = 0
            if l < r:
                positions[l] += 1
                positions[r] -= 1
            a, b = max(a,l), min(b,r)
        if not length:
            raise ValueError("empty trace")
        if a < b:
            events[a] += 1
            events[b] -= 1
            possible += 1
        n += 1
        total += length
    if not n:
        raise ValueError("empty sample")
    return dict(limit=limit, width=width, traces=n, possible=possible,
                positions=total, all_events=events, one_events=positions)


def join(parts):
    parts = list(parts)
    if not parts:
        raise ValueError("empty union")
    common = {k:parts[0][k] for k in ("limit","width")}
    if any(p[k] != v for p in parts for k,v in common.items()):
        raise ValueError("different scoring rules")
    result = dict(common)
    for k in ("traces","possible","positions"):
        result[k] = sum(p[k] for p in parts)
    for k in ("all_events","one_events"):
        # Counter + would discard negative counts.
        result[k] = Counter()
        for p in parts:
            result[k].update(p[k])
    return result


def optimum(events, limit):
    if integer(limit) < 0:
        raise ValueError("domain")
    counts = {-limit:0, limit+1:0}
    for key,n in events.items():
        if not -limit <= integer(key) <= limit + 1:
            raise ValueError("coordinate")
        counts[key] = integer(n)
    cuts = sorted(counts)
    coverage = 0
    best = None
    for left, end in zip(cuts,cuts[1:]):
        coverage += counts[left]
        if coverage < 0:
            raise ValueError("negative count")
        bias = max(left,min(0,end-1))
        rank = (-coverage,abs(bias),bias)
        if best is None or rank < best:
            best = rank
    if coverage + counts[cuts[-1]] != 0:
        raise ValueError("unterminated events")
    return best[2], -best[0]


def solve(summary):
    return tuple(optimum(summary[k],summary["limit"]) for k in ("all_events","one_events"))
