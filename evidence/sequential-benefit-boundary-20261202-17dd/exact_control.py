#!/usr/bin/env python3
"""Finite exact controls for a conditional sequential-benefit proof.

This is research arithmetic, not a source/evaluator owner or payment gate.
All 2**12 paths are enumerated; no model, network or Rust process is run.
"""

from fractions import Fraction as F
from math import prod
import hashlib
import json
from pathlib import Path
import time

N = 12
ALPHA = F(1, 20)


def ratio(value):
    return {"numerator": value.numerator, "denominator": value.denominator}


def enumerate_paths(policy, alpha=ALPHA, positive_probability=F(1, 2)):
    threshold = 1 / alpha
    expected = [F(0) for _ in range(N + 1)]
    mass = [F(0) for _ in range(N + 1)]
    crossed = F(0)
    stopped_mean = F(0)
    nodes = 0
    stack = [(0, 0, F(1), F(1), None)]
    while stack:
        count, cumulative, wealth, probability, stopped = stack.pop()
        nodes += 1
        expected[count] += probability * wealth
        mass[count] += probability
        if stopped is None and wealth >= threshold:
            stopped = wealth
        if count == N:
            crossed += probability * (stopped is not None)
            stopped_mean += probability * (wealth if stopped is None else stopped)
            continue
        for sign, p in [(-1, 1 - positive_probability), (1, positive_probability)]:
            if policy == "fixed":
                bet = F(1, 2)
            elif policy == "predictable":
                bet = F(1, 2) if cumulative > 0 else F(1, 4)
            elif policy == "label_leak":
                bet = F(1, 2) if sign > 0 else F(0)
            else:
                raise ValueError("unknown finite policy")
            factor = 1 + bet * sign
            assert factor >= 0
            stack.append((count + 1, cumulative + sign, wealth * factor,
                          probability * p, stopped))
    assert mass == [F(1)] * (N + 1)
    assert nodes == 2 ** (N + 1) - 1
    return {
        "policy": policy,
        "nodes": nodes,
        "leaf_paths": 2 ** N,
        "alpha": ratio(alpha),
        "positive_probability": ratio(positive_probability),
        "all_prefix_expectations": [ratio(x) for x in expected],
        "crossing_probability": ratio(crossed),
        "stopped_expectation": ratio(stopped_mean),
    }, crossed, expected, stopped_mean


def main():
    started = time.perf_counter_ns()
    controls = []
    for policy in ("fixed", "predictable"):
        record, crossing, expected, stopped = enumerate_paths(policy)
        assert expected == [F(1)] * (N + 1)
        assert crossing <= ALPHA and stopped <= 1
        controls.append(record)
    record, crossing, expected, stopped = enumerate_paths(
        "fixed", positive_probability=F(1, 3)
    )
    assert expected == [F(5, 6) ** t for t in range(N + 1)]
    assert crossing <= ALPHA and stopped <= 1
    controls.append(record)

    # Betting on a just-seen label violates predictability, although each
    # factor is still nonnegative and every score is in the allowed range.
    leak, leak_probability, leak_expected, _ = enumerate_paths("label_leak")
    assert leak_expected == [F(5, 4) ** t for t in range(N + 1)]
    assert leak_probability > ALPHA

    # The same fair observation copied 12 times has marginal mean zero at
    # every index. Its conditional mean after the first index is not zero.
    repeated_probability = F(1, 2)
    repeated_expectation = (F(3, 2) ** N + F(1, 2) ** N) / 2
    assert F(3, 2) ** N >= 1 / ALPHA
    assert repeated_probability > ALPHA and repeated_expectation > 1

    # Each independent candidate here has a valid individual test. Resetting
    # the entire alpha budget for every candidate breaks the family guarantee.
    _, one_probability, _, _ = enumerate_paths("fixed")
    uncapped_family = 1 - (1 - one_probability) ** 16
    assert uncapped_family > ALPHA
    allocated = []
    probabilities = []
    for index in range(1, 17):
        alpha = ALPHA / (index * (index + 1))
        record, probability, _, _ = enumerate_paths("fixed", alpha=alpha)
        assert probability <= alpha
        probabilities.append(probability)
        allocated.append({"candidate": index, "alpha": ratio(alpha),
                          "crossing_probability": ratio(probability)})
    spent = sum((ALPHA / (j * (j + 1)) for j in range(1, 17)), F(0))
    assert spent == ALPHA * F(16, 17)
    finite_family = 1 - prod(1 - p for p in probabilities)
    assert finite_family <= spent < ALPHA

    result = {
        "schema": "trnm-sequential-benefit-proof-control-v1",
        "authority": "DENY_ALL",
        "production_gate_executed": False,
        "native_rust_executed": False,
        "independent_future_users_observed": False,
        "source_authentication_verified": False,
        "all_time_guarantee_is_from_proof_not_finite_enumeration": True,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "horizon": N,
        "nominal_family_alpha": ratio(ALPHA),
        "valid_controls": controls,
        "negative_label_leak": leak,
        "negative_reidentified_single_observation": {
            "crossing_probability": ratio(repeated_probability),
            "terminal_expected_capital": ratio(repeated_expectation),
        },
        "negative_reset_budget_16_independent_candidates": {
            "one_candidate_probability": ratio(one_probability),
            "family_probability": ratio(uncapped_family),
        },
        "allocated_16_independent_candidates": {
            "allocations": allocated,
            "total_spent": ratio(spent),
            "exact_family_probability": ratio(finite_family),
            "independence_used_for_this_exact_probability_only": True,
        },
        "elapsed_ns": time.perf_counter_ns() - started,
    }
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
