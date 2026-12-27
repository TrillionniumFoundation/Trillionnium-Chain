"""Exact finite progress under a counted number of in-flight producer handovers."""
from bisect import bisect_right


def need(cond, message):
    if not cond:
        raise ValueError(message)


def paced(times, span, carry=()):
    """Indices of the fixed first-eligible rule after a clean opening."""
    carried = set(carry)
    selected = []
    for i, t in enumerate(times):
        if i not in carried and (not selected or t > times[selected[-1]] + span):
            selected.append(i)
    return selected


class Cover:
    """max retained identities having at most p spaced outputs in each suffix."""
    def __init__(self, times, span):
        self.times = tuple(times)
        self.span = span
        n = len(times)
        need(all(type(t) is int and t >= 0 for t in times) and
             list(times) == sorted(times) and type(span) is int and span >= 0,
             "ordered nonnegative integer observations")
        self.jump = [bisect_right(times, t + span) for t in times]
        self.table = [[0] * (n + 1)]
        while self.table[-1][0] < n:
            prev = self.table[-1]
            row = [0] * (n + 1)
            for i in range(n-1, -1, -1):
                j = self.jump[i]
                row[i] = max(row[i+1], j-i + prev[j])
            self.table.append(row)
        self.cost = [n - row[0] for row in self.table]
        need(len(self.cost) == len(paced(times, span))+1, "greedy count")
        need(all(a > b for a, b in zip(self.cost, self.cost[1:])), "strict frontier")

    def certificate(self, budget):
        """Return the sharp minimum, an exact-budget realization and cover intervals."""
        n = len(self.times)
        need(type(budget) is int and 0 <= budget <= n, "budget")
        level = next(p for p, required in enumerate(self.cost) if required <= budget)
        p, i = level, 0
        groups = []
        keep = []
        while p and i < n:
            j = self.jump[i]
            if self.table[p][i] == j-i+self.table[p-1][j]:
                groups.append([i, j])
                keep.extend(range(i, j))
                i, p = j, p-1
            else:
                i += 1
        need(n-len(keep) == self.cost[level], "maximum covered")
        # A subset cannot require more groups. Remove any surplus from the end.
        carry = sorted(set(range(n)) - set(keep[:n-budget]))
        picked = paced(self.times, self.span, carry)
        need(len(carry) == budget and len(picked) == level, "exact attainment")
        return dict(minimum=level, carried=carry, groups=groups, paced=picked)

    def minimum(self, k):
        need(type(k) is int and k >= 0, "nonnegative count")
        return next(p for p, required in enumerate(self.cost) if required <= k)
