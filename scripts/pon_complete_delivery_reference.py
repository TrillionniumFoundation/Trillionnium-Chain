#!/usr/bin/env python3
"""Fixed finite exact service-model checks; no native or network execution."""
from __future__ import annotations
import argparse
from fractions import Fraction as Q
import hashlib
from itertools import combinations_with_replacement, product
import json
from pathlib import Path
import sys
import time

Z = Q(0)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode() + b"\n"


def curve(rate, latency, elapsed):
    return rate * max(Z, elapsed - latency)


def breakpoint_convolution(r1, t1, r2, t2, elapsed):
    candidates = {Z, elapsed}
    candidates.update(x for x in (t1, elapsed - t2) if 0 <= x <= elapsed)
    return min(curve(r1, t1, x) + curve(r2, t2, elapsed - x) for x in candidates)


def arrival_burst(arrivals, rho, weights=None):
    weights = (Q(1),) * len(arrivals) if weights is None else weights
    largest = Z
    for i in range(len(arrivals)):
        total = Z
        for j in range(i, len(arrivals)):
            total += weights[j]
            largest = max(largest, total - rho * (arrivals[j] - arrivals[i]))
    return largest


def fifo_departures(arrivals, costs, rates):
    """Serial FIFO completion recurrence, independent of the curve checks."""
    incoming, outputs = arrivals, []
    for row, rate in zip(costs, rates, strict=True):
        previous, outgoing = Z, []
        for release, cost in zip(incoming, row, strict=True):
            previous = max(release, previous) + cost / rate
            outgoing.append(previous)
        incoming = tuple(outgoing)
        outputs.append(incoming)
    return tuple(outputs)


def finite_algebra():
    rates = (Q(1, 2), Q(1), Q(3, 2), Q(2), Q(3))
    latencies = (Z, Q(1, 3), Q(1), Q(5, 4))
    convolution, leftover = 0, 0
    for r1, r2, t1, t2 in product(rates, rates, latencies, latencies):
        for k in range(61):
            elapsed = Q(k, 6)
            actual = breakpoint_convolution(r1, t1, r2, t2, elapsed)
            if actual != curve(min(r1, r2), t1 + t2, elapsed):
                raise AssertionError("concatenation mismatch")
            convolution += 1
    for capacity, latency, burst, frac in product(rates, latencies, (Z, Q(1, 3), Q(1), Q(2)), (Z, Q(1, 4), Q(1, 2), Q(3, 4))):
        cross_rate = capacity * frac
        rate = capacity - cross_rate
        delay = (capacity * latency + burst) / rate
        for k in range(61):
            elapsed = Q(k, 6)
            direct = max(Z, curve(capacity, latency, elapsed) - burst - cross_rate * elapsed)
            if direct != curve(rate, delay, elapsed):
                raise AssertionError("leftover service mismatch")
            leftover += 1
    return {"minplus_breakpoint_comparisons": convolution,
            "leftover_pointwise_comparisons": leftover}


