#!/usr/bin/env python3
"""Short exact controls for public-panel evidence; no transactions or model adoption.

Only standard-library Fraction/integer arithmetic is used. This intentionally
fits public labels and must never be reported as independent model evaluation.
"""

from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import time


def exact_interpolator(x, labels):
    n = len(x)
    augmented = [[F(sum(a*b for a, b in zip(x[i], x[j]))) for j in range(n)]
                 + [F(labels[i] == c) for c in range(3)] for i in range(n)]
    for i in range(n):
        pivot = augmented[i][i]
        assert pivot, 'The pinned Gram matrix must have exact full row rank.'
        augmented[i] = [v/pivot for v in augmented[i]]
        for j in range(n):
            if j != i:
                multiplier = augmented[j][i]
                if multiplier:
                    augmented[j] = [v-multiplier*w
                                    for v, w in zip(augmented[j], augmented[i])]
    weights = [[sum(augmented[i][n+c]*x[i][j] for i in range(n))
                for j in range(257)] for c in range(3)]
    assert all(sum(weights[c][j]*row[j] for j in range(257)) == (label == c)
               for row, label in zip(x, labels) for c in range(3))
    return weights


def round_fraction(v):
    return (-1 if v < 0 else 1) * ((2*abs(v.numerator)+v.denominator)//(2*v.denominator))


def argmax(values):
    return max(range(len(values)), key=values.__getitem__)


def model_logits(coefficients, row):
    # Matches model_evidence_v3.rs::correct for ILM2 (all experts active).
    assert len(coefficients) == 5*3*257 and all(-32767 <= v <= 32767 for v in coefficients)
    def dot(offset):
        return sum(w*x for w, x in zip(coefficients[offset:offset+257], row))
    slot = argmax([dot(771+c*257) for c in range(3)])
    return [dot(c*257)+dot((2+slot)*771+c*257) for c in range(3)]


def base_model(weights):
    return [v for row in weights for v in row] + [0]*(4*3*257)


def features(content):
    counts = [0]*256
    used = 0
    for token in re.findall(rb'[A-Za-z_][A-Za-z_0-9]*', content):
        token = token.lower()
        if token.startswith(b'trnm') or token in (b'm00', b'm04', b'm10'):
            continue
        digest = hashlib.sha256(token).digest()
        counts[int.from_bytes(digest[:2], 'little') % 256] += 1 if digest[2] & 1 else -1
        used += 1
        if used == 1024:
            break
    return [max(-8, min(8, x)) for x in counts]+[8]


def main():
    started = time.perf_counter()
    output = Path(__file__).resolve().parent
    root = output.parents[1]
    policy_path = root/'config/pon/model-evidence-v3.json'
    raw = policy_path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == 'd665b9aa8f48e0ac90055868e5716ec133f2546497c6fbb4128d6934dfcb5eb0'
    policy = json.loads(raw)
    assert all(policy[k] is False for k in ('prospective_accepted', 'independent_accepted',
                                           'public_reward_eligible', 'production_activation'))
    tasks = policy['tasks']
    x, labels = [t['features'] for t in tasks], [t['label'] for t in tasks]
    rational = exact_interpolator(x, labels)
    trials = []
    for scale in (1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024):
        weights = [[round_fraction(v*scale) for v in row] for row in rational]
        model = base_model(weights)
        correct = sum(argmax(model_logits(model, row)) == label for row, label in zip(x, labels))
        trials.append({'scale': scale, 'correct': correct, 'maximum_coefficient': max(map(abs, model))})
    # Deliberate public-label selection, not an untouched holdout selection.
    chosen = next(t['scale'] for t in trials if t['correct'] == len(x))
    weights = [[round_fraction(v*chosen) for v in row] for row in rational]
    memorizer = base_model(weights)
    controls = []
    for control in policy['controls']:
        data = bytes.fromhex(control['coefficients_le_i16_hex'])
        coefficients = list(struct.unpack('<'+'h'*(len(data)//2), data))
        controls.append({'role': control['role'], 'correct': sum(
            argmax(model_logits(coefficients, row)) == label for row, label in zip(x, labels))})
    unused = [j for j in range(256) if all(row[j] == 0 for row in x)]
    for index in range(4096):
        token = f'cellprobe{index}'.encode()
        fresh = features(token)
        nonzero = [j for j in range(256) if fresh[j]]
        if len(nonzero) == 1 and nonzero[0] in unused:
            bucket = nonzero[0]
            break
    else:
        raise AssertionError('bounded probe search did not find an unused bucket')
    model_a, model_b = memorizer.copy(), memorizer.copy()
    model_a[bucket] = 512*fresh[bucket]
    model_b[257+bucket] = 512*fresh[bucket]
    assert all(model_logits(model_a, row) == model_logits(model_b, row) == model_logits(memorizer, row)
               for row in x)
    action_a, action_b = argmax(model_logits(model_a, fresh)), argmax(model_logits(model_b, fresh))
    assert action_a != action_b

    # Separate Hepta-sized affine control: one training input x=0, two action
    # logits plus value; lambda=1; candidate has first-action bias=1/2 only.
    # Its exact ridge residual is zero in two worlds with opposite fresh labels.
    q = 1 << 24
    s, t = [[0, 0], [0, q*q]], [[0, q*q], [0, 0], [0, 0]]
    w = [[0, q//2], [0, 0], [0, 0]]
    residual = [[sum(w[o][j]*s[j][i] for j in range(2)) + q*(q*w[o][i]-t[o][i])
                 for i in range(2)] for o in range(3)]
    assert residual == [[0, 0], [0, 0], [0, 0]]
    fresh_logits = [sum(a*b for a, b in zip(row, [q, q]))//q for row in w[:2]]
    predicted = argmax(fresh_logits)

    # Re-identifying one event can change empirical weight without adding
    # information. Both minimizers are exactly Q24 representable. The numerical
    # learner cannot determine whether identical payloads are independent events.
    multiplicity = []
    for copies in (1, 3):
        bias = F(copies, copies+1)
        bias_q24 = bias*q
        assert bias_q24.denominator == 1
        r = int(bias_q24)*copies*q*q + q*(q*int(bias_q24)-copies*q*q)
        assert r == 0
        row_ids = [hashlib.sha256(f'asserted-event-{i}'.encode()).hexdigest()
                   for i in range(copies)]
        assert len(set(row_ids)) == copies
        multiplicity.append({'asserted_distinct_row_ids': row_ids,
                             'identical_payload_copies': copies,
                             'exact_optimal_bias': str(bias),
                             'bias_q24': int(bias_q24), 'exact_residual': r,
                             'empirical_mean_squared_error': str((1-bias)**2),
                             'sum_ridge_objective': str(copies*(1-bias)**2+bias**2)})

    # Exact finite multiple-selection control. These are independent random
    # binary predictions on ONE fixed panel, not K fresh independent panels.
    n, threshold = 25, 19
    single_tail = F(sum(math.comb(n, j) for j in range(threshold, n+1)), 2**n)
    selection_risk = [{'candidate_count': k, 'probability_descriptive_float': float(1-(1-single_tail)**k)}
                      for k in (1, 16, 256)]
    assert selection_risk[0]['probability_descriptive_float'] < selection_risk[1]['probability_descriptive_float']

    paths = [
        'config/pon/model-evidence-v3.json',
        'trillionnium/crates/trnm-mvcc-fee/src/model_evidence_v3.rs',
        'trillionnium/crates/trnm-mvcc-fee/src/model_task_windows_v1.rs',
        'trillionnium/crates/trnm-mvcc-fee/src/integer_factor_candidate_v2.rs',
        'trillionnium/crates/trnm-mvcc-fee/src/model_composition_v6.rs',
        'trillionnium/crates/trnm-mvcc-fee/src/model_source_composition_v6.rs',
        'trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs',
        'trillionnium/crates/trnm-service-settlement/src/native_budget/evidence.rs',
        'trillionnium/crates/trnm-service-settlement/src/native_budget/task_operation_v2.rs',
        'trillionnium/crates/trnm-pon-node/tests/native_task_operation_v2/circuit_evaluation.rs',
        'scripts/cell_learning_business_economics.py',
        'scripts/dev_intake_evaluation.py',
        'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md',
    ]
    report = {
        'schema': 'research-public-panel-trust-boundary-negative-control-v1',
        'chain_source_commit': '98a5b3d09ce9c55619c05ae6e72670803c33e16e',
        'scope': 'fixed-public-panel-and-exact-counterexamples-only',
        'authority': 'DENY_ALL', 'native_execution_claimed': False,
        'transactions_submitted': 0, 'reward_or_bonus_authorized': False,
        'public_panel': {'rows': len(x), 'features': 257, 'exact_row_rank': len(x),
                         'label_counts': [labels.count(i) for i in range(3)],
                         'scale_trials': trials, 'chosen_public_scale': chosen, 'controls': controls},
        'indistinguishable_public_models': {
            'unused_feature_columns': len(unused), 'public_logits_identical': True,
            'public_correct_each': len(x), 'new_input_ascii': token.decode(), 'bucket': bucket,
            'new_input_sparse_features': [[i, v] for i, v in enumerate(fresh) if v],
            'new_logits_a': model_logits(model_a, fresh), 'new_logits_b': model_logits(model_b, fresh),
            'new_actions': [action_a, action_b],
            'ridge_optimality_for_these_two_models_claimed': False,
            'coefficient_arrays_sha256': [hashlib.sha256(struct.pack('<'+'h'*len(m), *m)).hexdigest()
                                          for m in (model_a, model_b)]},
        'zero_ridge_gap_does_not_identify_future_truth': {
            'training_rows': 1, 'non_bias_features': 1, 'trained_outputs': 3,
            'ridge_q24': q, 'exact_residual': residual, 'exact_affine_gap': 0,
            'fresh_input_q24': [q], 'fresh_prediction': predicted,
            'world_a_fresh_true_action': predicted, 'world_b_fresh_true_action': 1-predicted,
            'training_and_certificate_identical_in_both_worlds': True},
        'reidentified_event_weight_control': {
            'same_feature_and_target_payload': True, 'ridge_lambda': '1',
            'cases': multiplicity, 'independent_events_established': False,
            'native_sample_admission_executed': False,
            'actual_reward_or_double_payment_claimed': False},
        'fixed_panel_repeated_selection': {
            'rows': n, 'correct_threshold': threshold, 'null_fresh_accuracy': '1/2',
            'single_trial_tail_exact': str(single_tail), 'trials': selection_risk,
            'scope': 'A separate binary null control, not calibration of the three-class Chain dataset.',
            'unbounded_online_claim': False},
        'observed_policy_flags': {k: policy[k] for k in ('prospective_accepted', 'independent_accepted',
                                                       'public_reward_eligible', 'production_activation')},
        'source_sha256': {path: hashlib.sha256((root/path).read_bytes()).hexdigest() for path in paths},
        'elapsed_seconds': time.perf_counter()-started,
    }
    (output/'RESULT.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
