"""Independent finite controls for complete_delivery_budget.py.

No hardware service rate, network traffic or consensus work is generated.
"""
from __future__ import annotations

import argparse
from dataclasses import replace
from fractions import Fraction as F
from itertools import product
import hashlib
import json
from pathlib import Path
import random
import time

from complete_delivery_budget import (
    Stage, delivery_bound, maximum_admissible_state, observed_latency_interval,
    monotonic_elapsed,
)


def require(condition, explanation):
    if not condition:
        raise AssertionError(explanation)


def enumerate_paths(stages, target):
    by_name = {s.name: s for s in stages}

    def walk(name):
        stage = by_name[name]
        if not stage.predecessors:
            return [(name,)]
        return [path + (name,) for parent in stage.predecessors for path in walk(parent)]

    return walk(target)


def direct_path_bound(stages, target, state):
    by_name = {s.name: s for s in stages}
    values = []
    for path in enumerate_paths(stages, target):
        cost = F(0)
        for name in path:
            s = by_name[name]
            # Do not call the reference's stage-bound or DAG functions.
            service = s.base_service_ticks + s.per_state_item_ticks * state
            cost += F((1 + s.queued_ahead) * service + s.suspension_ticks) / s.clock_rate_floor
        values.append(cost)
    return max(values)


def queue_event_checks():
    """Every permutation of work/suspension ticks in finite FIFO examples.

    Processing one local tick takes 1/v physical ticks. A variable covered
    clock rate may be chosen anew at each tick. Completion is read from the
    event sequence, independently from the closed-form bound.
    """
    observations = 0
    for q, service, suspension in product(range(3), range(1, 4), range(3)):
        for actual_services in product(range(1, service + 1), repeat=q + 1):
            work = sum(actual_services)
            for suspend_at in range(work + 1):
                for floor in (F(1), F(1, 2), F(3, 4)):
                    timeline = ["work"] * work
                    timeline[suspend_at:suspend_at] = ["pause"] * suspension
                    for phase in range(3):
                        clock, physical, remaining = F(0), F(0), list(actual_services)
                        for tick, event in enumerate(timeline):
                            rate = (floor, F(1), F(5, 4))[(tick + phase) % 3]
                            clock += 1
                            physical += 1 / rate
                            if event == "work":
                                remaining[0] -= 1
                                if remaining[0] == 0:
                                    remaining.pop(0)
                        require(not remaining, "event schedule incomplete")
                        bound = delivery_bound((Stage("done", (), q, service, suspension_ticks=suspension,
                                                      clock_rate_floor=floor),), "done").physical_ticks
                        require(physical <= bound, "FIFO physical delay exceeds bound")
                        observations += 1
    return observations


def graph_and_state_checks():
    rng = random.Random(20261230)
    graph_cases, state_checks, changes = 0, 0, 0
    for case in range(2400):
        # A complete diamond dependency closure; all four stages are necessary.
        skeleton = (("fetch", ()), ("verify", ("fetch",)),
                    ("state", ("fetch",)), ("select", ("verify", "state")))
        stages = tuple(Stage(name, parents, rng.randrange(3), rng.randrange(1, 5),
                             rng.randrange(4), rng.randrange(3),
                             (F(1), F(1, 2), F(3, 4))[rng.randrange(3)])
                       for name, parents in skeleton)
        # Compare the dynamic program with all path sums for every N in scope.
        prior_path = None
        values = []
        for state in range(17):
            answer = delivery_bound(stages, "select", state)
            exact = direct_path_bound(stages, "select", state)
            require(answer.physical_ticks == exact, "DAG/path disagreement")
            if prior_path is not None and prior_path != answer.critical_path:
                changes += 1
            prior_path = answer.critical_path
            values.append(exact)
            state_checks += 1
        for deadline in (F(0), values[0] - F(1, 3), values[rng.randrange(17)],
                         values[8] + F(1, 7), values[-1] + 1):
            expected = max((n for n, value in enumerate(values) if value <= deadline), default=None)
            actual = maximum_admissible_state(stages, "select", deadline, 16)
            require(actual == expected, "admission cap/exhaustive disagreement")
            state_checks += 1
        graph_cases += 1
    return {"dag_instances": graph_cases, "exact_state_and_admission_comparisons": state_checks,
            "observed_critical_path_switches": changes}


def refusal_checks():
    base = Stage("end", (), 0, 1)
    checks = 0
    invalid = [
        ((), "end"), ((base, base), "end"),
        ((replace(base, predecessors=("missing",)),), "end"),
        ((replace(base, predecessors=("end",)),), "end"),
        ((Stage("unused", (), 0, 1), base), "end"),
        ((replace(base, queued_ahead=True),), "end"),
        ((replace(base, base_service_ticks=0),), "end"),
        ((replace(base, per_state_item_ticks=-1),), "end"),
        ((replace(base, suspension_ticks=-1),), "end"),
        ((replace(base, clock_rate_floor=F(0)),), "end"),
        ((replace(base, clock_rate_floor=1.0),), "end"),
    ]
    for stages, target in invalid:
        try:
            delivery_bound(stages, target)
        except ValueError:
            checks += 1
        else:
            raise AssertionError("invalid assumption accepted")
    for call in (
        lambda: monotonic_elapsed(100, 2, "boot-a", "boot-b", F(1)),
        lambda: monotonic_elapsed(1, 2, "boot-a", "boot-b", F(1)),
        lambda: observed_latency_interval(F(10), F(1), F(1), F(1)),
        lambda: maximum_admissible_state((base,), "end", F(10), True),
    ):
        try:
            call()
        except ValueError:
            checks += 1
        else:
            raise AssertionError("invalid clock or cap accepted")
    require(observed_latency_interval(F(10), F(9), F(1), F(2)) == (F(0), F(2)),
            "overlapping wall intervals")
    require(observed_latency_interval(F(10), F(20), F(1), F(2)) == (F(7), F(13)),
            "wall uncertainty")
    require(monotonic_elapsed(10, 16, "boot-a", "boot-a", F(3, 4)) == 8, "clock conversion")
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Create a new result JSON outside the source tree; stdout is always emitted.")
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    paths = [here / name for name in ("complete_delivery_budget.py", "check_complete_delivery_budget.py")]
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    start = time.perf_counter()
    queues = queue_event_checks()
    graph = graph_and_state_checks()
    refusals = refusal_checks()
    after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    require(before == after, "source changed during run")
    result = {
        "schema": "trnm.complete-delivery-conditional-finite-check.v1",
        "status": "PASS", "queue_event_schedules": queues, **graph,
        "refusal_checks": refusals, "clock_interval_positive_controls": 3,
        "source_sha256": before, "source_unchanged": True,
        "elapsed_seconds": time.perf_counter() - start,
        "production_source_executed": False, "network_executed": False,
        "service_guarantees_measured": False, "unknown_parameter_closed": False,
        "complete_delivery_obligation_closed": False,
        "scope": "exact finite checks of conditional FIFO/DAG/clock/state-cap algebra",
    }
    if args.output:
        with args.output.open("x", encoding="utf-8") as output:
            json.dump(result, output, indent=2, sort_keys=True)
            output.write("\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
