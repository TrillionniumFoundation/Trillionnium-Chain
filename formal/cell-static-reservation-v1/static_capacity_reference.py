"""Finite reference for static whole-shard reservations under silent failures.

This is a combinatorial model. It neither fetches data nor authenticates MDS
codewords, administrative domains, real capacity, or production availability.
Row indexes below are disjoint across Cells; production identities would also
bind version, encoding/codeword, row number, length and authenticated content.
"""
from __future__ import annotations
from dataclasses import dataclass
from itertools import combinations, product


@dataclass(frozen=True)
class Instance:
    row_counts: tuple[int, ...]
    thresholds: tuple[int, ...]
    capacities: tuple[int, ...]
    holders_mask: int
    failures: int
    # Optional shared reservation constraints: (domain indexes, whole-shard slots).
    shared_budgets: tuple[tuple[tuple[int, ...], int], ...] = ()

    def validate(self):
        assert type(self.row_counts) is tuple and 1 <= len(self.row_counts) <= 4
        assert all(type(n) is int and 1 <= n <= 8 for n in self.row_counts)
        assert type(self.thresholds) is tuple and len(self.thresholds) == len(self.row_counts)
        assert all(type(k) is int and 1 <= k <= n
                   for n, k in zip(self.row_counts, self.thresholds))
        assert type(self.capacities) is tuple and 1 <= len(self.capacities) <= 6
        assert all(type(c) is int and 0 <= c <= 64 for c in self.capacities)
        assert type(self.failures) is int and 0 <= self.failures <= self.domains
        assert type(self.holders_mask) is int and 0 <= self.holders_mask < 1 << self.bits
        # Explicit enumeration bound, not a mathematical limitation of the theorem.
        assert self.holders_mask.bit_count() <= 16
        assert type(self.shared_budgets) is tuple
        for domains, capacity in self.shared_budgets:
            assert type(domains) is tuple and domains and len(set(domains)) == len(domains)
            assert all(type(d) is int and 0 <= d < self.domains for d in domains)
            assert type(capacity) is int and 0 <= capacity <= 64
        return self

    @property
    def domains(self):
        return len(self.capacities)

    @property
    def rows(self):
        return sum(self.row_counts)

    @property
    def bits(self):
        return self.rows * self.domains

    def cells(self):
        begin = 0
        answer = []
        for count in self.row_counts:
            answer.append(tuple(range(begin, begin + count)))
            begin += count
        return tuple(answer)


def edge_bit(instance, row, domain):
    return 1 << (row * instance.domains + domain)


def failure_sets(instance):
    return tuple(frozenset(values)
                 for size in range(instance.failures + 1)
                 for values in combinations(range(instance.domains), size))


def linear_reservation_bounds(instance):
    """Each pair (mask, capacity) encodes sum(x_e for e in mask) <= capacity."""
    domain_masks = tuple(sum(edge_bit(instance, row, d) for row in range(instance.rows))
                         for d in range(instance.domains))
    bounds = list(zip(domain_masks, instance.capacities))
    for domains, capacity in instance.shared_budgets:
        bounds.append((sum(domain_masks[d] for d in domains), capacity))
    return tuple(bounds)


def linear_survival_clauses(instance):
    """Exact no-auxiliary 0-1 clauses, not a count of duplicate deliveries.

    For each Cell i, each T of n_i-k_i+1 rows, and each allowed F:
        sum_{r in T, d not in F} x_(r,d) >= 1.
    The binary representation turns this inequality into (plan & mask) != 0.
    """
    clauses = []
    for rows, k in zip(instance.cells(), instance.thresholds):
        for missing_candidate in combinations(rows, len(rows) - k + 1):
            for failed in failure_sets(instance):
                clause = sum(edge_bit(instance, row, d)
                             for row in missing_candidate
                             for d in range(instance.domains) if d not in failed)
                clauses.append(clause)
    return tuple(clauses)


