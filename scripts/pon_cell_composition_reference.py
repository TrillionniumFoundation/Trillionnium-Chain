#!/usr/bin/env python3
"""Exact finite set-function arithmetic; no project, model or network use."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import platform
import resource
import sys
import time

def analyse(values):
    gains = [values[1 << i] - values[0] for i in range(3)]
    contextual, baseline = {}, {}
    for i, j in itertools.combinations(range(3), 2):
        bits = (1 << i) | (1 << j)
        diffs = [values[s | bits] - values[s | (1 << i)] - values[s | (1 << j)] + values[s]
                 for s in range(8) if s & bits == 0]
        contextual[i, j] = max(0, -min(diffs))
        baseline[i, j] = max(0, -(values[bits] - values[1 << i] - values[1 << j] + values[0]))
    actual, lower, base_lower = [], [], []
    for mask in range(8):
        members = [i for i in range(3) if mask & (1 << i)]
        actual.append(values[mask] - values[0])
        lower.append(sum(gains[i] for i in members) - sum(contextual[i, j] for i, j in itertools.combinations(members, 2)))
        base_lower.append(sum(gains[i] for i in members) - sum(baseline[i, j] for i, j in itertools.combinations(members, 2)))
    return actual, lower, base_lower

def run():
    started = time.monotonic_ns()
    names = ('function_count', 'subset_comparisons', 'contextual_bound_violations',
             'contextual_bound_equalities', 'contextual_positive_bound_subsets',
             'contextual_positive_bound_nonpositive_actual', 'baseline_pair_bound_violations',
             'baseline_positive_bound_nonpositive_actual', 'functions_with_actual_positive_subset',
             'functions_with_positive_certified_subset', 'functions_with_positive_actual_but_no_positive_lower')
    totals = dict.fromkeys(names, 0); totals.update(minimum_slack=None, maximum_slack=None)
    digest = hashlib.sha256(); first_failure = None
    for values in itertools.product((-1, 0, 1), repeat=8):
        actual, lower, base = analyse(values)
        totals['function_count'] += 1
        totals['functions_with_actual_positive_subset'] += max(actual) > 0
        totals['functions_with_positive_certified_subset'] += max(lower) > 0
        totals['functions_with_positive_actual_but_no_positive_lower'] += max(actual) > 0 and max(lower) <= 0
        for mask in range(8):
            totals['subset_comparisons'] += 1
            slack = actual[mask] - lower[mask]
            totals['contextual_bound_violations'] += slack < 0
            totals['contextual_bound_equalities'] += slack == 0
            totals['contextual_positive_bound_subsets'] += lower[mask] > 0
            totals['contextual_positive_bound_nonpositive_actual'] += lower[mask] > 0 and actual[mask] <= 0
            totals['baseline_pair_bound_violations'] += base[mask] > actual[mask]
            totals['baseline_positive_bound_nonpositive_actual'] += base[mask] > 0 and actual[mask] <= 0
            if totals['minimum_slack'] is None or slack < totals['minimum_slack']: totals['minimum_slack'] = slack
            if totals['maximum_slack'] is None or slack > totals['maximum_slack']: totals['maximum_slack'] = slack
            if first_failure is None and base[mask] > 0 and actual[mask] <= 0:
                first_failure = {'values_by_mask': values, 'subset_mask': mask,
                                 'actual_gain': actual[mask], 'base_only_lower': base[mask],
                                 'valid_contextual_lower': lower[mask]}
        digest.update((json.dumps([values, actual, lower, base], separators=(',', ':')) + '\n').encode())
    assert totals['function_count'] == 6561 and totals['subset_comparisons'] == 52488
    assert totals['contextual_bound_violations'] == totals['contextual_positive_bound_nonpositive_actual'] == 0
    assert totals['baseline_pair_bound_violations'] > 0 and totals['baseline_positive_bound_nonpositive_actual'] > 0
    return totals, digest.hexdigest(), first_failure, started

if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--out', required=True); args = parser.parse_args()
    totals, digest, first, started = run()
    cubic = tuple(mask.bit_count() - (4 if mask == 7 else 0) for mask in range(8))
    ca, cl, cb = analyse(cubic)
    assert cubic == (0, 1, 1, 2, 1, 2, 2, -1) and ca[7] == -1 and cb[7] == 3 and cl[7] <= -1
    quadratic = tuple(sum((2, 3, 4)[i] for i in range(3) if mask & (1 << i))
                      - sum(cost for i, j, cost in ((0, 1, 1), (0, 2, 2), (1, 2, 3))
                            if mask & (1 << i) and mask & (1 << j)) for mask in range(8))
    qa, ql, _ = analyse(quadratic); assert qa == ql
    raw = Path(__file__).read_bytes()
    result = {'schema': 'finite-cell-composition-integer-arithmetic-v1', 'status': 'EXACT_FINITE_DOMAIN_PASS',
              'source': {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()},
              'python': sys.version, 'platform': platform.platform(),
              'domain': {'labels': 3, 'all_set_function_values': [-1, 0, 1],
                         'order': 'lexicographic itertools.product, values indexed by subset bit mask',
                         'all_contexts_per_pair': 2}, 'totals': totals,
              'canonical_all_rows_sha256': digest, 'first_base_only_failure': first,
              'cubic_example': {'values_by_mask': cubic, 'actual_full_gain': ca[7],
                                'base_only_lower': cb[7], 'all_context_lower': cl[7]},
              'tight_quadratic': {'values_by_mask': quadratic, 'actual_gains': qa, 'lower_bounds': ql},
              'arithmetic': 'Python integers only', 'model_or_repository_code_executed': False,
              'real_hepta_interaction_bounds_measured': False, 'quality_or_throughput_claimed': False,
              'universal_theorem_proved_by_enumeration': False,
              'elapsed_ns': time.monotonic_ns() - started,
              'peak_rss_kib_process_observation': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    body = (json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    path = Path(args.out)
    with path.open('xb') as f: f.write(body)
    print(json.dumps({'output': str(path), 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest(),
                      'totals': totals, 'canonical_all_rows_sha256': digest,
                      'elapsed_ns': result['elapsed_ns']}, sort_keys=True))
