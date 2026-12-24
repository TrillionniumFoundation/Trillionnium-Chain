"""Sufficient static MDS reservations using one row per Cell per domain.

Reuses the pinned prior max-flow primitive; does not claim general static
infeasibility on rejection or measure network throughput/physical capacity.
"""
from itertools import combinations, permutations, product


def solve(reference, problem, failures):
    problem.validate()
    domains = len(problem.capacities)
    if type(failures) is not int or not 0 <= failures <= domains:
        raise ValueError('FAILURE_BOUND')
    cells = len(problem.needs)
    rows = [(i, j, support) for i, roster in enumerate(problem.supports)
            for j, support in enumerate(roster)]
    source, cell_base, row_base = 0, 1, 1 + cells
    pair_base = row_base + len(rows)
    domain_base = pair_base + cells * domains
    sink = domain_base + domains
    network = reference.Network(sink + 1)
    demand = sum(k + failures for k in problem.needs)
    for i, k in enumerate(problem.needs):
        network.add(source, cell_base + i, k + failures)
        for d in range(domains):
            network.add(pair_base + i * domains + d, domain_base + d, 1)
    edges = []
    for rid, (i, j, support) in enumerate(rows):
        network.add(cell_base + i, row_base + rid, 1)
        for d in support:
            edge = network.add(row_base + rid, pair_base + i * domains + d, 1)
            edges.append((i, j, d, edge))
    for d, capacity in enumerate(problem.capacities):
        network.add(domain_base + d, sink, capacity)
    flow = network.maximum(source, sink)
    assignments = tuple((i, j, d) for i, j, d, edge in edges
                        if edge.initial - edge.remaining == 1)
    if len(assignments) != flow or len({(i, j) for i, j, _ in assignments}) != flow:
        raise AssertionError('DISTINCT_ROW_READBACK')
    if len({(i, d) for i, _, d in assignments}) != flow:
        raise AssertionError('CELL_DOMAIN_READBACK')
    if any(sum(d == domain for _, _, d in assignments) > capacity
           for domain, capacity in enumerate(problem.capacities)):
        raise AssertionError('SHARED_DOMAIN_CAPACITY')
    accepted = flow == demand
    if accepted and any(sum(i == cell for i, _, _ in assignments) != need + failures
                        for cell, need in enumerate(problem.needs)):
        raise AssertionError('CELL_DEMAND_READBACK')
    return {'restricted_feasible': accepted, 'flow': flow, 'demand': demand,
            'assignments': assignments,
            'general_static_infeasibility_established': False,
            'physical_service_guarantees_validated': False}


def direct_restricted_plan(problem, failures):
    """Independent enumeration of row subsets and injective domain maps."""
    cell_options = []
    domains = len(problem.capacities)
    for i, (need, roster) in enumerate(zip(problem.needs, problem.supports)):
        count = need + failures
        options = []
        for selected in combinations(range(len(roster)), count):
            for assigned in permutations(range(domains), count):
                if all(d in roster[r] for r, d in zip(selected, assigned)):
                    options.append(tuple((i, r, d) for r, d in zip(selected, assigned)))
        if not options:
            return None
        cell_options.append(options)
    for selections in product(*cell_options):
        plan = tuple(item for cell in selections for item in cell)
        if all(sum(d == domain for _, _, d in plan) <= capacity
               for domain, capacity in enumerate(problem.capacities)):
            return plan
    return None


def literal_robust(problem, failures, plan):
    """Actual distinct surviving rows, allowing duplicates in a general plan."""
    domains = range(len(problem.capacities))
    for count in range(failures + 1):
        for missing in combinations(domains, count):
            for i, need in enumerate(problem.needs):
                rows = {r for cell, r, d in plan if cell == i and d not in missing}
                if len(rows) < need:
                    return False
    return True
