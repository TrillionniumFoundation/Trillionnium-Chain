"""Exact slot assignment for a small number of separable service modes."""
from dataclasses import dataclass
from heapq import heappop, heappush


def _integer(x):
    return type(x) is int and x >= 0


@dataclass(frozen=True, order=True)
class Plan:
    cost: int
    fetched: int
    spent: int
    slots: tuple[int, ...]


def allocate(curves, needs, missing, cap, byte_price=0):
    """Minimize integer terminal charges plus a price per distinct missing byte.

    curves[i][k] already includes the variable service price. Each curve has
    H+1 entries with nondecreasing first differences. needs[i] is a frozenset
    of required content ids. missing[id] is zero for a verified local hit.
    Ties prefer fewer fetched bytes, lower service, then lexicographic counts.
    """
    n = len(curves)
    if not (1 <= n <= 12 and n == len(needs) and _integer(cap) and _integer(byte_price)):
        raise ValueError("invalid dimensions or budget")
    h = len(curves[0]) - 1
    if h < 1 or any(len(row) != h + 1 for row in curves):
        raise ValueError("common positive horizon required")
    if any(not _integer(x) for row in curves for x in row):
        raise ValueError("expected nonnegative integer charges")
    if any(a + c < 2*b for row in curves for a, b, c in zip(row, row[1:], row[2:])):
        raise ValueError("marginal cost must be nondecreasing")
    if any(type(keys) is not frozenset for keys in needs):
        raise ValueError("each requirement must be a frozen set")
    if any(key not in missing or not _integer(missing[key]) for keys in needs for key in keys):
        raise ValueError("missing content size")
    best = Plan(sum(row[0] for row in curves), 0, 0, (0,)*n)
    for mask in range(1, 1 << n):
        if mask.bit_count() > h:
            continue
        active = [i for i in range(n) if mask >> i & 1]
        union = frozenset().union(*(needs[i] for i in active))
        fetch = sum(missing[key] for key in union)
        if fetch > cap:
            continue
        slots = [(mask >> i) & 1 for i in range(n)]
        heap = []

        def next_charge(i):
            k = slots[i]
            if k < h:
                heappush(heap, (curves[i][k+1] - curves[i][k], -i))

        for i in active:
            next_charge(i)
        for _ in range(h - len(active)):
            if not heap or heap[0][0] >= 0:
                break
            _, neg = heappop(heap)
            slots[-neg] += 1
            next_charge(-neg)
        charge = sum(row[k] for row, k in zip(curves, slots))
        candidate = Plan(charge + byte_price * fetch, fetch, sum(slots), tuple(slots))
        best = min(best, candidate)
    return best
