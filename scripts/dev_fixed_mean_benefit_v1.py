"""Exact conservative mean-net-benefit readback for a frozen cluster window.

This is a separately budgeted research calculation. A plan is data, not proof
that the risk was allocated, a sample was prospective, or its costs are complete.
It does not replace the existing conditional-mean e-process or mint authority.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import comb, isqrt
import hashlib
import json
import re

SCHEMA = "trnm-fixed-window-mean-net-benefit-v1"
MAX_CLUSTERS = 4096
MAX_ORDINAL = 1_000_000
RATIONAL_CAP = 10**12
SQRT_SCALE = 10**12
LOG_TERMS = 20


def require(condition, code):
    if not condition:
        raise ValueError(code)


def exact(value):
    require(type(value) in (int, Fraction), "EXACT_RATIONAL_REQUIRED")
    value = Fraction(value)
    require(abs(value.numerator) <= RATIONAL_CAP and value.denominator <= RATIONAL_CAP,
            "RATIONAL_BOUND")
    return value


def pin(value):
    require(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None,
            "DIGEST")
    return value


def wire(value):
    value = Fraction(value)
    return [str(value.numerator), str(value.denominator)]


def _log_between_one_and_two_upper(value):
    """2*atanh series with a rigorous positive remainder bound."""
    require(Fraction(1) <= value <= 2, "LOG_REDUCTION")
    z = (value - 1) / (value + 1)
    total = Fraction(0)
    term = z
    for index in range(LOG_TERMS):
        total += term / (2 * index + 1)
        term *= z * z
    remainder = term / ((2 * LOG_TERMS + 1) * (1 - z * z))
    return 2 * (total + remainder)


def log_upper(value):
    """A rational upper bound for natural log(value), value >= 1."""
    require(type(value) in (int, Fraction), "LOG_EXACT_RATIONAL")
    value = Fraction(value)
    require(value >= 1, "LOG_DOMAIN")
    power = 0
    reduced = value
    while reduced > 2:
        reduced /= 2
        power += 1
    return power * _log_between_one_and_two_upper(Fraction(2)) + _log_between_one_and_two_upper(reduced)


def sqrt_upper(value):
    """Smallest rational on the fixed 1e-12 grid above the exact square root."""
    require(type(value) in (int, Fraction), "SQRT_EXACT_RATIONAL")
    value = Fraction(value)
    require(value >= 0, "SQRT_DOMAIN")
    numerator = value.numerator * SQRT_SCALE**2
    root = isqrt(numerator // value.denominator)
    if root * root * value.denominator < numerator:
        root += 1
    return Fraction(root, SQRT_SCALE)


@dataclass(frozen=True)
class FrozenMeanPlan:
    parent_sha256: str
    candidate_sha256: str
    cluster_rule_sha256: str
    complete_cost_rule_sha256: str
    risk_allocation_sha256: str
    candidate_ordinal: int
    look_ordinal: int
    comparison_count: int
    planned_clusters: int
    maximum_clusters: int
    cost_weight: Fraction
    cost_cap: Fraction
    comparison_roster: tuple[tuple[str, str], ...]
    cluster_roster: tuple[str, ...]
    required_mean_gain: Fraction = Fraction(0)
    total_alpha: Fraction = Fraction(1, 20)

    def checked(self):
        for identity in (self.parent_sha256, self.candidate_sha256,
                         self.cluster_rule_sha256, self.complete_cost_rule_sha256,
                         self.risk_allocation_sha256):
            pin(identity)
        for index in (self.candidate_ordinal, self.look_ordinal):
            require(type(index) is int and 1 <= index <= MAX_ORDINAL, "RISK_ORDINAL")
        require(type(self.comparison_count) is int and 1 <= self.comparison_count <= 64,
                "COMPARISON_COUNT")
        require(type(self.planned_clusters) is int and type(self.maximum_clusters) is int
                and 1 <= self.planned_clusters <= self.maximum_clusters <= MAX_CLUSTERS,
                "CLUSTER_COUNT")
        require(type(self.comparison_roster) is tuple
                and len(self.comparison_roster) == self.comparison_count, "COMPARISON_ROSTER")
        for item in self.comparison_roster:
            require(type(item) is tuple and len(item) == 2, "COMPARISON_PAIR")
            pin(item[0]); pin(item[1])
        require(len(set(self.comparison_roster)) == len(self.comparison_roster)
                and (self.parent_sha256, self.candidate_sha256) in self.comparison_roster,
                "COMPARISON_MEMBERSHIP")
        require(type(self.cluster_roster) is tuple
                and len(self.cluster_roster) == self.planned_clusters, "CLUSTER_ROSTER")
        for identity in self.cluster_roster:pin(identity)
        require(len(set(self.cluster_roster)) == len(self.cluster_roster), "DUPLICATE_CLUSTER")
        alpha, rho, cap, margin = map(exact, (self.total_alpha, self.cost_weight,
                                            self.cost_cap, self.required_mean_gain))
        require(0 < alpha <= Fraction(1, 20), "ALPHA_DOMAIN")
        require(rho >= 0 and cap > 0 and 0 <= margin < 1 + rho * cap, "UTILITY_DOMAIN")
        j, t, k = self.candidate_ordinal, self.look_ordinal, self.comparison_count
        per_test = alpha / (k * j * (j + 1) * t * (t + 1))
        return alpha, rho, cap, margin, per_test


@dataclass(frozen=True)
class ClusterObservation:
    """One complete, preregistered cluster, with enclosing cost/loss intervals.

    Every loss is a cluster mean in [0,1]. Cost is in the common frozen unit.
    Unknown cost is an interval, such as [0, cap], never a fabricated zero.
    """
    cluster_sha256: str
    parent_loss: tuple[Fraction, Fraction]
    candidate_loss: tuple[Fraction, Fraction]
    parent_cost: tuple[Fraction, Fraction]
    candidate_cost: tuple[Fraction, Fraction]

    def bounds(self, rho, cap):
        pin(self.cluster_sha256)

        def interval(value, maximum):
            require(type(value) is tuple and len(value) == 2, "INTERVAL_SHAPE")
            lo, hi = map(exact, value)
            require(0 <= lo <= hi <= maximum, "INTERVAL_DOMAIN")
            return lo, hi

        pl, ph = interval(self.parent_loss, 1)
        cl, ch = interval(self.candidate_loss, 1)
        pcl, pch = interval(self.parent_cost, cap)
        ccl, cch = interval(self.candidate_cost, cap)
        return pl - ch - rho * (cch - pcl), ph - cl - rho * (ccl - pch)


def assess_mean(plan, observations):
    """Conservative one-sided mean lower bound; no risk is allocated here.

    The horizon, all compared models, complete cost rule and cluster memberships
    must be frozen before outcomes. Independent bounded cluster gains suffice.
    More generally the same bound covers the average predictable conditional
    means under a valid bounded sequential sampling protocol. It says nothing
    about unobserved future drift, omitted clusters, or reset risk ledgers.
    """
    require(type(plan) is FrozenMeanPlan, "PLAN_TYPE")
    _, rho, cap, margin, alpha = plan.checked()
    require(type(observations) is tuple and len(observations) == plan.planned_clusters,
            "FROZEN_HORIZON_REQUIRED")
    require(all(type(row) is ClusterObservation for row in observations), "OBSERVATION_TYPE")
    identities = [pin(row.cluster_sha256) for row in observations]
    require(len(set(identities)) == len(identities), "DUPLICATE_CLUSTER")
    require(tuple(identities) == plan.cluster_roster, "FROZEN_CLUSTER_ROSTER_REQUIRED")
    bounds = [row.bounds(rho, cap) for row in observations]
    n = len(bounds)
    mean_lower = sum((x[0] for x in bounds), Fraction(0)) / n
    mean_upper = sum((x[1] for x in bounds), Fraction(0)) / n
    scale = 1 + rho * cap
    log_bound = log_upper(1 / alpha)
    radius_squared_upper = 2 * scale * scale * log_bound / n
    radius = sqrt_upper(radius_squared_upper)
    lower_confidence = max(-scale, mean_lower - radius)
    wins = sum(lo > 0 for lo, hi in bounds if lo == hi)
    losses = sum(lo < 0 for lo, hi in bounds if lo == hi)
    exact_directional = all(lo == hi for lo, hi in bounds)
    decisive = wins + losses
    sign_tail = Fraction(sum(comb(decisive, k) for k in range(wins, decisive + 1)),
                         2**decisive) if exact_directional else None
    plan_record = {
        "schema": SCHEMA + "/plan",
        "parent_sha256": plan.parent_sha256,
        "candidate_sha256": plan.candidate_sha256,
        "cluster_rule_sha256": plan.cluster_rule_sha256,
        "complete_cost_rule_sha256": plan.complete_cost_rule_sha256,
        "risk_allocation_sha256": plan.risk_allocation_sha256,
        "candidate_ordinal": plan.candidate_ordinal,
        "look_ordinal": plan.look_ordinal,
        "comparison_count": plan.comparison_count,
        "comparison_roster": [list(item) for item in plan.comparison_roster],
        "cluster_roster": list(plan.cluster_roster),
        "planned_clusters": plan.planned_clusters,
        "maximum_clusters": plan.maximum_clusters,
        "cost_weight": wire(rho), "cost_cap": wire(cap),
        "required_mean_gain": wire(margin), "total_alpha": wire(plan.total_alpha),
    }
    observation_record = [
        {"cluster_sha256": row.cluster_sha256,
         **{name: [wire(x) for x in getattr(row, name)] for name in
            ("parent_loss", "candidate_loss", "parent_cost", "candidate_cost")}}
        for row in observations]

    def digest(value):
        return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True,
                                        separators=(",", ":")).encode()).hexdigest()

    return {
        "schema": SCHEMA,
        "estimand": "equal-weight-mean-of-complete-cluster-net-gains",
        "quality_only": rho == 0,
        "frozen_plan": plan_record,
        "plan_sha256": digest(plan_record),
        "observation_sha256": digest(observation_record),
        "parent_sha256": plan.parent_sha256,
        "candidate_sha256": plan.candidate_sha256,
        "cluster_rule_sha256": plan.cluster_rule_sha256,
        "complete_cost_rule_sha256": plan.complete_cost_rule_sha256,
        "risk_allocation_sha256": plan.risk_allocation_sha256,
        "candidate_ordinal": plan.candidate_ordinal,
        "look_ordinal": plan.look_ordinal,
        "comparison_count": plan.comparison_count,
        "clusters": n,
        "alpha_per_test": wire(alpha),
        "mean_net_gain_interval": [wire(mean_lower), wire(mean_upper)],
        "gain_range": [wire(-scale), wire(scale)],
        "confidence_radius_upper": wire(radius),
        "mean_net_gain_lower_bound": wire(lower_confidence),
        "required_mean_gain": wire(margin),
        "mean_gate": lower_confidence > margin,
        "directional_sign_tail_only": None if sign_tail is None else wire(sign_tail),
        "risk_allocation_rule": "alpha/[K*j*(j+1)*t*(t+1)]",
        "numeric_method": "rational-log-series-upper-and-integer-sqrt-ceiling-v1",
        "sampling_authenticity_verified": False,
        "complete_cost_authenticity_verified": False,
        "risk_budget_consumed": False,
        "future_drift_stability_verified": False,
        "useful_work_authorized": False,
        "adoption_authorized": False,
        "settlement_authorized": False,
    }
