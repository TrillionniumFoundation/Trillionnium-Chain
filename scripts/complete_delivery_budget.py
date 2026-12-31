"""Exact conditional bounds for complete dependency delivery.

This is an independent mathematical reference. Inputs are service assumptions,
not measured guarantees. No consensus source, signature, work proof, network,
deployment, authorization or qualification is modified by this module.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Iterable


MAX_STAGES = 128


def _integer(value: object, minimum: int, field: str) -> int:
    if type(value) is not int or value < minimum:
        raise ValueError(field)
    return value


@dataclass(frozen=True)
class Stage:
    name: str
    predecessors: tuple[str, ...]
    queued_ahead: int
    base_service_ticks: int
    per_state_item_ticks: int = 0
    suspension_ticks: int = 0
    clock_rate_floor: Fraction = Fraction(1)

    def validate(self) -> None:
        if type(self.name) is not str or not self.name or len(self.name) > 96:
            raise ValueError("stage name")
        if type(self.predecessors) is not tuple or any(
            type(name) is not str or not name for name in self.predecessors
        ) or len(self.predecessors) != len(set(self.predecessors)):
            raise ValueError("predecessor roster")
        _integer(self.queued_ahead, 0, "queued_ahead")
        _integer(self.base_service_ticks, 1, "base_service_ticks")
        _integer(self.per_state_item_ticks, 0, "per_state_item_ticks")
        _integer(self.suspension_ticks, 0, "suspension_ticks")
        if type(self.clock_rate_floor) is not Fraction or not 0 < self.clock_rate_floor <= 1:
            raise ValueError("clock_rate_floor")

    def residence_bound(self, state_items: int) -> Fraction:
        self.validate()
        _integer(state_items, 0, "state_items")
        service = self.base_service_ticks + self.per_state_item_ticks * state_items
        return Fraction(self.suspension_ticks + (self.queued_ahead + 1) * service) / self.clock_rate_floor


@dataclass(frozen=True)
class Bound:
    physical_ticks: Fraction
    critical_path: tuple[str, ...]
    stage_finish: tuple[tuple[str, Fraction], ...]


def _validated_order(stages: Iterable[Stage], target: str) -> tuple[tuple[Stage, ...], dict[str, Stage]]:
    stages = tuple(stages)
    if not 1 <= len(stages) <= MAX_STAGES or any(type(stage) is not Stage for stage in stages):
        raise ValueError("stage count or type")
    by_name: dict[str, Stage] = {}
    for stage in stages:
        stage.validate()
        if stage.name in by_name:
            raise ValueError("duplicate stage")
        by_name[stage.name] = stage
    if type(target) is not str or target not in by_name:
        raise ValueError("target")
    for stage in stages:
        if any(name not in by_name for name in stage.predecessors):
            raise ValueError("missing predecessor")
    pending = set(by_name)
    ordered: list[Stage] = []
    completed: set[str] = set()
    while pending:
        ready = sorted(name for name in pending if set(by_name[name].predecessors) <= completed)
        if not ready:
            raise ValueError("dependency cycle")
        for name in ready:
            ordered.append(by_name[name])
        pending.difference_update(ready)
        completed.update(ready)
    closure, frontier = set(), [target]
    while frontier:
        name = frontier.pop()
        if name not in closure:
            closure.add(name)
            frontier.extend(by_name[name].predecessors)
    if closure != set(by_name):
        raise ValueError("stage outside complete target closure")
    return tuple(ordered), by_name


def delivery_bound(stages: Iterable[Stage], target: str, state_items: int = 0) -> Bound:
    """Longest-path physical residence bound under every declared premise."""
    _integer(state_items, 0, "state_items")
    ordered, _ = _validated_order(stages, target)
    finish: dict[str, Fraction] = {}
    paths: dict[str, tuple[str, ...]] = {}
    for stage in ordered:
        if stage.predecessors:
            parent = max(stage.predecessors, key=lambda name: (finish[name], name))
            start, path = finish[parent], paths[parent]
        else:
            start, path = Fraction(0), ()
        finish[stage.name] = start + stage.residence_bound(state_items)
        paths[stage.name] = path + (stage.name,)
    return Bound(finish[target], paths[target], tuple(sorted(finish.items())))


def maximum_admissible_state(stages: Iterable[Stage], target: str,
                             deadline: Fraction, state_limit: int) -> int | None:
    """Largest integer N in [0, state_limit] whose conditional bound fits.

    None means even N=0 is infeasible. The result is an admission calculation,
    not a measurement of the real node's capacity. It accounts for changes of
    the critical path as N grows.
    """
    stages = tuple(stages)
    _integer(state_limit, 0, "state_limit")
    if type(deadline) is not Fraction or deadline < 0:
        raise ValueError("deadline")
    if delivery_bound(stages, target, 0).physical_ticks > deadline:
        return None
    lo, hi = 0, state_limit + 1
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if delivery_bound(stages, target, mid).physical_ticks <= deadline:
            lo = mid
        else:
            hi = mid
    return lo


def observed_latency_interval(source_wall: Fraction, receiver_wall: Fraction,
                              source_error: Fraction, receiver_error: Fraction) -> tuple[Fraction, Fraction]:
    """Bounds one observed causal pair given actual endpoint error bounds.

    This does not extrapolate a worst-case latency from observations. All four
    inputs must refer to one common time unit and a covered calibration scope.
    """
    if any(type(value) is not Fraction for value in
           (source_wall, receiver_wall, source_error, receiver_error)):
        raise ValueError("exact clock values")
    if source_error < 0 or receiver_error < 0:
        raise ValueError("clock error")
    difference = receiver_wall - source_wall
    uncertainty = source_error + receiver_error
    if difference + uncertainty < 0:
        raise ValueError("clock intervals contradict causal order")
    return max(Fraction(0), difference - uncertainty), difference + uncertainty


def monotonic_elapsed(start: int, end: int, start_epoch: str, end_epoch: str,
                      clock_rate_floor: Fraction) -> Fraction:
    """A same-epoch observation; an unbridged restart is rejected."""
    _integer(start, 0, "start")
    _integer(end, start, "end")
    if type(start_epoch) is not str or not start_epoch or start_epoch != end_epoch:
        raise ValueError("monotonic epoch")
    if type(clock_rate_floor) is not Fraction or not 0 < clock_rate_floor <= 1:
        raise ValueError("clock_rate_floor")
    return Fraction(end - start) / clock_rate_floor
