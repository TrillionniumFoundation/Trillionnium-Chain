"""Offline integer timing only. No network, qualification or signing."""
from bisect import bisect_left
from collections import Counter


def require(ok, name):
    if not ok:
        raise ValueError(name)


def gap_stats(start, stop, points):
    """Distances between observed instants, including the campaign boundaries."""
    seen = sorted(points)
    require(not seen or start <= seen[0] <= seen[-1] <= stop, "POINT_RANGE")
    times = [start, *seen, stop]
    return dict(points=len(seen), distinct=len(set(seen)),
                first=seen[0] if seen else None, last=seen[-1] if seen else None,
                largest_ms=max(b - a for a, b in zip(times, times[1:])))


def union_stats(start, stop, gaps):
    """Gaps are half-open; overlap is charged once."""
    merged = []
    for a, b in sorted(gaps):
        require(start <= a < b <= stop, "GAP_RANGE")
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    cursor = start
    longest = 0
    for a, b in merged:
        longest = max(longest, a - cursor)
        cursor = b
    missing = sum(b - a for a, b in merged)
    return dict(gaps=merged, missing_ms=missing, covered_ms=stop-start-missing,
                max_gap_ms=max((b-a for a,b in merged), default=0),
                longest_covered_ms=max(longest, stop-cursor))


def restoration(rows, stop, maximum):
    """Later observations resolve evidence gaps only; they never overwrite old outcomes."""
    good = sorted((r["started"],r["terminal"]) for r in rows if r["supported"])
    earliest = [None]*len(good)
    for i in range(len(good)-1, -1, -1):
        earliest[i] = good[i][1] if i+1 == len(good) else min(earliest[i+1],good[i][1])
    exposure = Counter()
    ages = []
    durations = []
    for item in rows:
        if item["supported"]:
            continue
        # Until the original deadline, a later observation cannot close this gap.
        index = bisect_left(good, (item["deadline"],))
        if index == len(good):
            age = stop - item["scheduled"]
            ages.append(age)
            exposure["open"] += 1
            exposure["open_overdue"] += int(age > maximum)
        else:
            duration = earliest[index] - item["scheduled"]
            durations.append(duration)
            exposure["restored" if duration <= maximum else "restored_late"] += 1
    return dict(unsuccessful=len(ages)+len(durations),restored=exposure["restored"],
                restored_late=exposure["restored_late"], open=exposure["open"],
                open_overdue=exposure["open_overdue"],oldest_open_ms=max(ages,default=None),
                slowest_observed_return_ms=max(durations,default=None))


