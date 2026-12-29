"""Bounds for serial publications, concurrent Head observations and later reads.

Times are nonnegative integers in a single monotonic domain. Unknown events can
share an integer tick, with ties resolved by the specified logical order.
"""


def require(condition, message):
    if not condition:
        raise ValueError(message)


def ordered(windows):
    """Return exact marginal event-time intervals for one fixed logical order."""
    w = [list(pair) for pair in windows]
    for pair in w:
        require(len(pair) == 2 and all(type(x) is int and x >= 0 for x in pair),
                "nonnegative integer times")
    for i in range(1, len(w)):
        w[i][0] = max(w[i][0], w[i-1][0])
    for i in range(len(w)-2, -1, -1):
        w[i][1] = min(w[i][1], w[i+1][1])
    require(all(lo <= hi for lo, hi in w), "ordered observations")
    return w


def publication_bounds(submissions, heads):
    """Join serial successful publications 1..n to a serial reader starting at 0."""
    by_generation = [[] for _ in range(len(submissions)+1)]
    last_end = last_gen = 0
    for lo, hi, gen in heads:
        require(type(gen) is int and last_gen <= gen <= len(submissions), "local generation")
        require(last_end <= lo, "serial reader")
        by_generation[gen].append([lo, hi])
        last_end, last_gen = hi, gen
    timeline = list(by_generation[0])
    updates = set()
    last_end = 0
    for gen, (lo, hi) in enumerate(submissions, 1):
        require(last_end <= lo, "serial submitter")
        updates.add(len(timeline))
        timeline.append([lo, hi])
        timeline.extend(by_generation[gen])
        last_end = hi
    events = ordered(timeline)
    return ([e for i, e in enumerate(events) if i in updates],
            [e for i, e in enumerate(events) if i not in updates])


def gap_bounds(start, stop, windows):
    """Sharp range of the largest observation gap, including both boundary gaps."""
    events = ordered([[start, start], *windows, [stop, stop]])
    require(all(a[1] <= b[0] for a, b in zip(events, events[1:])), "serial samples")
    hi = max(b[1] - a[0] for a, b in zip(events, events[1:]))
    lo = max((low - events[i][1] + j-i-1) // (j-i)
             for j, (low, _) in enumerate(events) for i in range(j))
    latest = start
    for low, high in events[1:]:
        latest = min(high, latest + lo)
        require(latest >= low, "attainable minimum")
    return [lo, hi]


def lease_bounds(updates, reads, sizes):
    """Continuous logical body lease from each publication to its own first read."""
    require(len(updates) == len(reads) == len(sizes) and sizes, "one read per body")
    require(all(type(n) is int and n > 0 for n in sizes), "body byte lengths")
    events = [*updates, *reads]
    require(ordered(events) == events and
            all(x[1] <= y[0] for x, y in zip(events, events[1:])) and
            updates[-1][1] < reads[0][0], "publish all, then serve in the same order")
    ages = [[c-b, d-a] for (a, b), (c, d) in zip(updates, reads)]
    return dict(body_ns=ages,
                max_age_ns=[max(t) for t in zip(*ages)],
                total_byte_ns=[sum(n*v for n, v in zip(sizes, t)) for t in zip(*ages)],
                common_ns=[reads[0][0] - updates[-1][1], reads[0][1] - updates[-1][0]],
                logical_peak_bytes=sum(sizes))


def nested_clock(outer, inner, phase):
    """Map an observed phase to the caller clock, using only containment.

    The child clock starts inside the outer call and advances at the same rate.
    The two returned endpoint intervals use one shared, unknown offset.
    """
    a, b = outer
    c, d = inner
    s, t = phase
    require(all(type(x) is int for x in (a, b, c, d, s, t)) and
            0 <= a <= b-d and 0 <= c <= s <= t <= d, "nested clock")
    return dict(offset=[a, b-d], start=[a+s, b-d+s], end=[a+t, b-d+t])
