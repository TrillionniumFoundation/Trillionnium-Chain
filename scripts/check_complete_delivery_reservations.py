#!/usr/bin/env python3
"""Independent finite scheduling checks for fixed exclusive-resource orders."""
from __future__ import annotations

import argparse
from dataclasses import replace
from fractions import Fraction
from itertools import combinations, permutations, product
import json
from pathlib import Path
import time

from complete_delivery_budget import Stage, maximum_admissible_state
from complete_delivery_reservations import ResourceOrder, maximum_reserved_state
from complete_delivery_reservations import reservation_windows, serialize_resources


def simulate(stages, requirements, orders, durations):
    """Simulate original dependencies and actual resource FIFO lists.

    This never constructs the reference module's augmented graph or computes
    a longest path. Resources stay held until a running job completes.
    None records a deadlock in the proposed order.
    """
    pending = {stage.name: stage for stage in stages}
    queues = {order.resource: list(order.stages) for order in orders}
    running, completed, held = {}, {}, set()
    now = 0
    while pending or running:
        for name, stage in list(sorted(pending.items())):
            resources = requirements[name]
            ready = set(stage.predecessors) <= set(completed)
            at_front = all(queues[r] and queues[r][0] == name for r in resources)
            if ready and at_front and not (set(resources) & held):
                running[name] = now + durations[name]
                held.update(resources)
                del pending[name]
        if not running:
            return None
        now = min(running.values())
        for name in sorted(name for name, finish in running.items() if finish == now):
            del running[name]
            completed[name] = now
            for resource in requirements[name]:
                assert queues[resource].pop(0) == name
                held.remove(resource)
    assert all(not queue for queue in queues.values())
    return completed


def resource_orders(requirements):
    resources = sorted({resource for row in requirements.values() for resource in row})
    choices = []
    for resource in resources:
        users = sorted(name for name, row in requirements.items() if resource in row)
        choices.append(tuple(ResourceOrder(resource, tuple(order)) for order in permutations(users)))
    return product(*choices)


def check_windows(plan, windows):
    by_name = {window.stage: window for window in windows}
    for stage in plan.stages:
        row = by_name[stage.name]
        assert row.start >= 0 and row.finish > row.start
        for predecessor in stage.predecessors:
            assert by_name[predecessor].finish <= row.start
    for left, right in combinations(windows, 2):
        if set(left.resources) & set(right.resources):
            assert left.finish <= right.start or right.finish <= left.start


def exhaustive_checks():
    counts = {"orderings": 0, "feasible_orderings": 0, "cyclic_orderings_refused": 0,
              "worst_duration_event_runs": 0, "shorter_duration_event_runs": 0,
              "state_cap_comparisons": 0, "fractional_clock_window_checks": 0}
    names = ("a", "b", "c")
    edges = tuple(combinations(names, 2))
    requirement_choices = ((), ("cpu",), ("disk",), ("cpu", "disk"))
    for bits in product((False, True), repeat=len(edges)):
        parents = {name: [] for name in names}
        for include, (left, right) in zip(bits, edges):
            if include:
                parents[right].append(left)
        stages = tuple(Stage(name, tuple(parents[name]), 0, i + 2, i + 1)
                       for i, name in enumerate(names)) + (Stage("done", names, 0, 1),)
        for resource_rows in product(requirement_choices, repeat=3):
            requirements = dict(zip(names, resource_rows)) | {"done": ()}
            for orders in resource_orders(requirements):
                counts["orderings"] += 1
                durations0 = {stage.name: int(stage.residence_bound(0)) for stage in stages}
                observed0 = simulate(stages, requirements, orders, durations0)
                if observed0 is None:
                    try:
                        serialize_resources(stages, "done", requirements, orders)
                    except ValueError as error:
                        assert str(error) == "dependency cycle"
                    else:
                        raise AssertionError("resource deadlock accepted")
                    counts["cyclic_orderings_refused"] += 1
                    continue
                plan = serialize_resources(stages, "done", requirements, orders)
                counts["feasible_orderings"] += 1
                for state in (0, 2, 5):
                    bound, windows = reservation_windows(plan, state)
                    check_windows(plan, windows)
                    durations = {stage.name: int(stage.residence_bound(state)) for stage in stages}
                    observed = simulate(stages, requirements, orders, durations)
                    assert observed is not None
                    assert bound.physical_ticks == observed["done"]
                    assert dict(bound.stage_finish) == observed
                    counts["worst_duration_event_runs"] += 1
                    for use_maximum in product((False, True), repeat=3):
                        actual = {name: durations[name] if high else 1
                                  for name, high in zip(names, use_maximum)} | {"done": 1}
                        shorter = simulate(stages, requirements, orders, actual)
                        assert shorter is not None
                        assert all(shorter[name] <= finish for name, finish in bound.stage_finish)
                        counts["shorter_duration_event_runs"] += 1
                deadline = Fraction(25)
                feasible = []
                for state in range(11):
                    durations = {stage.name: int(stage.residence_bound(state)) for stage in stages}
                    observed = simulate(stages, requirements, orders, durations)
                    assert observed is not None
                    if observed["done"] <= deadline:
                        feasible.append(state)
                expected = max(feasible) if feasible else None
                assert maximum_reserved_state(plan, deadline, 10) == expected
                counts["state_cap_comparisons"] += 11
                fractional = tuple(replace(stage, clock_rate_floor=Fraction(999, 1000),
                                           suspension_ticks=1) for stage in stages)
                fraction_plan = serialize_resources(fractional, "done", requirements, orders)
                _, windows = reservation_windows(fraction_plan, 3)
                check_windows(fraction_plan, windows)
                counts["fractional_clock_window_checks"] += 1
    return counts


