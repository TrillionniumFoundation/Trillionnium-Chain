"""Finite windows of ordered positive-time completions with bounded marker delays."""
from bisect import bisect_left, bisect_right


def need(ok, message):
    if not ok:
        raise ValueError(message)


class Trace:
    def __init__(self, horizon, weights, markers, lag=None, *, observed=False):
        # markers are (height, seen_time). Times and weights are integers.
        self.end = horizon
        self.cum = [0]
        for w in weights:
            need(type(w) is int and w >= 0, "nonnegative integer increments")
            self.cum.append(self.cum[-1] + w)
        need(markers and markers[-1][0] == len(weights) and
             type(horizon) is int and horizon > 0, "end marker")
        self.early = []
        self.late = []
        floor = 1
        prev = stamp = 0
        for j, (h, t) in enumerate(markers):
            need(type(h) is int and type(t) is int and prev < h and stamp < t <= horizon,
                 "ordered reports")
            self.late.extend([t] * (h - prev))
            self.early.extend([floor] * (h - prev - 1))
            # The final export has no assumed upper bound on delay.
            if j != len(markers) - 1 and lag is not None:
                need(type(lag) is int and lag >= 0, "lag")
                floor = max(floor, t - lag)
            self.early.append(floor)
            prev, stamp = h, t
        if observed:
            self.early = self.late[:]

    def bounds(self, start, duration):
        finish = start + duration
        need(0 <= start < finish <= self.end, "window")
        w = self.cum
        lower = max(0, w[bisect_right(self.late, finish)] - w[bisect_right(self.early, start)])
        upper = w[bisect_right(self.early, finish)] - w[bisect_right(self.late, start)]
        return lower, upper

    def scan(self, duration):
        need(0 < duration <= self.end, "length")
        last = self.end - duration
        offsets = {0, last}
        for t in self.early + self.late:
            offsets.update(x for x in (t, t - duration) if 0 <= x <= last)
        pairs = [(self.bounds(s, duration), s) for s in sorted(offsets)]
        lo, left = min((b[0], s) for b, s in pairs)
        hi, right = min((-b[1], s) for b, s in pairs)
        return [lo, left, -hi, right]

    def guarantee(self, target):
        """Shortest duration guaranteeing at least target, including all feasible starts."""
        need(type(target) is int and target > 0, "positive integer target")
        if self.cum[-1] < target:
            return None
        required = 0
        for s in {0, *self.early}:
            i = bisect_right(self.early, s)
            j = bisect_left(self.cum, self.cum[i] + target)
            # If the remaining work cannot suffice, exclude s by exhausting the horizon.
            finish = self.end + 1 if j == len(self.cum) else self.late[j-1]
            required = max(required, finish - s)
        need(0 < required <= self.end, "feasible guarantee")
        return required
