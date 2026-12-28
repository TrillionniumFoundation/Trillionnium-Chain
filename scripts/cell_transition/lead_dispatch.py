"""Byte-weighted scheduling for one controller and a bounded read pool."""
from collections import deque


class LeadDispatch:
    """Lead with one small job, then balance queued bytes.

    A slot identifies a single request in the caller's current batch. No
    assumptions about the identity of the database, bytes or revision are made.
    """

    def __init__(self, lanes, logical_bytes):
        if type(lanes) is not int or lanes < 1:
            raise ValueError("expected a positive lane count")
        self._sizes = tuple(logical_bytes)
        if not self._sizes or any(type(x) is not int or x < 1 for x in self._sizes):
            raise ValueError("expected positive byte estimates")
        self._lanes = range(lanes)
        self._queues = [deque() for _ in self._lanes]
        self._bytes = [0] * lanes
        self._inflight = {}
        self._left = 0

    @property
    def done(self):
        return self._left == 0

    @property
    def queued_bytes(self):
        """Per-lane remaining work, excluding outstanding assignments."""
        return tuple(self._bytes)

    def begin(self, jobs):
        """Supply one index into logical_bytes per request, in arrival order."""
        if not self.done:
            raise RuntimeError("previous batch still active")
        keys = tuple(jobs)
        if any(type(k) is not int or not 0 <= k < len(self._sizes) for k in keys):
            raise ValueError("unknown size index")
        self._weight = tuple(self._sizes[k] for k in keys)
        self._left = len(keys)
        if not keys:
            return
        slots = range(len(keys))
        first = min(slots, key=self._weight.__getitem__)
        self._queues[0].append(first)
        self._bytes[0] = self._weight[first]
        for slot in sorted(slots, key=self._weight.__getitem__, reverse=True):
            if slot == first:
                continue
            lane = min(self._lanes, key=self._bytes.__getitem__)
            self._queues[lane].append(slot)
            self._bytes[lane] += self._weight[slot]

    def offer(self, lane):
        """Offer a ready lane one slot or None. Offer lane zero first."""
        if type(lane) is not int or lane not in self._lanes:
            raise ValueError("unknown lane")
        if lane in self._inflight:
            raise RuntimeError("lane busy")
        source = lane
        if not self._bytes[source]:
            source = max(self._lanes, key=self._bytes.__getitem__)
            if not self._bytes[source]:
                return None
        slot = self._queues[source].popleft()
        self._bytes[source] -= self._weight[slot]
        self._inflight[lane] = slot
        return slot

    def complete(self, lane, slot):
        """Acknowledge exactly one successful, verified reply."""
        if type(lane) is not int or type(slot) is not int or self._inflight.get(lane) != slot:
            raise ValueError("expected the outstanding lane and slot")
        del self._inflight[lane]
        self._left -= 1