def binary_constraint_solutions(instance):
    """Enumerate allowed x masks; evaluate linear constraints literally."""
    instance.validate()
    bounds = linear_reservation_bounds(instance)
    clauses = linear_survival_clauses(instance)
    valid, feasible = set(), set()
    plan = instance.holders_mask
    candidates = 0
    while True:
        candidates += 1
        if all((plan & bits).bit_count() <= capacity for bits, capacity in bounds):
            valid.add(plan)
            if all(plan & clause for clause in clauses):
                feasible.add(plan)
        if plan == 0:
            break
        plan = (plan - 1) & instance.holders_mask
    return valid, feasible, candidates


def independent_delivery_oracle(instance):
    """Independent Cartesian reservation enumeration and literal deliveries.

    Domain choices are combinations of held rows, bounded before taking the
    Cartesian product. Survival uses set union, intersection and distinct-row
    cardinality; it does not use linear clauses or their compiler.
    """
    instance.validate()
    cells = tuple(frozenset(rows) for rows in instance.cells())
    choices = []
    for d, capacity in enumerate(instance.capacities):
        held = tuple(row for row in range(instance.rows)
                     if instance.holders_mask & (1 << (row * instance.domains + d)))
        choices.append(tuple(frozenset(rows)
                             for size in range(min(capacity, len(held)) + 1)
                             for rows in combinations(held, size)))
    faults = failure_sets(instance)
    full_scenarios = (1 << len(faults)) - 1
    valid, feasible = set(), set()
    reachable_scenarios = 0
    for assignments in product(*choices):
        if any(sum(len(assignments[d]) for d in domains) > capacity
               for domains, capacity in instance.shared_budgets):
            continue
        packed = 0
        for d, rows in enumerate(assignments):
            for row in rows:
                packed |= 1 << (row * instance.domains + d)
        valid.add(packed)
        successes = 0
        for number, failed in enumerate(faults):
            delivered = set()
            for d, rows in enumerate(assignments):
                if d not in failed:
                    delivered.update(rows)
            if all(len(delivered.intersection(cell)) >= k
                   for cell, k in zip(cells, instance.thresholds)):
                successes |= 1 << number
        reachable_scenarios |= successes
        if successes == full_scenarios:
            feasible.add(packed)
    # Union over schedules is intentionally outside the universal F test:
    # every scenario may be satisfied by a different schedule.
    offline_conditioned = reachable_scenarios == full_scenarios
    return valid, feasible, offline_conditioned


def row_subset_domain_characterization(instance, plan):
    """Eliminate F: every n_i-k_i+1 row subset must use > f domains."""
    row_domains = []
    for row in range(instance.rows):
        row_domains.append({d for d in range(instance.domains)
                            if plan & edge_bit(instance, row, d)})
    for rows, threshold in zip(instance.cells(), instance.thresholds):
        for chosen in combinations(rows, len(rows) - threshold + 1):
            domains = set().union(*(row_domains[row] for row in chosen))
            if len(domains) <= instance.failures:
                return False
    return True


def exact_y_constraints(instance, plan):
    """Read back the auxiliary binary OR formulation for a fixed plan.

    y_(r,F) >= x_(r,d) for every surviving d;
    y_(r,F) <= sum_(surviving d) x_(r,d);
    sum_(r in Cell i) y_(r,F) >= k_i.
    y is the unique binary OR forced by the first two families.
    """
    for failed in failure_sets(instance):
        ys = []
        for row in range(instance.rows):
            surviving = [int(bool(plan & edge_bit(instance, row, d)))
                         for d in range(instance.domains) if d not in failed]
            y = int(any(surviving))
            if not y <= sum(surviving) or any(y < x for x in surviving):
                return False
            ys.append(y)
        if any(sum(ys[row] for row in cell) < k
               for cell, k in zip(instance.cells(), instance.thresholds)):
            return False
    return True


def first_failing_scenario(instance, plan):
    for failed in failure_sets(instance):
        counts = []
        for cell in instance.cells():
            delivered = {row for row in cell
                         if any(plan & edge_bit(instance, row, d)
                                for d in range(instance.domains) if d not in failed)}
            counts.append(len(delivered))
        if any(count < k for count, k in zip(counts, instance.thresholds)):
            return {'failed_domains': sorted(failed), 'surviving_distinct_rows': counts}
    return None


def unpack_plan(instance, plan):
    return [[row for row in range(instance.rows) if plan & edge_bit(instance, row, d)]
            for d in range(instance.domains)]
