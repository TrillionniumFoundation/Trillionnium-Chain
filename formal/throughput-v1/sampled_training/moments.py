"""Deterministic reference aggregation for a preassigned finite gradient batch.

Research measurements only. No ledger messages, authorization, payment, worker
authentication, or validation of the underlying statistical assumptions.
"""
from dataclasses import dataclass, field
from fractions import Fraction
from hashlib import sha256
from math import isfinite
from struct import pack
from typing import Iterable, Sequence

SCALE = 1 << 32
TAG = b"trnm.research.fixed-batch-moments.v1\0"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def units(value, low, high):
    # Scaling bounded binary64 inputs by a power of two is exact.
    require(type(value) in (int, float) and low <= value <= high and isfinite(value), "field")
    return round(value * SCALE)


@dataclass(frozen=True)
class Plan:
    # The external context must identify the ordered samples and training state.
    context: bytes
    sizes: tuple[int, ...]
    axes: int
    max_weight: int
    max_abs: int
    identity: bytes = field(init=False)

    def __post_init__(self):
        require(type(self.context) is bytes and len(self.context) == 32, "context")
        require(type(self.sizes) is tuple and 1 <= len(self.sizes) <= 65536, "slots")
        require(all(type(n) is int and n >= 1 for n in self.sizes)
                and sum(self.sizes) <= 2**20, "counts")
        require(type(self.axes) is int and 1 <= self.axes <= 256, "axes")
        require(all(type(n) is int and 1 <= n <= 2**18
                    for n in (self.max_weight, self.max_abs)), "bounds")
        body = pack(">IIII", self.axes, self.max_weight, self.max_abs, len(self.sizes))
        counts = b"".join(pack(">I", n) for n in self.sizes)
        object.__setattr__(self, "identity", sha256(TAG + self.context + body + counts).digest())

    @property
    def rounding_error(self):
        return Fraction(1 + 2*self.max_abs, 2*SCALE)

    @property
    def mean_error(self):
        return Fraction(self.max_abs + self.max_weight, 2*SCALE)

    def count(self, slot):
        require(type(slot) is int and 0 <= slot < len(self.sizes), "slot")
        return self.sizes[slot]


@dataclass(frozen=True)
class Moment:
    plan: bytes
    slot: int
    mass: int
    weighted: tuple[int, ...]

    def encode(self):
        return (b"FTM1" + self.plan + pack(">I", self.slot) + self.mass.to_bytes(16, "big")
                + b"".join(a.to_bytes(16, "big", signed=True) for a in self.weighted))


def summarize(plan: Plan, slot: int, rows: Iterable[tuple[float, Sequence[float]]]) -> Moment:
    """Summarize a trusted slice with rows (positive weight, unweighted vector)."""
    limit = plan.count(slot)
    count, mass = 0, 0
    weighted = [0] * plan.axes
    for weight, vector in rows:
        count += 1
        require(count <= limit and len(vector) == plan.axes, "shape")
        w = units(weight, 1, plan.max_weight)
        mass += w
        for j, value in enumerate(vector):
            weighted[j] += w * units(value, -plan.max_abs, plan.max_abs)
    require(count == limit, "unfinished slot")
    return Moment(plan.identity, slot, mass, tuple(weighted))


def decode(plan, data):
    require(type(data) is bytes and len(data) == 56 + 16*plan.axes, "length")
    require(data[:4] == b"FTM1" and data[4:36] == plan.identity, "plan")
    slot = int.from_bytes(data[36:40], "big")
    limit = plan.count(slot)
    mass = int.from_bytes(data[40:56], "big")
    require(limit*SCALE <= mass <= limit*SCALE*plan.max_weight, "mass")
    values = tuple(int.from_bytes(data[i:i+16], "big", signed=True)
                   for i in range(56, len(data), 16))
    require(all(abs(a) <= mass*SCALE*plan.max_abs for a in values), "weighted")
    return Moment(plan.identity, slot, mass, values)


class Batch:
    """One canonical contribution per slot. An incomplete batch has no estimate."""
    def __init__(self, plan):
        self.plan = plan
        self._receipts = {}
        self._conflict = False

    def add(self, data):
        require(not self._conflict, "conflict outstanding")
        item = decode(self.plan, data)
        if item.slot in self._receipts:
            self._conflict = self._receipts[item.slot] != item
            require(not self._conflict, "conflicting reports require external review")
            return False
        self._receipts[item.slot] = item
        return True

    def merge(self, other):
        require(self.plan == other.plan, "different plan")
        require(not (self._conflict or other._conflict), "conflict outstanding")
        combined = Batch(self.plan)
        for batch in (self, other):
            for item in batch._receipts.values():
                combined.add(item.encode())
        return combined

    @property
    def missing(self):
        return sum(n for slot, n in enumerate(self.plan.sizes) if slot not in self._receipts)

    def totals(self):
        """Observed mass and vector sums in original units, without extrapolation."""
        require(not self._conflict, "conflict outstanding")
        mass = sum(item.mass for item in self._receipts.values())
        block = tuple(Fraction(sum(item.weighted[j] for item in self._receipts.values()),
                               SCALE*SCALE) for j in range(self.plan.axes))
        return Fraction(mass, SCALE), block

    def bounds(self):
        """Tight coordinate bounds on all completions for the declared box in Q32."""
        require(not self._conflict, "conflict outstanding")
        mass = sum(item.mass for item in self._receipts.values())
        unknown = self.missing * self.plan.max_weight * SCALE
        spread = self.plan.max_abs * SCALE * unknown
        total = (mass + unknown) * SCALE
        result = []
        for axis in range(self.plan.axes):
            a = sum(item.weighted[axis] for item in self._receipts.values())
            result.append((Fraction(a-spread, total), Fraction(a+spread, total)))
        return tuple(result)

    def estimate(self):
        require(self.missing == 0, "unresolved batch")
        return tuple(low for low, _ in self.bounds())

    def weighted_mean(self):
        """Return sum(w*x)/n. This uses the fixed count, not the observed mass."""
        require(not self._conflict and self.missing == 0, "unresolved batch")
        denominator = sum(self.plan.sizes)*SCALE*SCALE
        return tuple(Fraction(sum(item.weighted[axis] for item in self._receipts.values()),
                              denominator) for axis in range(self.plan.axes))
