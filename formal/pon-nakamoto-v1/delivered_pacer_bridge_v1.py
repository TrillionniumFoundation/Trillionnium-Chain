#!/usr/bin/env python3
"""Finite exact checks for a delivered-pacer mathematical reduction.

No native blocks, work proofs, peer traffic or deployment are produced.
"""
from __future__ import annotations

import argparse
from fractions import Fraction as F
import hashlib
from itertools import product
import json
from pathlib import Path
import time


def need(condition: bool, message: str) -> None:
    if not condition:
        raise ArithmeticError(message)


def frontier_checks() -> dict:
    models = cuts = zero_increments = large_weights = deadline_cuts = 0
    anchor = 40
    for delta in (0, 1, 3):
        for gamma in (0, 2):
            latency = delta+gamma
            for lag in (0, 2, 7):
                for length in (1, 2, 3):
                    for weights in product(sorted({1, lag+1, (1 << 100)+lag}), repeat=length):
                        for choices in product(sorted({0, lag}), repeat=length):
                            scores, paid, baseline = [], [], anchor
                            completions = [(latency+1)*(j+1) for j in range(length)]
                            for weight, chosen_lag in zip(weights, choices):
                                parent = max(anchor, baseline-chosen_lag)
                                need(baseline-parent <= lag, 'parent-selection premise')
                                score = parent+weight
                                increment = max(0, weight-lag)
                                scores.append(score)
                                paid.append(increment)
                                baseline = max(baseline, score)
                                need(baseline >= anchor+sum(paid), 'retained prefix induction')
                                zero_increments += increment == 0
                                large_weights += weight >= 1 << 100
                            for j, completion in enumerate(completions):
                                previous = completions[j-1] if j else 0
                                need(completion-gamma > previous+delta, 'strict binding separation')
                            for tick in range(delta, completions[-1]+delta+1):
                                for after_same_time in (False, True):
                                    if tick == delta and not after_same_time:
                                        continue
                                    frontiers = []
                                    for node_delay in (0, delta//2, delta):
                                        available = [anchor]
                                        for completion, score in zip(completions, scores):
                                            arrival = completion+node_delay
                                            if arrival < tick or (after_same_time and arrival == tick):
                                                available.append(score)
                                        frontiers.append(max(available))
                                    delivered = sum(value for completion, value in zip(completions, paid)
                                                    if completion+delta < tick)
                                    need(min(frontiers) >= anchor+delivered, 'common delivered frontier')
                                    if tick in [completion+delta for completion in completions]:
                                        deadline_cuts += 1
                                    cuts += 1
                            models += 1
    return {'declared_score_models': models, 'before_after_causal_cuts': cuts,
            'delivery_deadline_cuts': deadline_cuts,
            'paid_zero_increments': zero_increments, 'weights_at_least_2_pow_100': large_weights,
            'node_delivery_offsets': '0, floor(Delta/2), Delta',
            'scope': 'declared retained score inequalities; not complete native execution'}


def delayed_progress_checks() -> dict:
    accepted = excluded = cuts = exact_deadlines = zero_delay = 0
    for delta in (0, 1, 3):
        for gamma in (0, 2):
            latency = delta+gamma
            pace = latency+6
            for length in (1, 2, 3, 4):
                for gaps in product((latency+1, latency+5, latency+9), repeat=length):
                    completions = []
                    current = 0
                    for gap in gaps:
                        current += gap
                        completions.append(current)
                    for buffer in (0, pace, 2*pace):
                        if max(t-pace*(j+1) for j, t in enumerate(completions)) >= buffer:
                            excluded += 1
                            continue
                        accepted += 1
                        for quarter in range(4*(completions[-1]+delta)+1):
                            tick = F(quarter, 4)
                            delivered = sum(t+delta < tick for t in completions)
                            lower = max(F(0), (tick-buffer-delta)/pace-1)
                            need(delivered >= lower, 'strict delayed progress envelope')
                            if tick in [F(t+delta) for t in completions]:
                                exact_deadlines += 1
                            if delta == 0:
                                zero_delay += 1
                            cuts += 1
    return {'accepted_finite_schedules': accepted, 'outside_progress_envelope_schedules': excluded,
            'rational_time_cuts': cuts, 'exact_deadline_cuts': exact_deadlines,
            'zero_delay_time_cuts': zero_delay,
            'scope': 'through last supplied completion plus Delta only; no finite-trace extrapolation'}


def resource_checks() -> dict:
    checks = comparisons = 0
    for delta in (F(0), F(1,4), F(3)):
        for gamma in (F(0), F(1,2)):
            latency = delta+gamma
            nu = 1/(latency+2)
            theta, g = F(3,2), F(2)
            a = theta*g*nu
            for rho in (F(0), a/3, a):
                for buffer in (F(0), F(2,3), F(5)):
                    c = buffer+delta+1/nu
                    values = [rho*(c*F(i,8))-a*max(F(0), c*F(i,8)-c)
                              for i in range(25)]
                    need(max(values) == rho*c, 'delayed resource maximum')
                    checks += len(values)
                for cap in (g, g+1, F(1 << 100)):
                    need(-theta*cap+rho*delta < 0, 'comparison with previous capped reduction')
                    comparisons += 1
    return {'rational_envelope_points': checks, 'strict_capped_bound_comparisons': comparisons}


def run() -> dict:
    started = time.perf_counter()
    frontier = frontier_checks()
    progress = delayed_progress_checks()
    resource = resource_checks()
    here = Path(__file__).parent
    names = ['delivered_pacer_bridge_v1.py', 'DELIVERED_PACER_BRIDGE_V1.md',
             'PACER_RESOURCE_BRIDGE_V1.md', 'PACER_RESOURCE_ENVELOPE_REFINEMENT_V1.md',
             'NATIVE_EXECUTION_CERTIFICATE_V1.md']
    return {'schema': 'trnm-delivered-pacer-bridge-finite-checks-v1',
            'status': 'EXACT_FINITE_ABSTRACT_CHECKS_PASS',
            'source_sha256': {n: hashlib.sha256((here/n).read_bytes()).hexdigest() for n in names},
            'frontier_checks': frontier, 'delayed_progress_checks': progress,
            'resource_checks': resource, 'elapsed_seconds': time.perf_counter()-started,
            'native_execution': False, 'native_common_prefix_proved': False,
            'physical_parameters_measured': False, 'quantum_cost_model_calibrated': False,
            'qualification': 'HOLD_NO_GO', 'production_activation': False}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    output = json.dumps(run(), sort_keys=True, indent=2)+'\n'
    if args.output:
        with args.output.open('x', encoding='utf-8') as target:
            target.write(output)
    else:
        print(output, end='')


if __name__ == '__main__':
    main()
