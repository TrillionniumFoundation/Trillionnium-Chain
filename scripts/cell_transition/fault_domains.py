"""Conditional RS(6,4) recovery and CRS1 capacity for a pinned TCV2 view.

An offline projection of declared failure domains, without provider I/O.
"""
import json
from collections import Counter
from dataclasses import dataclass
from itertools import combinations, product

from cell_transition import _project, require


# erasure.rs and recoverability.rs key a shard by TCM1 ID and ordinal,
# even if two ordinals in a local Window share the same payload.
ChunkKey = tuple[bytes, int]
Layout = dict[str, tuple[int, ...]]
ALL = 0b111111
HEADER = 81
MAX_CHUNKS = 65_536
MAX_DOMAINS = 16


@dataclass(frozen=True)
class ChunkReport:
    key: ChunkKey
    copies: int
    all_six_present: bool
    minimum_distinct: int
    worst_lost: tuple[str, ...]
    worst_remaining: tuple[int, ...]


@dataclass(frozen=True)
class ReleaseReport:
    pin: bytes
    scenarios_per_chunk: int
    chunks: tuple[ChunkReport, ...]
    wire_by_domain: tuple[tuple[str, int], ...]
    over_budget: tuple[str, ...]

    @property
    def recoverable(self):
        return all(c.minimum_distinct >= 4 for c in self.chunks)

    @property
    def six_slot_shape(self):
        return all(c.all_six_present and c.copies == 6 for c in self.chunks)

    @property
    def plan_fits(self):
        return (not self.over_budget and self.recoverable
                and all(c.all_six_present for c in self.chunks))


def _roster(wire, pin):
    members = _project(wire, pin)
    require(sum(len(m.chunks) for m in members) <= MAX_CHUNKS, "recovery chunk limit")
    return {(m.locator, i): chunk.size for m in members for i, chunk in enumerate(m.chunks)}


def plan_three(wire: bytes, pin: bytes, losses: int) -> dict[ChunkKey, Layout]:
    """Minimum placements on labelled domains A, B, C with all six rows stored."""
    require(type(losses) is int and losses in (1, 2), "one or two domain losses")
    groups = ((0, 1), (2, 3), (4, 5)) if losses == 1 else (
        (0, 1, 2, 3), (0, 1, 4, 5), (2, 3, 4, 5))
    return {key: dict(zip("ABC", groups)) for key in _roster(wire, pin)}


def _mask(rows):
    require(type(rows) is tuple and len(rows) <= 6, "index tuple")
    bits = 0
    for index in rows:
        require(type(index) is int and 0 <= index < 6, "index range")
        require(not bits & (1 << index), "duplicate within domain")
        bits |= 1 << index
    return bits


def audit_release(wire: bytes, pin: bytes, placements: dict[ChunkKey, Layout],
                  capacities: dict[str, int], losses: int) -> ReleaseReport:
    """Check all sets of at most 'losses' absent domains, without early exit.

    A capacity counts encoded CRS1 records before any domain goes offline.
    No automatic repair or movement is assumed. Empty placements are deficits.
    """
    require(1 <= len(capacities) <= MAX_DOMAINS, "domain count")
    for name, cap in capacities.items():
        require(type(name) is str and name and type(cap) is int and cap >= 0,
                "domain name or byte budget")
    require(type(losses) is int and 0 <= losses <= 2 and losses < len(capacities),
            "loss budget")
    roster = _roster(wire, pin)
    require(placements.keys() <= roster.keys(), "unknown chunk")
    for locator, ordinal in placements:
        require(type(locator) is bytes and type(ordinal) is int, "chunk key type")
    names = tuple(sorted(capacities))
    totals = dict.fromkeys(names, 0)
    scenarios = tuple((lost, tuple(d for d in names if d not in lost))
                      for count in range(losses + 1)
                      for lost in combinations(names, count))
    reports = []
    for key, size in roster.items():
        layout = placements.get(key, {})
        require(layout.keys() <= totals.keys(), "unknown domain")
        masks = {d: _mask(layout.get(d, ())) for d in names}
        width = HEADER + (size + 3) // 4
        copies, present = 0, 0
        for d, mask in masks.items():
            copies += mask.bit_count()
            totals[d] += width * mask.bit_count()
            present |= mask
        minimum = 7
        for lost, remaining in scenarios:
            union = 0
            for d in remaining:
                union |= masks[d]
            if union.bit_count() < minimum:
                minimum, worst, witness = union.bit_count(), lost, union
        reports.append(ChunkReport(key, copies, present == ALL, minimum, worst,
                                   tuple(i for i in range(6) if witness & (1 << i))))
    return ReleaseReport(pin, len(scenarios), tuple(reports), tuple(totals.items()),
                         tuple(d for d in names if totals[d] > capacities[d]))


def enumerate_three():
    """All 2^18 labelled domain/index incidence matrices, independently counted."""
    hist = {1: Counter(), 2: Counter()}
    for a, b, c in product(range(64), repeat=3):
        if a | b | c != ALL:
            continue
        copies = a.bit_count() + b.bit_count() + c.bit_count()
        if min((a | b).bit_count(), (a | c).bit_count(), (b | c).bit_count()) >= 4:
            hist[1][copies] += 1
        if min(a.bit_count(), b.bit_count(), c.bit_count()) >= 4:
            hist[2][copies] += 1
    return {f: {"minimum": min(h), "at_minimum": h[min(h)], "feasible": sum(h.values())}
            for f, h in hist.items()}


if __name__ == "__main__":
    print(json.dumps({"layouts": 64 ** 3, "by_losses": enumerate_three()}, sort_keys=True))
