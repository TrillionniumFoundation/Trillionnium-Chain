#!/usr/bin/env python3
"""Finite accounting correction only. No project/native/proof/network execution."""
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import hashlib
import json

HORIZON = 2
OPTIONS = (
    (-5, 2, 'credited'), (-5, 2, 'failed'), (-5, 4, 'credited'),
    (-3, -1, 'credited'), (0, 2, 'credited'), (1, 2, 'uncredited'),
    (0, 1, 'failed'), (3, 4, 'credited'), (-1, 0, 'credited'),
    (-1, 1, 'uncredited'),
)

def q(value):
    value = F(value)
    return {'numerator': value.numerator, 'denominator': value.denominator}

def service_by_integral(trace, rate):
    events = sorted({0, HORIZON} | {v for a, d, _ in trace for v in (a, d) if 0 < v < HORIZON})
    total = F(0)
    for lo, hi in zip(events, events[1:]):
        middle = F(lo + hi, 2)
        active = sum(a <= middle < d for a, d, _ in trace)
        total += active * rate * (hi - lo)
    return total

def lifetime_partition(trace, rate):
    carry = sum(-a * rate for a, d, _ in trace if a < 0 < d)
    pending = sum((HORIZON - a) * rate for a, d, _ in trace if a < HORIZON < d)
    completed = {kind: sum((d - a) * rate for a, d, outcome in trace
                          if 0 < d <= HORIZON and outcome == kind)
                 for kind in ('credited', 'uncredited', 'failed')}
    return carry, pending, completed

def finite_check():
    traces = equalities = old_equalities_rejected = 0
    for size in (1, 2):
        for trace in product(OPTIONS, repeat=size):
            traces += 1
            for rate in (1, 2):
                service = service_by_integral(trace, rate)
                carry, pending, cost = lifetime_partition(trace, rate)
                rhs = sum(cost.values()) + pending
                assert service + carry == rhs
                assert cost['credited'] + cost['failed'] <= service + carry
                equalities += 1
                old_equalities_rejected += service != rhs
    # Root's actual mathematical counterexample: no executed project task.
    service = service_by_integral((OPTIONS[0],), 1)
    carry, pending, cost = lifetime_partition((OPTIONS[0],), 1)
    assert (service, carry, cost['credited'], pending) == (2, 5, 7, 0)
    reward_rate = F(1, HORIZON)
    old_bound = F(1, 7)
    corrected_bound = F(HORIZON + carry, HORIZON * 7)
    assert reward_rate > old_bound and reward_rate == corrected_bound
    old_remaining_lower = max(0, 7 - service)
    corrected_remaining_lower = max(0, 7 - carry - service)
    assert old_remaining_lower == 5 and corrected_remaining_lower == 0
    edge_cases = []
    for rewards, costs in (((0,), (2,)), ((1,), (8,)), ((0,), (0,)), ((1,), (0,))):
        value = None if sum(costs) == 0 else q(F(sum(rewards), sum(costs)))
        edge_cases.append({'rewards': rewards, 'costs': costs, 'ratio': value,
                           'defined': sum(costs) > 0})
    return {'schema': 'trnm-initial-inflight-credit-finite-correction-v1',
            'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'event_options': len(OPTIONS), 'traces_checked': traces,
            'per_resource_equalities': equalities, 'mismatches': 0,
            'old_zero_carry_formula_rejected_equalities': old_equalities_rejected,
            'counterexample': {'start': -5, 'end': 2, 'horizon': HORIZON,
               'window_service': q(service), 'initial_inflight_credit': carry,
               'full_completed_cost': cost['credited'], 'end_inflight_full_prefix': pending,
               'accepted_reward_rate': q(reward_rate), 'old_incorrect_bound': q(old_bound),
               'corrected_bound': q(corrected_bound),
               'old_incorrect_remaining_lower': int(old_remaining_lower),
               'corrected_remaining_lower': int(corrected_remaining_lower)},
            'positive_total_cost_edge_cases': edge_cases,
            'native_cloud_proof_network_execution': False,
            'general_proof_supplied_by_finite_examples': False,
            'PoN13_obligations_closed': 0, 'production_authority': False}

if __name__ == '__main__':
    result = finite_check()
    raw = (json.dumps(result, sort_keys=True, indent=2) + '\n').encode()
    with (Path(__file__).parent / 'INITIAL_WORK_RESULT.json').open('xb') as f:
        f.write(raw)
    print(json.dumps({k: result[k] for k in ('schema', 'traces_checked', 'per_resource_equalities',
                                           'mismatches', 'old_zero_carry_formula_rejected_equalities')}))
