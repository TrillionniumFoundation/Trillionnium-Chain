"""FIFO report grouping after all native work, plus a separate hindsight comparator."""
from dataclasses import dataclass
from math import inf


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


@dataclass(frozen=True)
class Record:
    done: int
    deadlines: tuple

    def __post_init__(self):
        check(type(self.done) is int and self.done >= 0 and len(self.deadlines) > 0 and
              all(type(t) is int and t >= 0 for t in self.deadlines), "integer timestamps")

    def due(self):
        return min((d for d in self.deadlines if self.done <= d), default=inf)

    def labels(self, time):
        return tuple(time <= d for d in self.deadlines)


def causal(rows, horizon, cap, *, timer=True):
    """Timer events precede later arrivals. A tied arrival is processed first."""
    check(type(cap) is int and cap > 0 and type(horizon) is int and rows, "capacity and range")
    first = 0
    groups = []
    alarm = inf
    previous = -1
    for i, row in enumerate(rows):
        check(previous < row.done, "strict completion order")
        previous = row.done
        if alarm < row.done:
            groups.append((first, i, alarm))
            first = i
            alarm = inf
        if timer:
            alarm = min(alarm, row.due())
        if i + 1 - first == cap or alarm == row.done:
            groups.append((first, i+1, row.done))
            first = i+1
            alarm = inf
    # No advance knowledge of the closing signal is used.
    check(horizon >= previous, "closed after observed completions")
    if first < len(rows):
        groups.append((first, len(rows), min(horizon, alarm)))
    return groups


def expand(rows, horizon, cap, groups, *, require_labels=True):
    sent = []
    last = -1
    for start, stop, when in groups:
        check(start == len(sent) and start < stop <= len(rows) and stop-start <= cap,
              "each consecutive report record exactly once")
        check(rows[stop-1].done <= when <= horizon and last <= when, "send within lifetime")
        for row in rows[start:stop]:
            check(row.done <= when, "finished first")
            if require_labels:
                check(row.labels(when) == row.labels(row.done), "unchanged delivery grades")
            sent.append(when)
        last = when
    check(len(sent) == len(rows), "all records delivered")
    return sent


def offline(rows, horizon, cap):
    """Minimum group count, then minimum sum of per-record hold times, by all last cuts."""
    best = [(0, 0, [])]
    for end in range(1, len(rows)+1):
        stamp = rows[end-1].done
        choices = []
        for start in range(max(0, end-cap), end):
            part = rows[start:end]
            if not all(row.labels(stamp) == row.labels(row.done) for row in part):
                continue
            count, cost, groups = best[start]
            choices.append((count+1, cost + sum(stamp-r.done for r in part),
                            groups+[(start, end, stamp)]))
        best.append(min(choices))
    result = best[-1]
    expand(rows, horizon, cap, result[2])
    return result


def hindsight(ready, spacing, labels, count):
    """Best eligible hits among equally many strictly spaced slots with the first fixed."""
    check(len(ready) == len(labels) and 0 < count <= len(ready) and spacing >= 0,
          "slot domain")
    check(all(a < b for a,b in zip(ready, ready[1:])), "ready order")
    # State (last index, length) retains the greatest attainable count.
    states = {0:int(labels[0])}
    for _ in range(1, count):
        following = {}
        for i in range(1, len(ready)):
            possible = [s for j,s in states.items() if ready[i]-ready[j] > spacing]
            if possible:
                following[i] = max(possible)+int(labels[i])
        states = following
    check(bool(states), "feasible slot count")
    return max(states.values())