def finite_fifo(cases=None):
    schedules = delay_checks = backlog_checks = credit_checks = 0
    max_ratio, digest = Z, hashlib.sha256()
    rates_set, rhos = (Q(1, 2), Q(1), Q(2)), (Z, Q(1, 4), Q(1, 2))
    weights, coverage = (Q(1), Q(3), Q(7)), {}
    for count in (2, 3):
        full = (1 << (3 * count)) - 1
        masks = tuple(range(64)) if count == 2 else tuple(sorted({0, full, 0b010101010, 0b101010101,
                   *(1 << k for k in range(9)), *(full ^ (1 << k) for k in range(9))}))
        coverage[str(count)] = len(masks)
        for released in combinations_with_replacement(range(1, 5), 3):
            arrivals = tuple(map(Q, released))
            sigmas = {rho: arrival_burst(arrivals, rho) for rho in rhos}
            credit_sigmas = {rho: arrival_burst(arrivals, 7 * rho, weights) for rho in rhos}
            for rates in product(rates_set, repeat=count):
                latency, rate = sum((1 / r for r in rates), Z), min(rates)
                for mask in masks:
                    costs = tuple(tuple(Q(1) if mask & (1 << (j * 3 + i)) else Q(1, 2)
                                        for i in range(3)) for j in range(count))
                    outputs = fifo_departures(arrivals, costs, rates)
                    departures = outputs[-1]
                    actual_delay = max(d - a for a, d in zip(arrivals, departures, strict=True))
                    times = sorted(set(arrivals + departures))
                    actual_backlog = max(sum(a <= t < d for a, d in zip(arrivals, departures, strict=True)) for t in times)
                    actual_credit = max(sum((w for a, d, w in zip(arrivals, departures, weights, strict=True)
                                             if a <= t < d), Z) for t in times)
                    local_backlogs, incoming = [], arrivals
                    for outgoing in outputs:
                        event_times = sorted(set(incoming + outgoing))
                        local_backlogs.append(max(sum(a <= t < d for a, d in zip(incoming, outgoing, strict=True))
                                                  for t in event_times))
                        incoming = outgoing
                    for rho in rhos:
                        delay = latency + sigmas[rho] / rate
                        backlog = sigmas[rho] + rho * latency
                        if actual_delay > delay or actual_backlog > backlog:
                            raise AssertionError("ordinary FIFO bound mismatch")
                        delay_checks += 1
                        backlog_checks += 1
                        debt_bound = min(7 * backlog, credit_sigmas[rho] + 7 * rho * delay)
                        if actual_credit > debt_bound:
                            raise AssertionError("weighted debt mismatch")
                        credit_checks += 1
                        prefix_latency = Z
                        for j, local_backlog in enumerate(local_backlogs):
                            prefix_latency += 1 / rates[j]
                            if local_backlog > sigmas[rho] + rho * prefix_latency:
                                raise AssertionError("intermediate backlog mismatch")
                            backlog_checks += 1
                        max_ratio = max(max_ratio, actual_delay / delay)
                    row = {"stages": count, "arrivals": released, "rates": list(map(str, rates)), "cost_mask": mask,
                           "departures": [list(map(str, row)) for row in outputs], "max_delay": str(actual_delay),
                           "max_backlog": actual_backlog, "max_outstanding_toy_credit": str(actual_credit)}
                    raw = canonical(row)
                    digest.update(raw)
                    if cases is not None:
                        cases.write(raw)
                    schedules += 1
    return {"ordinary_fifo_schedules": schedules, "fifo_delay_checks": delay_checks,
            "total_and_intermediate_backlog_checks": backlog_checks, "weighted_debt_checks": credit_checks,
            "largest_observed_delay_to_bound_ratio": str(max_ratio), "canonical_cases_sha256": digest.hexdigest(),
            "cost_masks_by_stage_count": coverage, "release_tuples": 20,
            "three_stage_cost_scope": "22 selected of 512 binary cost matrices; not exhaustive",
            "scope": "finite exact ordinary scheduling arithmetic, not native throughput"}


def toy_profile():
    # Entirely hypothetical resource units. No value is a calibrated Chain rate.
    names = ("transfer", "relation", "application", "commit")
    resources = ("wire", "cpu", "cpu", "disk")
    costs = (Q(2), Q(2), Q(3), Q(1))
    reserves = (Q(12), Q(4), Q(6), Q(4))
    capacities = {"wire": Q(12), "cpu": Q(10), "disk": Q(4)}
    for name, capacity in capacities.items():
        if sum((r for r, n in zip(reserves, resources, strict=True) if n == name), Z) > capacity:
            raise AssertionError("resource double counted")
    rates = tuple(r / c for r, c in zip(reserves, costs, strict=True))
    latencies = (Q(1, 10), Q(1, 20), Q(1, 10), Q(1, 5))
    latency = sum((t + 1 / r for t, r in zip(latencies, rates, strict=True)), Z)
    rate, sigma, rho = min(rates), Q(3), Q(1)
    delay, backlog = latency + sigma / rate, sigma + rho * latency
    if (rate, latency, delay, backlog) != (Q(2), Q(28, 15), Q(101, 30), Q(73, 15)):
        raise AssertionError("toy profile arithmetic mismatch")
    return {"hypothetical_only": True, "not_chain_profile_constants": True, "stage_names": names,
            "rate": str(rate), "latency": str(latency), "delay_bound": str(delay), "backlog_bound": str(backlog),
            "double_counted_cpu_rate_wrong": "10/3", "shared_cpu_robust_fluid_rate": "2"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-json", type=Path)
    parser.add_argument("--cases", type=Path, help="optional compact retained exact cases")
    args = parser.parse_args()
    if any(p is not None and p.exists() for p in (args.output_json, args.cases)):
        raise SystemExit("Refusing to overwrite retained evidence; choose a fresh output path")
    start = time.monotonic()
    algebra = finite_algebra()
    if args.cases is None:
        fifo = finite_fifo()
    else:
        with args.cases.open("xb") as handle:
            fifo = finite_fifo(handle)
    result = {"schema": "trnm.complete-delivery-reference-result.v1", "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "python": sys.version, "checks": {**algebra, **fifo}, "toy_profile": toy_profile(),
              "elapsed_seconds": time.monotonic() - start, "all_finite_checks_passed": True,
              "proof_scope": "conditional consequences; finite checks do not establish native premises",
              "native_parameters_calibrated": False, "native_execution_performed": False,
              "network_requests_performed": False, "consensus_security_qualified": False, "production_activation": False}
    data = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output_json is not None:
        with args.output_json.open("x") as handle:
            handle.write(data)
    print(data, end="")


if __name__ == "__main__":
    main()
