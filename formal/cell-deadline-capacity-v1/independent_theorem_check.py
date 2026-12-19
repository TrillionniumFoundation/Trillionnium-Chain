#!/usr/bin/env python3
"""Finite independent checks of a stated whole-shard service model.

This does not benchmark a deployed network or verify any real service guarantee.
No project implementation is imported. All capacities are exact nonnegative
integers, and copies of a shard remain a single shard vertex.
"""
from __future__ import annotations

import datetime
import hashlib
import itertools
import json
from pathlib import Path
import platform
import random
import time


def maxflow(cells, needs, locations, capacities):
    """Edmonds-Karp, independent from both enumerated cut expressions."""
    cell_count = len(cells)
    shard_count = len(locations)
    domain_count = len(capacities)
    source = 0
    first_cell = 1
    first_shard = first_cell + cell_count
    first_domain = first_shard + shard_count
    sink = first_domain + domain_count
    total_need = sum(needs)
    infinity = total_need + 1
    graph = [[0] * (sink + 1) for _ in range(sink + 1)]
    for i, shards in enumerate(cells):
        graph[source][first_cell + i] = needs[i]
        for shard in shards:
            graph[first_cell + i][first_shard + shard] = 1
    for shard, mask in enumerate(locations):
        for domain in range(domain_count):
            if mask & (1 << domain):
                graph[first_shard + shard][first_domain + domain] = infinity
    for domain, capacity in enumerate(capacities):
        graph[first_domain + domain][sink] = capacity
    total = 0
    while total < total_need:
        parent = [-1] * (sink + 1)
        parent[source] = source
        queue = [source]
        for node in queue:
            for child, residual in enumerate(graph[node]):
                if residual > 0 and parent[child] < 0:
                    parent[child] = node
                    queue.append(child)
            if parent[sink] >= 0:
                break
        if parent[sink] < 0:
            break
        node = sink
        delta = total_need - total
        while node != source:
            predecessor = parent[node]
            delta = min(delta, graph[predecessor][node])
            node = predecessor
        node = sink
        while node != source:
            predecessor = parent[node]
            graph[predecessor][node] -= delta
            graph[node][predecessor] += delta
            node = predecessor
        total += delta
    return total


def original_cut(cells, needs, locations, capacities):
    best = sum(needs)
    for chosen_cells in range(1 << len(cells)):
        selected_shards = [s for i, shards in enumerate(cells)
                           if chosen_cells & (1 << i) for s in shards]
        external_need = sum(k for i, k in enumerate(needs)
                            if not (chosen_cells & (1 << i)))
        for chosen_shards in range(1 << len(selected_shards)):
            neighbors = 0
            subset_size = 0
            for bit, shard in enumerate(selected_shards):
                if chosen_shards & (1 << bit):
                    neighbors |= locations[shard]
                    subset_size += 1
            domain_cost = sum(c for d, c in enumerate(capacities)
                              if neighbors & (1 << d))
            value = external_need + len(selected_shards) - subset_size + domain_cost
            best = min(best, value)
    return best


def domain_cut(cells, needs, locations, capacities):
    best = sum(needs)
    all_domains = (1 << len(capacities)) - 1
    for chosen_domains in range(1 << len(capacities)):
        outside = all_domains ^ chosen_domains
        domain_cost = sum(c for d, c in enumerate(capacities)
                          if chosen_domains & (1 << d))
        cell_cost = sum(min(k, sum(bool(locations[s] & outside) for s in shards))
                        for shards, k in zip(cells, needs))
        best = min(best, domain_cost + cell_cost)
    return best


def direct_assignment_feasible(cells, needs, locations, capacities):
    """Enumerate selected distinct shards and unsplittable provider assignments."""
    choices = [list(itertools.combinations(shards, k)) for shards, k in zip(cells, needs)]
    remaining = list(capacities)

    def place(shards, index):
        if index == len(shards):
            return True
        mask = locations[shards[index]]
        for domain in range(len(capacities)):
            if mask & (1 << domain) and remaining[domain]:
                remaining[domain] -= 1
                success = place(shards, index + 1)
                remaining[domain] += 1
                if success:
                    return True
        return False

    for selected in itertools.product(*choices):
        if place([s for group in selected for s in group], 0):
            return True
    return False


