#!/usr/bin/env python3
"""Finite arithmetic checks of a conditional resource-accounting lemma.

No project source, native code, network, simulator, prover, or benchmark runs.
All cost vectors are deliberately abstract inputs, never observations.
"""
from fractions import Fraction
from itertools import combinations, product
from pathlib import Path
import hashlib
import json
import time

RESOURCES = ("CPU_quanta", "ingress_bytes", "ordering_quanta", "local_IO_bytes", "next_use_quanta")
CAPACITY = (4, 8, 2, 6, 2)


def rational(value):
    value = Fraction(value)
    return {"numerator": value.numerator, "denominator": value.denominator}


def subsets(values):
    values = tuple(values)
    for count in range(len(values) + 1):
        for chosen in combinations(values, count):
            yield frozenset(chosen)


def graph():
    # Context-identical base fetch F is shared. Per effect: P->V, parallel DA D,
    # O requires V and D, L requires O and F, then next-use U.
    deps = {"F": frozenset()}
    cost = {"F": (1, 8, 0, 0, 0)}
    for j in range(2):
        deps.update({f"P{j}": frozenset(), f"V{j}": frozenset({f"P{j}"}),
                     f"D{j}": frozenset(), f"O{j}": frozenset({f"V{j}", f"D{j}"}),
                     f"L{j}": frozenset({f"O{j}", "F"}), f"U{j}": frozenset({f"L{j}"})})
        cost.update({f"P{j}": (8, 0, 0, 0, 0), f"V{j}": (2, 0, 0, 0, 0),
                     f"D{j}": (1, 4, 0, 0, 0), f"O{j}": (1, 0, 1, 0, 0),
                     f"L{j}": (1, 0, 0, 6, 0), f"U{j}": (2, 0, 0, 0, 2)})
    return deps, cost


def ancestry_walk(selected, deps):
    remaining, visited = list(selected), set()
    while remaining:
        current = remaining.pop()
        if current in visited:
            continue
        visited.add(current)
        remaining.extend(deps[current])
    return frozenset(visited)


def transitive_matrix(deps):
    # Independent Boolean-matrix oracle, not the ancestry traversal.
    names = tuple(deps)
    reached = {(a, b): a == b or b in deps[a] for a in names for b in names}
    for k in names:
        for a in names:
            for b in names:
                reached[a, b] = reached[a, b] or (reached[a, k] and reached[k, b])
    return names, reached


def vector_add(*values):
    return tuple(sum(items) for items in zip(*values))


def work(nodes, cost):
    return tuple(sum(cost[n][r] for n in nodes) for r in range(len(RESOURCES)))


def finite_ancestry_accounting():
    deps, cost = graph()
    names, reached = transitive_matrix(deps)
    ideals = [s for s in subsets(names) if all(deps[n] <= s for n in s)]
    terminals = frozenset({"U0", "U1"})
    initial_sets = [s for s in ideals if not (s & terminals)]
    states = resource_equalities = 0
    failed_partial_cases = (((0, 0, 0, 0, 0), (0, 0, 0, 0, 0)),
                            ((3, 2, 0, 0, 0), (0, 0, 0, 0, 0)),
                            ((3, 2, 0, 0, 0), (1, 1, 0, 0, 0)))
    for initial in initial_sets:
        for completed in ideals:
            if not initial <= completed:
                continue
            for accepted in subsets(completed & terminals):
                required = ancestry_walk(accepted, deps)
                independent = frozenset(n for n in names if any(reached[a, n] for a in accepted))
                assert required == independent and required <= completed
                required_new = required - initial
                uncredited = completed - initial - required
                all_new = completed - initial
                assert required_new.isdisjoint(uncredited) and required_new | uncredited == all_new
                for wasted, unfinished in failed_partial_cases:
                    total_spent = vector_add(work(all_new, cost), wasted, unfinished)
                    mandatory_and_failed = vector_add(work(required_new, cost), wasted)
                    residual = vector_add(work(uncredited, cost), unfinished)
                    assert vector_add(mandatory_and_failed, residual) == total_spent
                    assert all(a <= b for a, b in zip(mandatory_and_failed, total_spent))
                    lower = max(Fraction(v, c) for v, c in zip(mandatory_and_failed, CAPACITY))
                    charged_lower = max(Fraction(v, c) for v, c in zip(total_spent, CAPACITY))
                    assert lower <= charged_lower
                    resource_equalities += len(RESOURCES)
                    states += 1
    all_required = ancestry_walk(terminals, deps)
    naive = vector_add(work(ancestry_walk({"U0"}, deps), cost), work(ancestry_walk({"U1"}, deps), cost))
    unique = work(all_required, cost)
    assert naive == vector_add(unique, cost["F"])
    return {"graph_nodes": len(names), "completed_dependency_ideals": len(ideals),
            "initial_intermediate_ideals": len(initial_sets), "finite_states_checked": states,
            "per_resource_equalities_checked": resource_equalities, "mismatches": 0,
            "resources": list(RESOURCES), "assumed_capacities": list(CAPACITY),
            "toy_unique_work_for_two_effects": list(unique),
            "toy_naively_duplicated_shared_ancestor_work": list(naive),
            "graph_and_costs_are_project_measurements": False}