def negative_checks():
    stages = (Stage("a", (), 0, 2), Stage("b", ("a",), 0, 3))
    requirements = {"a": ("cpu",), "b": ("cpu",)}
    orders = (ResourceOrder("cpu", ("a", "b")),)
    calls = [
        lambda: serialize_resources(list(stages), "b", requirements, orders),
        lambda: serialize_resources(stages, "b", {"a": ("cpu",)}, orders),
        lambda: serialize_resources(stages, "b", requirements | {"x": ()}, orders),
        lambda: serialize_resources(stages, "b", {"a": ["cpu"], "b": ("cpu",)}, orders),
        lambda: serialize_resources(stages, "b", {"a": ("cpu", "cpu"), "b": ("cpu",)}, orders),
        lambda: serialize_resources(stages, "b", {"a": (True,), "b": ("cpu",)}, orders),
        lambda: serialize_resources(stages, "b", requirements, list(orders)),
        lambda: serialize_resources(stages, "b", requirements, ()),
        lambda: serialize_resources(stages, "b", requirements, orders + orders),
        lambda: serialize_resources(stages, "b", requirements, (ResourceOrder("cpu", ("a",)),)),
        lambda: serialize_resources(stages, "b", requirements, (ResourceOrder("cpu", ("a", "a", "b")),)),
        lambda: serialize_resources(stages, "b", requirements, (ResourceOrder("cpu", ("a", "x")),)),
        lambda: serialize_resources(stages, "b", requirements, (ResourceOrder("cpu", ("b", "a")),)),
        lambda: serialize_resources(stages, "b", requirements, orders + (ResourceOrder("disk", ("a",)),)),
        lambda: serialize_resources(stages, "b", requirements, (ResourceOrder("cpu", []),)),
        lambda: serialize_resources(stages + (Stage("uncovered", (), 0, 1),), "b",
                                    requirements | {"uncovered": ()}, orders),
        lambda: serialize_resources(stages, "b", {"a": tuple(str(i) for i in range(129)), "b": ()}, ()),
    ]
    plan = serialize_resources(stages, "b", requirements, orders)
    calls.extend((
        lambda: reservation_windows(replace(plan, requirements=plan.requirements + (plan.requirements[0],))),
        lambda: reservation_windows(replace(plan, resource_edges=())),
        lambda: reservation_windows(replace(plan, orders=())),
        lambda: reservation_windows(plan, True),
        lambda: maximum_reserved_state(plan, 10.0, 10),
        lambda: maximum_reserved_state(plan, Fraction(10), True),
    ))
    for index, call in enumerate(calls):
        try:
            call()
        except ValueError:
            pass
        else:
            raise AssertionError(f"negative control {index} accepted")
    return len(calls)


def contention_example():
    stages = (Stage("fetch", (), 0, 10), Stage("verify", ("fetch",), 0, 5, 1),
              Stage("state", ("fetch",), 0, 5, 2),
              Stage("select", ("verify", "state"), 0, 1))
    requirements = {"fetch": ("network",), "verify": ("cpu",),
                    "state": ("cpu",), "select": ("cpu",)}
    orders = (ResourceOrder("network", ("fetch",)),
              ResourceOrder("cpu", ("verify", "state", "select")))
    plan = serialize_resources(stages, "select", requirements, orders)
    unconstrained = maximum_admissible_state(stages, "select", Fraction(100), 100)
    reserved = maximum_reserved_state(plan, Fraction(100), 100)
    assert (unconstrained, reserved) == (42, 26)
    bound, windows = reservation_windows(plan, unconstrained)
    assert bound.physical_ticks == 147
    check_windows(plan, windows)
    return {"input_kind": "synthetic_exact_service_assumptions",
            "unit": "declared_common_tick", "deadline": 100,
            "state_cap_ignoring_shared_cpu": unconstrained,
            "state_cap_respecting_cpu_order": reserved,
            "serialized_budget_at_unconstrained_cap": int(bound.physical_ticks),
            "production_capacity_measurement": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    began = time.monotonic()
    result = {"schema": "complete-delivery-resource-reservation-checks-v1",
              "checks": exhaustive_checks(), "negative_controls": negative_checks(),
              "contention_example": contention_example(),
              "hardware_reserved": False, "production_service_bounds_measured": False,
              "unknown_parameter_closed": False, "complete_delivery_obligation_closed": False,
              "status": "PASS", "seconds": time.monotonic() - began}
    raw = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(raw, encoding="utf-8")
    print(raw, end="")


if __name__ == "__main__":
    main()
