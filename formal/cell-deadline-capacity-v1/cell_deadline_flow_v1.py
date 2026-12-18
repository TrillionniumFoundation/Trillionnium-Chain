"""Conditional complete-version capacity analysis; no sockets or model loading.

Each distinct (version, Cell, codeword, row) is a unit-size retrieval job.
Declared domain capacities are strong service assumptions, not measurements.
The result grants no retention, current authority, or production qualification.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from itertools import combinations


@dataclass(frozen=True)
class Problem:
    needs: tuple[int, ...]
    # One ordered shard roster per Cell; each support is a canonical domain tuple.
    supports: tuple[tuple[tuple[int, ...], ...], ...]
    capacities: tuple[int, ...]

    def validate(self) -> None:
        if not 1 <= len(self.needs) <= 32 or len(self.supports) != len(self.needs):
            raise ValueError("CELL_BOUND")
        if not 1 <= len(self.capacities) <= 16:
            raise ValueError("DOMAIN_BOUND")
        total = sum(len(rows) for rows in self.supports)
        if not 1 <= total <= 128:
            raise ValueError("SHARD_BOUND")
        if any(type(c) is not int or not 0 <= c <= 128 for c in self.capacities):
            raise ValueError("CAPACITY")
        for need, rows in zip(self.needs, self.supports):
            if type(need) is not int or not 1 <= need <= len(rows):
                raise ValueError("DECODE_NEED")
            for support in rows:
                if any(type(d) is not int or not 0 <= d < len(self.capacities)
                       for d in support):
                    raise ValueError("DOMAIN_ID")
                if tuple(sorted(set(support))) != support:
                    raise ValueError("DOMAIN_ORDER_OR_DUPLICATE")


class Edge:
    __slots__ = ("target", "reverse", "remaining", "initial")

    def __init__(self, target: int, reverse: int, capacity: int):
        self.target, self.reverse = target, reverse
        self.remaining = self.initial = capacity


class Network:
    def __init__(self, nodes: int):
        self.graph: list[list[Edge]] = [[] for _ in range(nodes)]

    def add(self, source: int, target: int, capacity: int) -> Edge:
        forward = Edge(target, len(self.graph[target]), capacity)
        backward = Edge(source, len(self.graph[source]), 0)
        self.graph[source].append(forward)
        self.graph[target].append(backward)
        return forward

    def maximum(self, source: int, sink: int) -> int:
        # Edmonds-Karp: bounded graph, integral capacities, at most 128 unit jobs.
        result = 0
        while True:
            parent: list[tuple[int, int] | None] = [None] * len(self.graph)
            parent[source] = (-1, -1)
            queue = deque([source])
            while queue and parent[sink] is None:
                node = queue.popleft()
                for index, edge in enumerate(self.graph[node]):
                    if edge.remaining and parent[edge.target] is None:
                        parent[edge.target] = (node, index)
                        queue.append(edge.target)
            if parent[sink] is None:
                return result
            amount, node = 129, sink
            while node != source:
                previous, index = parent[node]  # type: ignore[misc]
                amount = min(amount, self.graph[previous][index].remaining)
                node = previous
            node = sink
            while node != source:
                previous, index = parent[node]  # type: ignore[misc]
                edge = self.graph[previous][index]
                edge.remaining -= amount
                self.graph[node][edge.reverse].remaining += amount
                node = previous
            result += amount

    def reachable(self, source: int) -> set[int]:
        seen, queue = {source}, deque([source])
        while queue:
            node = queue.popleft()
            for edge in self.graph[node]:
                if edge.remaining and edge.target not in seen:
                    seen.add(edge.target)
                    queue.append(edge.target)
        return seen


def solve(problem: Problem, failed: tuple[int, ...] = ()) -> dict:
    problem.validate()
    if tuple(sorted(set(failed))) != failed or any(
        type(d) is not int or not 0 <= d < len(problem.capacities) for d in failed
    ):
        raise ValueError("FAILED_DOMAIN_SET")
    cells, domains = len(problem.needs), len(problem.capacities)
    rows = [(i, j, support)
            for i, roster in enumerate(problem.supports)
            for j, support in enumerate(roster)]
    source, cell_base, shard_base = 0, 1, 1 + cells
    domain_base, sink = shard_base + len(rows), shard_base + len(rows) + domains
    graph = Network(sink + 1)
    demand = sum(problem.needs)
    capacity = tuple(0 if d in failed else c for d, c in enumerate(problem.capacities))
    for i, need in enumerate(problem.needs):
        graph.add(source, cell_base + i, need)
    assignment_edges = []
    for r, (i, j, support) in enumerate(rows):
        graph.add(cell_base + i, shard_base + r, 1)
        for d in support:
            edge = graph.add(shard_base + r, domain_base + d, demand + 1)
            assignment_edges.append((i, j, d, edge))
    for d, c in enumerate(capacity):
        graph.add(domain_base + d, sink, c)
    flow = graph.maximum(source, sink)
    assignments = [(i, j, d) for i, j, d, edge in assignment_edges
                   if edge.initial - edge.remaining == 1]
    reachable = graph.reachable(source)
    selected_cells = tuple(i for i in range(cells) if cell_base + i in reachable)
    selected_rows = tuple((i, j) for r, (i, j, _) in enumerate(rows)
                          if i in selected_cells and shard_base + r in reachable)
    neighbors = sorted({d for i, j in selected_rows for d in problem.supports[i][j]})
    crossing_rows = sum(len(problem.supports[i]) for i in selected_cells) - len(selected_rows)
    cut = (sum(need for i, need in enumerate(problem.needs) if i not in selected_cells)
           + crossing_rows + sum(capacity[d] for d in neighbors))
    if cut != flow:
        raise AssertionError("CUT_READBACK")
    if len(assignments) != flow or len({(i, j) for i, j, _ in assignments}) != flow:
        raise AssertionError("DUPLICATE_SHARD_FLOW")
    for i, need in enumerate(problem.needs):
        if sum(a == i for a, _, _ in assignments) > need:
            raise AssertionError("CELL_OVERFILL")
    for d, c in enumerate(capacity):
        if sum(a == d for _, _, a in assignments) > c:
            raise AssertionError("DOMAIN_OVERFILL")
    return {
        "demand": demand,
        "maximum_complete_shards": flow,
        "complete_version_feasible_under_assumptions": flow == demand,
        "assignments": assignments,
        "failed_domains": failed,
        "cut": {"cells": selected_cells, "shards": selected_rows,
                "neighbor_domains": neighbors, "crossing_unit_edges": crossing_rows,
                "capacity": cut, "deficit": demand - cut},
        "actual_network_or_model_executed": False,
        "production_qualification": False,
    }


def robust(problem: Problem, maximum_failures: int) -> dict:
    problem.validate()
    if type(maximum_failures) is not int or not 0 <= maximum_failures <= 2:
        raise ValueError("FAULT_BOUND")
    if maximum_failures > len(problem.capacities):
        raise ValueError("FAULT_DOMAIN_COUNT")
    observations = [solve(problem, failure)
                    for count in range(maximum_failures + 1)
                    for failure in combinations(range(len(problem.capacities)), count)]
    worst = min(observations, key=lambda row: row["maximum_complete_shards"])
    return {"scenarios": len(observations), "worst": worst,
            "all_declared_failures_feasible": all(
                row["complete_version_feasible_under_assumptions"] for row in observations),
            "actual_failure_domains_authenticated": False,
            "production_qualification": False}
