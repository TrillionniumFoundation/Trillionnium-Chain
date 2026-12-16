#!/usr/bin/env python3
"""Exact finite examples for a conditional credit-tail theorem, not a node.

Standard library only. The default writes deterministic JSON to stdout;
--output writes a new file and refuses to overwrite an existing observation.
No repository runtime, native qualifier, network, or security case is executed.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path

POLICIES = ("constant_quarter", "boundary_third", "state_adaptive", "time_adaptive")
HORIZONS = (8, 24, 64)
BARRIERS = (2, 3, 6)
BUDGET_COUNTS = (1, 2, 8, 64, 512)


def require(condition: bool, message: str) -> None:
    """Arithmetic checks remain active even when Python assertions are disabled."""
    if not condition:
        raise ArithmeticError(message)


def power_two(exponent: int) -> Fraction:
    return Fraction(2 ** exponent) if exponent >= 0 else Fraction(1, 2 ** -exponent)


def probability(policy: str, step: int, state: int) -> Fraction:
    """Fixed abstract rules depend only on the history before this transition."""
    return {
        "constant_quarter": Fraction(1, 4),
        "boundary_third": Fraction(1, 3),
        "state_adaptive": Fraction(1, 3) if state < 0 else Fraction(1, 6),
        "time_adaptive": Fraction(1, 3) if step % 3 else Fraction(1, 8),
    }[policy]


def encode(value: Fraction) -> dict[str, int]:
    return {"numerator": value.numerator, "denominator": value.denominator}


def finite_case(policy: str, horizon: int, barrier: int) -> dict:
    active, stopped = {0: Fraction(1)}, Fraction(0)
    stopped_wealth = Fraction(1)
    for step in range(horizon):
        next_active = {}
        for state, mass in active.items():
            p = probability(policy, step, state)
            require(0 <= p <= Fraction(1, 3), "conditional probability outside the abstract premise")
            require(2 * p + Fraction(1, 2) * (1 - p) <= 1, "conditional exponential factor exceeds one")
            for delta, chance in ((1, p), (-1, 1 - p)):
                target = state + delta
                portion = mass * chance
                if target >= barrier:
                    # For this fixed +/-1 example there is no overshoot.
                    require(target == barrier, "the fixed absorbing model cannot overshoot")
                    stopped += portion
                else:
                    next_active[target] = next_active.get(target, Fraction(0)) + portion
        active = next_active
        require(stopped + sum(active.values(), Fraction(0)) == 1, "prefix probability mass differs from one")
        stopped_wealth = stopped * power_two(barrier) + sum(
            (mass * power_two(state) for state, mass in active.items()), Fraction(0)
        )
        require(stopped_wealth <= 1, "stopped prefix wealth exceeds one")
    bound = power_two(-barrier)
    require(stopped <= bound, "finite first-passage probability exceeds its abstract bound")
    return {
        "policy": policy,
        "horizon": horizon,
        "barrier": barrier,
        "hit_probability": encode(stopped),
        "bound": encode(bound),
        "stopped_wealth_expectation": encode(stopped_wealth),
        "all_finite_prefix_masses_and_wealth_bounds_verified": True,
    }


def build_result() -> dict:
    rows = [
        finite_case(policy, horizon, barrier)
        for policy in POLICIES
        for horizon in HORIZONS
        for barrier in BARRIERS
    ]
    budgets = []
    for count in BUDGET_COUNTS:
        total = sum((Fraction(1, i * (i + 1)) for i in range(1, count + 1)), Fraction(0))
        remainder = Fraction(1, count + 1)
        require(total == 1 - remainder, "finite risk allocation does not telescope")
        budgets.append({
            "count": count,
            "allocated_fraction_of_alpha": encode(total),
            "unallocated_fraction_of_alpha": encode(remainder),
        })
    require(len(rows) == 36 and len(budgets) == 5, "fixed example roster changed")
    return {
        "schema": "trnm-time-uniform-credit-bound-v1",
        "status": "FINITE_ABSTRACT_CREDIT_ARITHMETIC_PASS",
        "cases": rows,
        "case_count": len(rows),
        "budget_checks": budgets,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "security_qualification": "HOLD_NO_GO",
        "network_or_repository_runtime_execution": False,
        "native_or_qualifier_execution": False,
        "abstract_constants_are_protocol_parameters": False,
        "pon_resource_model_calibrated": False,
        "common_prefix_or_lifetime_security_proven": False,
        "production_activation": False,
        "scope": "Exact finite examples for stated conditional mathematical assumptions only",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="new JSON path; existing files are never replaced")
    args = parser.parse_args()
    result = build_result()
    text = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output is None:
        print(text, end="")
    else:
        with args.output.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
        print(json.dumps({key: value for key, value in result.items() if key not in ("cases", "budget_checks")}))


if __name__ == "__main__":
    main()