def verify_case(cells, needs, locations, capacities, direct=False):
    a = maxflow(cells, needs, locations, capacities)
    b = original_cut(cells, needs, locations, capacities)
    c = domain_cut(cells, needs, locations, capacities)
    assert a == b == c, (cells, needs, locations, capacities, a, b, c)
    if direct:
        actual = direct_assignment_feasible(cells, needs, locations, capacities)
        assert actual == (a == sum(needs)), (cells, needs, locations, capacities, a, actual)


def main():
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    start = time.perf_counter()
    cells = ((0, 1), (2, 3))
    counts = {"two_domain_exhaustive": 0, "three_domain_exhaustive": 0, "seeded_larger": 0}
    for domain_count, capacity_values, label, direct in (
        (2, range(3), "two_domain_exhaustive", True),
        (3, range(2), "three_domain_exhaustive", False),
    ):
        for locations in itertools.product(range(1 << domain_count), repeat=4):
            for capacities in itertools.product(capacity_values, repeat=domain_count):
                for needs in itertools.product((1, 2), repeat=2):
                    verify_case(cells, needs, locations, capacities, direct)
                    counts[label] += 1
    rng = random.Random(20261217)
    for _ in range(1000):
        cells = []
        cursor = 0
        for _ in range(rng.randint(1, 3)):
            width = rng.randint(1, 3)
            cells.append(tuple(range(cursor, cursor + width)))
            cursor += width
        needs = tuple(rng.randint(1, len(group)) for group in cells)
        locations = tuple(rng.randrange(16) for _ in range(cursor))
        capacities = tuple(rng.randrange(5) for _ in range(4))
        verify_case(cells, needs, locations, capacities, True)
        counts["seeded_larger"] += 1

    # Three whole-window services, two cells, at most one silent failed domain.
    # Every known failure leaves a full flow. With no observation until deadline,
    # each domain must choose A or B in advance; enumerate all 2**3 schedules.
    cells = ((0,), (1,))
    needs = (1, 1)
    locations = (0b111, 0b111)
    offline_flows = []
    for failed in (None, 0, 1, 2):
        capacities = tuple(int(d != failed) for d in range(3))
        offline_flows.append({"failed_domain": failed,
                              "flow": maxflow(cells, needs, locations, capacities)})
    robust_static_schedules = []
    failing_schedules = []
    for assignments in itertools.product((0, 1), repeat=3):
        failures = [f for f in range(3)
                    if set(a for d, a in enumerate(assignments) if d != f) != {0, 1}]
        if failures:
            failing_schedules.append({"schedule": assignments, "counterexample_failed_domain": failures[0]})
        else:
            robust_static_schedules.append(assignments)
    assert all(x["flow"] == 2 for x in offline_flows)
    assert not robust_static_schedules

    # Individual per-cell f=1 availability does not imply full-version capacity.
    per_cell = [maxflow(((0,),), (1,), (0b11,), (0, 1)) for _ in range(2)]
    aggregate = maxflow(((0,), (1,)), (1, 1), (0b11, 0b11), (0, 1))
    assert per_cell == [1, 1] and aggregate == 1

    output = {
        "schema": "cell-deadline-independent-finite-check-v1",
        "started_utc": started,
        "elapsed_seconds": time.perf_counter() - start,
        "python": platform.python_version(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "cases": counts,
        "total_cases": sum(counts.values()),
        "all_flow_original_cut_domain_cut_equal": True,
        "direct_assignment_cases": counts["two_domain_exhaustive"] + counts["seeded_larger"],
        "quantifier_counterexample": {
            "offline_flows": offline_flows,
            "all_static_schedules": len(failing_schedules),
            "robust_static_schedules": robust_static_schedules,
            "counterexamples": failing_schedules,
            "service_model": "Every nonfailed domain can complete exactly one chosen whole shard by the deadline; no completion/failure is observed before then.",
        },
        "individual_not_collective_counterexample": {
            "one_failure_individual_cell_flows": per_cell,
            "one_failure_complete_version_flow": aggregate,
            "complete_version_demand": 2,
        },
        "measured_network": False,
        "production_qualification": False,
    }
    root = Path(__file__).resolve().parent
    (root / "finite_check_result.json").write_text(json.dumps(output, indent=2) + "\n")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
