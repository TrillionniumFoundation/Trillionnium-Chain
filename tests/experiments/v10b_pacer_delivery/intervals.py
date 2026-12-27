"""Exact closed integer intervals for strict greedy spacing on a single ordered branch."""
from dataclasses import dataclass


def check(condition, label):
    if not condition:
        raise ValueError(label)


@dataclass(frozen=True)
class Marks:
    ready: tuple
    admit: tuple
    verified: tuple
    done: tuple

    def __post_init__(self):
        prev = -1
        previous_ready = -1
        check(len(self.ready) > 0, "nonempty suffix")
        for r, a, v, c in zip(self.ready, self.admit, self.verified, self.done, strict=True):
            check(all(type(k) is int for k in (r, a, v, c)), "integer observations")
            check(previous_ready < r <= a <= v <= c and prev <= a, "serial reader")
            previous_ready, prev = r, c

    @classmethod
    def from_rows(cls, rows):
        return cls(*(tuple(z[k] for z in rows) for k in (8, 10, 13, 14)))


def greedy(ready, gamma, delay):
    chosen = []
    for i, time in enumerate(ready):
        if not chosen or time > ready[chosen[-1]] + gamma + delay:
            chosen.append(i)
    return tuple(chosen)


def band(ready, gamma, chosen, low, high):
    """One delay interval, using every skipped output and adjacent selected pair."""
    for j in range(len(chosen)):
        start = chosen[j]
        end = chosen[j+1] if j+1 < len(chosen) else len(ready)
        if end < len(ready):
            high = min(high, ready[end] - ready[start] - gamma - 1)
        # Ordered ready times make the last skipped output the tightest lower bound.
        if start + 1 < end:
            low = max(low, ready[end-1] - ready[start] - gamma)
    return low, high


def thresholds(x, selected):
    floor = max(x.done[j] - x.ready[p] for j, p in enumerate(selected))
    a, v, c = (max(clock[p] - x.ready[p] for p in selected)
               for clock in (x.admit, x.verified, x.done))
    return floor, a, v, c


def partition(x, gamma, low, high):
    check(0 <= low <= high and gamma >= 0, "domain")
    at = low
    bands = []
    while at <= high:
        chosen = greedy(x.ready, gamma, at)
        left, right = band(x.ready, gamma, chosen, low, high)
        check(left == at and at <= right, "maximal selection interval")
        f, a, v, c = thresholds(x, chosen)
        check(f <= c and a <= v <= c, "necessary and sufficient thresholds")
        if bands:
            check(f <= bands[-1][3], "nonincreasing score threshold")
        bands.append((at, right, chosen, f, a, v, c))
        at = right+1
    return bands


def classify(bands):
    """Compress the simultaneous success indicators, including boundary ticks."""
    out = []
    for lo, hi, _, *levels in bands:
        cuts = sorted({lo, hi+1, *(t for t in levels if lo < t <= hi)})
        for left, past in zip(cuts, cuts[1:]):
            state = "".join("1" if left >= k else "0" for k in levels)
            if out and state == out[-1][2]:
                check(out[-1][1]+1 == left, "continuous coverage")
                out[-1][1] = past-1
            else:
                out.append([left, past-1, state])
    return out


def count_by_status(records):
    counts = {}
    for left, right, key in records:
        counts[key] = counts.get(key, 0) + right-left+1
    return dict(sorted(counts.items()))
