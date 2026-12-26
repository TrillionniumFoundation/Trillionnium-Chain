"""Single-consumer release scheduling under explicit, fixed upload slots.

The solver accepts synthetic service times and a mask of live replicas per
missing chunk. All time units are integer ticks. No network is consulted.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json

MAX_SUPPLIERS = 12
MAX_CHUNKS = 4096


@dataclass(frozen=True)
class Plan:
    ticks: int | None
    assignment: tuple[int, ...]
    unavailable: tuple[int, ...]
    # At ticks - 1, jobs restricted to this subset exceed available slots.
    limiting_mask: int
    required_slots: int
    previous_slots: int


def _subsets(values):
    """Sum per-mask counts over every submask, including the empty set."""
    sums = values.copy()
    bit = 1
    while bit < len(sums):
        for mask in range(len(sums)):
            if mask & bit:
                sums[mask] += sums[mask ^ bit]
        bit <<= 1
    return sums


def _schedule(masks, limits):
    # Augment by reassigning a previous job if its peer is full. A single
    # search visits each peer at most once, so stack depth is bounded by 12.
    jobs = [[] for _ in limits]

    def place(job, visited):
        for peer, queue in enumerate(jobs):
            if peer in visited or not (masks[job] & (1 << peer)):
                continue
            visited.add(peer)
            if len(queue) < limits[peer]:
                queue.append(job)
                return True
            for i, old in enumerate(queue):
                if place(old, visited):
                    queue[i] = job
                    return True
        return False

    for job in sorted(range(len(masks)), key=lambda i: masks[i].bit_count()):
        if not place(job, set()):
            raise RuntimeError("feasible cut test did not yield an assignment")
    owners = [-1] * len(masks)
    for peer, queue in enumerate(jobs):
        for job in queue:
            owners[job] = peer
    return tuple(owners)


def minimum_ticks(masks: tuple[int, ...], durations: tuple[int, ...]) -> Plan:
    """Exact optimum for equal reservation units, heterogeneous serial peers."""
    if not 1 <= len(durations) <= MAX_SUPPLIERS or any(
        type(x) is not int or not 1 <= x <= 2**31 - 1 for x in durations
    ):
        raise ValueError("peer durations")
    width = 1 << len(durations)
    if len(masks) > MAX_CHUNKS or any(type(m) is not int or not 0 <= m < width for m in masks):
        raise ValueError("replicas")
    missing = tuple(i for i, mask in enumerate(masks) if not mask)
    if missing:
        return Plan(None, (), missing, 0, len(missing), 0)
    if not masks:
        return Plan(0, (), (), 0, 0, 0)

    counts = [0] * width
    for mask in masks:
        counts[mask] += 1
    demand = _subsets(counts)

    def deficit(t):
        available = [0] * width
        for i, duration in enumerate(durations):
            available[1 << i] = t // duration
        for mask, capacity in enumerate(_subsets(available)):
            if demand[mask] > capacity:
                return mask, demand[mask], capacity
        return None

    low, high = 0, max(durations) * len(masks)
    while high - low > 1:
        mid = (low + high) // 2
        if deficit(mid) is not None:
            low = mid
        else:
            high = mid
    cut = deficit(low)
    if cut is None:
        raise RuntimeError("missing lower bound")
    owners = _schedule(masks, tuple(high // d for d in durations))
    return Plan(high, owners, (), *cut)


def release_fixture():
    """Validate the complete original bundle before borrowing its geometry."""
    import cell_model_metrics as metrics
    from reproduce_reports import CELL_MANIFEST_SHA256, EVIDENCE

    manifest, data = metrics.load_bundle(EVIDENCE / "cell-model/input-manifest.json",
                                         CELL_MANIFEST_SHA256)
    original = metrics.project(manifest, data)
    members = metrics.parse(data["actual/research-result.json"])["transport"]["members"]
    geometry = [(m["name"], m["pack"]["bytes"], m["pack"]["chunks"]) for m in members]
    # The tails below are rounded up only for simulated reservation. No
    # manifest is changed, and the physical bytes are counted separately.
    if any((size + (1 << 20) - 1) >> 20 != n for _, size, n in geometry):
        raise ValueError("unexpected one-MiB geometry")
    return original["cell_distribution"]["cohort"], geometry


def experiment():
    cohort, geometry = release_fixture()
    durations = (1000, 500, 250, 125, 200, 100)
    domains = (0b000011, 0b001100, 0b110000)
    observations = []
    # Explicit simulated layouts; three replicas in each. Co-located
    # replicas still have distinct peer IDs, but may share a failure domain.
    for policy in ("clustered", "spread"):
        for cache in ("empty", "base-verified", "all-verified"):
            masks, payload, offset = [], 0, 0
            for name, size, count in geometry:
                if cache == "empty" or (cache == "base-verified" and not name.startswith("base/")):
                    payload += size
                    for j in range(offset, offset + count):
                        if policy == "clustered":
                            masks.append(0b000111 if j % 2 == 0 else 0b111000)
                        else:
                            masks.append(sum(1 << (2 * k + ((j >> k) & 1)) for k in range(3)))
                offset += count
            for failure in (0, *domains):
                live = tuple(mask & ~failure for mask in masks)
                plan = minimum_ticks(live, durations)
                row = asdict(plan)
                row.pop("assignment")
                row.update(policy=policy, cache=cache, offline_mask=failure, payload_bytes=payload,
                           requested_slots=len(masks), assigned_per_peer=[
                               plan.assignment.count(i) for i in range(len(durations))])
                observations.append(row)
    return dict(schema="trnm-release-reservation-example-v1", geometry=cohort,
                assumed_ticks_ms_per_mib_slot=durations, observations=observations,
                scope="hypothetical serial uploads, no receiver, network, proof or load costs",
                measured_network_rate=None, independent_custody=False,
                qualification="HOLD_NO_GO", production_activation=False)


if __name__ == "__main__":
    print(json.dumps(experiment(), indent=2, sort_keys=True))
