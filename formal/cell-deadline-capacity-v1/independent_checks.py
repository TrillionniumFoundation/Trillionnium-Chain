"""Independent finite assignment and cut enumerators; no flow algorithm import."""
from __future__ import annotations

from itertools import combinations, product


def assignment_maximum(needs, supports, capacities):
    jobs = [(i, support) for i, roster in enumerate(supports) for support in roster]
    best = 0
    # Distinct shards may be left unused or assigned to one declared holder.
    for choices in product(*(tuple([-1]) + support for _, support in jobs)):
        per_cell, per_domain, total = [0] * len(needs), [0] * len(capacities), 0
        for (cell, _), domain in zip(jobs, choices):
            if domain >= 0:
                per_cell[cell] += 1
                per_domain[domain] += 1
                total += 1
        if all(a <= b for a, b in zip(per_cell, needs)) and all(
            a <= b for a, b in zip(per_domain, capacities)
        ):
            best = max(best, total)
    return best


def all_subsets(items):
    for size in range(len(items) + 1):
        yield from combinations(items, size)


def cut_minimum(needs, supports, capacities):
    best = sum(needs)
    for selected in all_subsets(tuple(range(len(needs)))):
        rows = [(cell, support) for cell in selected for support in supports[cell]]
        outside = sum(n for i, n in enumerate(needs) if i not in selected)
        for kept in all_subsets(tuple(range(len(rows)))):
            neighbors = {d for r in kept for d in rows[r][1]}
            bound = outside + len(rows) - len(kept) + sum(capacities[d] for d in neighbors)
            best = min(best, bound)
    return best
