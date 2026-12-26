"""Exact bounded cohort reservations for complete Cell deliveries, offline only."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from itertools import combinations
import json

from release_capacity import _schedule, _subsets


@dataclass(frozen=True)
class Request:
    # One nonempty live mask per missing unit. Zero records a missing supplier.
    eligible: tuple[int, ...]
    # Shared service byte reservation, independent of the chosen supplier.
    response_bytes: int


@dataclass(frozen=True)
class Slot:
    tick: int
    worker: int
    peer: int
    receiver: int
    unit: int


@dataclass(frozen=True)
class Admission:
    selected: tuple[int, ...]
    response_bytes: int
    reservations: tuple[Slot, ...]


def _require(value, lo, hi, reason):
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError(reason)


def _color(edges, count):
    """Complete a worker-receiver multigraph to regular and peel matchings."""
    if not edges:
        return ()
    # Each cell stores unit indices, with None for padding edges.
    graph = [[[] for _ in range(count)] for _ in range(count)]
    send, receive = [0] * count, [0] * count
    for worker, receiver, entry in edges:
        graph[worker][receiver].append(entry)
        send[worker] += 1
        receive[receiver] += 1
    degree = max(max(send), max(receive))
    dst = 0
    for src in range(count):
        while send[src] < degree:
            while receive[dst] == degree:
                dst += 1
            add = min(degree - send[src], degree - receive[dst])
            graph[src][dst].extend([None] * add)
            send[src] += add
            receive[dst] += add
    result = []
    for tick in range(degree):
        match = [-1] * count

        def augment(src, seen):
            for dest, links in enumerate(graph[src]):
                if links and dest not in seen:
                    seen.add(dest)
                    if match[dest] < 0 or augment(match[dest], seen):
                        match[dest] = src
                        return True
            return False

        for src in range(count):
            if not augment(src, set()):
                raise RuntimeError("regular graph has no perfect matching")
        for receiver, worker in enumerate(match):
            entry = graph[worker][receiver].pop()
            if entry is not None:
                peer, unit = entry
                result.append(Slot(tick, worker, peer, receiver, unit))
    return tuple(result)


def reserve(requests: tuple[Request, ...], workers: tuple[int, ...],
            ticks: int, budget: int) -> Admission:
    """Maximize completed requests, then prefer earlier requests lexicographically."""
    _require(len(workers), 1, 8, "peer count")
    _require(len(requests), 0, 12, "request count")
    _require(ticks, 0, 4096, "ticks")
    _require(budget, 0, 2**63 - 1, "budget")
    for w in workers:
        _require(w, 0, 12, "workers")
    _require(sum(workers), 0, 12, "total workers")
    _require(sum(len(r.eligible) for r in requests), 0, 4096, "total units")
    width = 1 << len(workers)
    costs = []
    caps = [0] * width
    offsets = []
    for i, w in enumerate(workers):
        offsets.append(sum(workers[:i]))
        caps[1 << i] = w * ticks
    cuts = _subsets(caps)
    for r in requests:
        _require(r.response_bytes, 0, 2**63 - 1, "response bytes")
        counts = [0] * width
        for mask in r.eligible:
            _require(mask, 0, width - 1, "provider mask")
            counts[mask] += 1
        costs.append(_subsets(counts))
    possible = tuple(i for i, r in enumerate(requests) if len(r.eligible) <= ticks)
    for n in range(len(possible), -1, -1):
        for chosen in combinations(possible, n):
            amount = sum(requests[i].response_bytes for i in chosen)
            if amount > budget:
                continue
            if any(sum(costs[i][mask] for i in chosen) > cap
                   for mask, cap in enumerate(cuts)):
                continue
            todo = [(i, unit, mask) for i in chosen
                    for unit, mask in enumerate(requests[i].eligible)]
            assignment = _schedule(tuple(row[2] for row in todo),
                                   tuple(ticks * w for w in workers))
            used = [0] * len(workers)
            edges = []
            for (i, unit, _), peer in zip(todo, assignment):
                worker = offsets[peer] + used[peer] % workers[peer]
                used[peer] += 1
                edges.append((worker, i, (peer, unit)))
            slots = _color(edges, max(len(requests), sum(workers)))
            return Admission(chosen, amount, slots)
    raise RuntimeError("empty set must fit")


def example():
    requests = (Request((1,) * 16, 263119),) * 4
    return {f"workers_{w}_ticks_{t}_budget_{b}": asdict(reserve(requests, (w,), t, b))
            for w, t, b in [(2, 16, 789357), (3, 16, 789357), (4, 16, 789357),
                            (4, 16, 1052476), (2, 24, 789357)]}


if __name__ == "__main__":
    print(json.dumps(example(), sort_keys=True, indent=2))