def finite_retry_batch_ratios():
    cases = []
    for p, success, failed, batch, capacity in product(
            (Fraction(1, 4), Fraction(1, 2), Fraction(3, 4), Fraction(1)),
            (1, 4, 8), (0, 2, 6), (1, 4), (1, 4)):
        # Exact finite periodic trace; this establishes no stochastic model.
        successes, total = p.numerator, p.denominator
        trace_reward = successes * batch
        trace_work = successes * success + (total - successes) * failed
        direct = Fraction(capacity * trace_reward, trace_work)
        formula = Fraction(capacity) * p * batch / (p * success + (1 - p) * failed)
        assert direct == formula and direct <= Fraction(capacity * batch, success)
        cases.append({"success_fraction": rational(p), "success_work": success,
                      "failed_work": failed, "batch_reward": batch, "capacity": capacity,
                      "effective_reward_rate_bound": rational(formula)})
    batches = []
    for batch in (1, 2, 4, 8):
        fixed, per_item, capacity, arrival_rate = 6, 2, 8, 4
        demand = Fraction(fixed, batch) + per_item
        first_fill = Fraction(batch - 1, arrival_rate)
        mean_fill = Fraction(batch - 1, 2 * arrival_rate)
        assert sum(Fraction(batch - 1 - j, arrival_rate) for j in range(batch)) / batch == mean_fill
        batches.append({"batch": batch, "work_per_effect": rational(demand),
                        "resource_only_goodput_bound": rational(Fraction(capacity) / demand),
                        "first_item_fill_delay_at_regular_arrival": rational(first_fill),
                        "mean_fill_delay_at_regular_arrival": rational(mean_fill)})
    return {"ratio_cases": len(cases), "mismatches": 0, "cases": cases,
            "batch_cases": batches, "iid_or_stationary_runtime_established": False}


def interval_overlap(arrival, departure, horizon):
    return max(0, min(departure, horizon) - max(arrival, 0))


def finite_population_area():
    horizon = 3
    intervals = [(a, d) for a in (-1, 0, 1, 2) for d in (0, 1, 2, 3, 4) if a <= d]
    checks = censored = 0
    for size in (1, 2, 3):
        for trace in product(intervals, repeat=size):
            events = sorted({0, horizon} | {v for pair in trace for v in pair if 0 < v < horizon})
            area = Fraction(0)
            for left, right in zip(events, events[1:]):
                middle = Fraction(left + right, 2)
                active = sum(a <= middle < d for a, d in trace)
                area += active * (right - left)
            sojourn = sum(interval_overlap(a, d, horizon) for a, d in trace)
            assert area == sojourn
            accepted = sum(interval_overlap(a, d, horizon) for i, (a, d) in enumerate(trace) if i % 2 == 0)
            rejected = sum(interval_overlap(a, d, horizon) for i, (a, d) in enumerate(trace) if i % 2 == 1)
            assert area == accepted + rejected
            censored += any(a < 0 or d > horizon for a, d in trace)
            checks += 1
    return {"horizon": horizon, "individual_interval_choices": len(intervals),
            "traces_checked": checks, "with_window_censoring": censored,
            "mismatches": 0, "long_run_stationarity_established": False}


def main():
    begin = time.perf_counter()
    result = {"schema": "trnm-accepted-goodput-finite-reference-v1",
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "conditional_general_proof_is_in": "METHOD_ZH.md",
              "ancestry_accounting": finite_ancestry_accounting(),
              "retry_batch_arithmetic": finite_retry_batch_ratios(),
              "population_area": finite_population_area(),
              "project_or_cloud_execution": False, "benchmark_or_security_proof": False,
              "PoN13_obligations_closed": 0, "production_authority": False}
    result["finite_reference_wall_seconds"] = time.perf_counter() - begin
    raw = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
    with (Path(__file__).parent / "RESULT.json").open("xb") as stream:
        stream.write(raw)
    print(json.dumps({"status": "FINITE_REFERENCE_CHECKS_COMPLETED", "source_sha256": result["source_sha256"],
                      "ancestry_states": result["ancestry_accounting"]["finite_states_checked"],
                      "retry_cases": result["retry_batch_arithmetic"]["ratio_cases"],
                      "population_traces": result["population_area"]["traces_checked"],
                      "mismatches": 0, "seconds": result["finite_reference_wall_seconds"]}))


if __name__ == "__main__":
    main()
