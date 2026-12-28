"""Plan one read order for Stage.switch using a prior snapshot of local coverage."""
from dataclasses import dataclass
from itertools import permutations
from typing import Iterable, Mapping

from cell_transition import Chunk, require
from staged_fetch import Limits


@dataclass(frozen=True)
class Order:
    indices: tuple[int, ...]
    probes: int
    reserved: int
    retained: int


def plan_order(missing: Iterable[Chunk], availability: Mapping[Chunk, int],
               source_count: int, remaining: Limits) -> Order:
    """Minimize reserved bytes then probe count, honoring all three limits.

    Bit i indicates that directory i is expected to serve this exact Chunk.
    Callers supply distinct unresolved keys, after resident and stage hits,
    and the positive remaining balances. This does not inspect a filesystem,
    certify availability, change balances, or bypass any Stage check.
    """
    require(type(source_count) is int and 1 <= source_count <= 8, "source count")
    require(isinstance(remaining, Limits), "limits")
    end = 1 << source_count
    probes, reserved = [0]*end, [0]*end
    total = 0
    seen = set()
    for key in missing:
        require(isinstance(key, Chunk) and type(key.size) is int
                and 0 < key.size <= 4 << 20, "chunk")
        require(key not in seen, "duplicate key")
        seen.add(key)
        mask = availability.get(key)
        require(type(mask) is int and 0 < mask < end, "uncovered chunk")
        probes[mask] += 1
        reserved[mask] += key.size + 1
        total += key.size
    require(total <= remaining.retained, "retention budget")
    # Subset sums. U is the untried set. Probe exactly the keys whose
    # complete nonempty source set is a subset of U.
    for i in range(source_count):
        bit = 1 << i
        for u in range(end):
            if u & bit:
                probes[u] += probes[u ^ bit]
                reserved[u] += reserved[u ^ bit]
    best = None
    for order in permutations(range(source_count)):
        u, p, b = end - 1, 0, 0
        for i in order:
            p += probes[u]
            b += reserved[u]
            if p > remaining.probes or b > remaining.reserved:
                break
            u ^= 1 << i
        else:
            candidate = (b, p, order)
            if best is None or candidate < best:
                best = candidate
    require(best is not None, "no affordable order")
    b, p, order = best
    return Order(order, p, b, total)
