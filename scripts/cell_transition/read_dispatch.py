"""Bounded scheduling of independent, already eligible reads.

The caller owns the processes and the verification path. Jobs are caller-defined
bucket indices. The return value of offer() is an index into this batch.
"""
from collections import deque


def _positive(n):
    if type(n) is not int or n < 1:
        raise ValueError("expected a positive integer")
    return n


class ReadDispatch:
    """Single-controller, one in-flight read per lane, ordered batch barriers."""

    def __init__(self, lanes, policy, logical_bytes, historical_ns):
        self.lanes = _positive(lanes)
        if policy not in ("rr", "byte", "time", "quick"):
            raise ValueError("unknown dispatch policy")
        self.policy = policy
        self._size = tuple(map(_positive, logical_bytes))
        self._ns = list(map(_positive, historical_ns))
        if not self._size or len(self._size) != len(self._ns):
            raise ValueError("supply one size and time per bucket")
        self._busy = {}
        self._left = 0
        self._groups = {}
        self._queues = [deque() for _ in range(lanes)]

    @property
    def done(self):
        return self._left == 0

    @property
    def estimates_ns(self):
        return tuple(self._ns)

    def begin(self, jobs):
        """Start a batch. A new pool starts with a new ReadDispatch object."""
        if not self.done:
            raise RuntimeError("previous batch still active")
        keys = tuple(jobs)
        if any(type(k) is not int or not 0 <= k < len(self._size) for k in keys):
            raise ValueError("unknown bucket")
        self._keys = keys
        self._left = len(keys)
        self._first = True
        slots = range(len(keys))
        if self.policy == "rr":
            for i in slots:
                self._queues[i % self.lanes].append(i)
        elif self.policy == "byte":
            load = [0] * self.lanes
            for i in sorted(slots, key=lambda j: -self._size[keys[j]]):
                lane = min(range(self.lanes), key=load.__getitem__)
                self._queues[lane].append(i)
                load[lane] += self._size[keys[i]]
        else:
            for i, key in enumerate(keys):
                self._groups.setdefault(key, deque()).append(i)

    def offer(self, lane):
        """Assign one slot to a free lane. None means no work there this batch."""
        if type(lane) is not int or not 0 <= lane < self.lanes:
            raise ValueError("unknown lane")
        if lane in self._busy:
            raise RuntimeError("lane busy")
        if self.policy in ("rr", "byte"):
            if not self._queues[lane]:
                return None
            slot = self._queues[lane].popleft()
        else:
            if not self._groups:
                return None
            sign = 1 if self._first and self.policy == "quick" else -1
            key = min(self._groups, key=lambda k: (sign * self._ns[k], self._groups[k][0]))
            self._first = False
            slot = self._groups[key].popleft()
            if not self._groups[key]:
                del self._groups[key]
        self._busy[lane] = slot
        return slot

    def complete(self, lane, slot, elapsed_ns):
        """Report the full service duration only after successful verification."""
        if type(lane) is not int or type(slot) is not int or self._busy.get(lane) != slot:
            raise ValueError("expected the outstanding lane and slot")
        _positive(elapsed_ns)
        if self.policy in ("time", "quick"):
            key = self._keys[slot]
            old = self._ns[key]
            sample = min(2 * old, max(old // 2, elapsed_ns))
            self._ns[key] = max(1, (3 * old + sample) // 4)
        del self._busy[lane]
        self._left -= 1
