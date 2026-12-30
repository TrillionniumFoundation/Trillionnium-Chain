"""Conditional delivery bounds with explicit exclusive resource orders.

The plan is a mathematical reservation description. This module does not
reserve hardware, authenticate a resource owner, measure a service bound or
grant admission in the production node.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from fractions import Fraction

from complete_delivery_budget import Bound, MAX_STAGES, Stage, delivery_bound
from complete_delivery_budget import maximum_admissible_state


MAX_RESOURCES = 128


@dataclass(frozen=True)
class ResourceOrder:
    resource: str
    stages: tuple[str, ...]


@dataclass(frozen=True)
class SerializedPlan:
    stages: tuple[Stage, ...]
    target: str
    requirements: tuple[tuple[str, tuple[str, ...]], ...]
    orders: tuple[ResourceOrder, ...]
    resource_edges: tuple[tuple[str, str, str], ...]


@dataclass(frozen=True)
class ReservationWindow:
    stage: str
    resources: tuple[str, ...]
    start: Fraction
    finish: Fraction


def _name(value: object, field: str) -> str:
    if type(value) is not str or not value or len(value) > 96:
        raise ValueError(field)
    return value


def serialize_resources(
    stages: tuple[Stage, ...], target: str,
    requirements: dict[str, tuple[str, ...]],
    orders: tuple[ResourceOrder, ...],
) -> SerializedPlan:
    """Add one predecessor edge per consecutive pair on each resource.

    Every stage explicitly declares all exclusive resources it will hold for
    its whole bounded residence interval. An empty tuple declares no such
    resource; it is not inferred from a missing declaration. Every used
    resource must have exactly one order containing all and only its users.
    An inconsistent order is refused if the augmented dependency graph cycles.

    Resource names are external slot identities. The caller must establish
    that distinct names really identify independent, exclusively reservable
    capacity and that the declaration covers the actual execution.
    """
    if type(stages) is not tuple or not 1 <= len(stages) <= MAX_STAGES:
        raise ValueError("bounded stage tuple")
    # Validate original dependencies and the complete target closure before
    # introducing resource edges. Such edges cannot repair missing data work.
    delivery_bound(stages, target, 0)
    by_name = {stage.name: stage for stage in stages}
    if type(requirements) is not dict or set(requirements) != set(by_name):
        raise ValueError("exact stage resource declarations")
    users: dict[str, set[str]] = {}
    for stage, resources in requirements.items():
        if type(resources) is not tuple or len(resources) > MAX_RESOURCES:
            raise ValueError("bounded resource tuple")
        for resource in resources:
            _name(resource, "resource name")
        if len(resources) != len(set(resources)):
            raise ValueError("duplicate stage resource")
        for resource in resources:
            users.setdefault(resource, set()).add(stage)
    if len(users) > MAX_RESOURCES:
        raise ValueError("resource count")
    if type(orders) is not tuple or len(orders) > MAX_RESOURCES:
        raise ValueError("bounded resource order tuple")
    seen: set[str] = set()
    predecessors = {stage.name: set(stage.predecessors) for stage in stages}
    edges: list[tuple[str, str, str]] = []
    for order in orders:
        if type(order) is not ResourceOrder:
            raise ValueError("resource order type")
        resource = _name(order.resource, "resource name")
        if resource in seen:
            raise ValueError("duplicate resource order")
        seen.add(resource)
        if type(order.stages) is not tuple or not 1 <= len(order.stages) <= MAX_STAGES:
            raise ValueError("bounded resource stage order")
        for stage in order.stages:
            _name(stage, "resource stage name")
        if len(order.stages) != len(set(order.stages)):
            raise ValueError("duplicate resource stage")
        if resource not in users or set(order.stages) != users[resource]:
            raise ValueError("exact resource user roster")
        for prior, following in zip(order.stages, order.stages[1:]):
            predecessors[following].add(prior)
            edges.append((resource, prior, following))
    if seen != set(users):
        raise ValueError("missing resource order")
    augmented = tuple(replace(stage, predecessors=tuple(sorted(predecessors[stage.name])))
                      for stage in stages)
    # This also checks cycles introduced jointly by different resources.
    delivery_bound(augmented, target, 0)
    return SerializedPlan(
        augmented, target,
        tuple((stage, tuple(sorted(requirements[stage]))) for stage in sorted(by_name)),
        tuple(sorted(orders, key=lambda order: order.resource)), tuple(sorted(edges)),
    )


def reservation_windows(plan: SerializedPlan, state_items: int = 0) -> tuple[Bound, tuple[ReservationWindow, ...]]:
    """Return exact earliest windows for the declared worst-case durations.

    These windows demonstrate the mathematical plan's resource feasibility;
    they do not prove that an operating system or provider enforces the plan.
    """
    if type(plan) is not SerializedPlan:
        raise ValueError("serialized plan")
    # A public dataclass can be constructed directly. Revalidate the resource
    # roster and graph instead of trusting a forged or replaced plan value.
    checked = serialize_resources(plan.stages, plan.target, dict(plan.requirements), plan.orders)
    if checked != plan:
        raise ValueError("noncanonical serialized plan")
    bound = delivery_bound(plan.stages, plan.target, state_items)
    finishes = dict(bound.stage_finish)
    resources = dict(plan.requirements)
    windows = tuple(ReservationWindow(stage.name, resources[stage.name],
                                     finishes[stage.name] - stage.residence_bound(state_items),
                                     finishes[stage.name])
                    for stage in sorted(plan.stages, key=lambda stage: stage.name))
    return bound, windows


def maximum_reserved_state(plan: SerializedPlan, deadline: Fraction, state_limit: int) -> int | None:
    """Largest conditional state cap for one fixed resource ordering."""
    reservation_windows(plan, 0)
    return maximum_admissible_state(plan.stages, plan.target, deadline, state_limit)
