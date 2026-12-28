#!/usr/bin/env python3
"""V3 reader refusal controls. Synthetic transcripts are never native evidence."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
import run_pon_budget_controls as historical
import run_pon_budget_counterfactuals_v3 as current
from test_pon_budget_controls import history, panic, pool_panic, pool_scan_panic, process, transcript


def counterfactual_history(name):
    # Explicitly synthetic reader fixture with a committed first packet. These
    # bytes exercise parser refusals and do not attest any native computation.
    row = history(name, 'fixed')
    row['refill_resource_checks'] = 0
    row['first_refill_credited_ns'] = None
    code = 'PUBLIC_MUTATION_CPU_BUDGET'
    dirty = row['before_epoch_close']['flow']['stored_credit_ns'] < 0
    outer = 'PUBLIC_MUTATION_CPU_UNAVAILABLE' if dirty else code
    row['outcome'] = {'Err': outer}
    observed = row['history']
    for phase in observed['packets'][0]['phases']:
        if phase['phase'] in ('submit_result', 'history_import'):
            phase.update(started=True, completed=True, accepted=False, error_code=code)
    for phase in observed['packets'][1]['phases']:
        phase.update(started=False, completed=False, accepted=None, error_code=None)
    for phase in observed['phases']:
        if phase['phase'] == 'history_import':
            phase.update(started=True, completed=True, accepted=False, error_code=outer)
    return row


def counterfactual_panic(name):
    return (f"thread '{name}' panicked at crates/trnm-pon-node/src/ingress/"
            'history_import_detached_budget_tests.rs:259:9:\n'
            'complete native continuation missed its original refill control: '
            'Err(PUBLIC_MUTATION_CPU_BUDGET)\n')


def changed(row, path, value):
    result = copy.deepcopy(row)
    owner = result
    for key in path[:-1]:
        owner = owner[key]
    owner[path[-1]] = value
    return result


class CurrentCounterfactualTests(unittest.TestCase):
    def check_history(self, name, row, status=None, stderr=None):
        return current.validate_control(name, 'budget-counterfactual-v3',
            process(True) if status is None else status, transcript(name, True, row),
            counterfactual_panic(name) if stderr is None else stderr)

    def test_current_pins_cannot_borrow_historical_or_other_group_identity(self):
        driver = 'a' * 40
        for mode, (subject, _) in current.BEFORE_SOURCES.items():
            current.validate_source_pair(mode, driver, subject)
            for wrong in (driver, *[v[0] for v in historical.BEFORE_SOURCES.values()],
                          *[v[0] for k, v in current.BEFORE_SOURCES.items() if k != mode]):
                with self.subTest(mode=mode, wrong=wrong), self.assertRaises(ValueError):
                    current.validate_source_pair(mode, driver, wrong)
            with self.assertRaises(ValueError):
                historical.validate_source_pair(mode, driver, subject)
        for mode in historical.BEFORE_SOURCES:
            with self.assertRaises(ValueError):
                current.controls_for_mode(mode)
        for values in (('fixed', 'main', 'main'), ('fixed', driver, 'b' * 40)):
            with self.assertRaises(ValueError):
                current.validate_source_pair(*values)

    def test_counterfactual_and_historical_subjects_cannot_be_fixed_driver(self):
        for subject, _ in (*current.BEFORE_SOURCES.values(), *historical.BEFORE_SOURCES.values()):
            with self.subTest(subject=subject), self.assertRaises(ValueError):
                current.validate_source_pair('fixed', subject, subject)
        with self.assertRaises(ValueError):
            current.validate_source_pair('fixed', current.HISTORICAL_COMPARISON_DRIVER_SHA,
                                          current.HISTORICAL_COMPARISON_DRIVER_SHA)
        current.validate_source_pair('fixed', 'a' * 40, 'a' * 40)

    def test_original_rosters_build_profiles_and_shared_inputs_are_retained(self):
        for new, old in [('budget-counterfactual-v3', 'budget-before-v2'),
                         ('pool-counterfactual-v3', 'pool-before-v2'),
                         ('pool-scan-counterfactual-v3', 'pool-scan-before'),
                         ('fixed', 'fixed')]:
            self.assertEqual(current.controls_for_mode(new), historical.controls_for_mode(old))
            self.assertEqual(current.same_input_groups(new), historical.same_input_groups(old))
            self.assertEqual(current.build_command(new), historical.build_command(old))
        self.assertEqual(len(current.controls_for_mode('fixed')), 21)
        self.assertEqual(len(current.POOL_INTEGRATION), 10)

    def test_current_history_requires_real_native_commit_before_refusal(self):
        for name in current.HISTORY:
            row = counterfactual_history(name)
            self.assertEqual(self.check_history(name, row)['history'], row)
            for index in (0, 1, 2, 4):
                for key, value in [('started', False), ('completed', False), ('accepted', False)]:
                    bad = changed(row, ('history', 'packets', 0, 'phases', index, key), value)
                    with self.subTest(name=name, index=index, key=key), self.assertRaises(ValueError):
                        self.check_history(name, bad)

    def test_versions_modes_and_qualification_cannot_transfer(self):
        for name in current.HISTORY:
            row = counterfactual_history(name)
            for path, value in [(('schema',), 'history-detached-original-refill-control-v2'),
                                (('qualification',), 'BeforeNativeCompletion'),
                                (('mode',), 'Unassigned'),
                                (('native_campaign_executed',), True)]:
                with self.subTest(name=name, path=path), self.assertRaises(ValueError):
                    self.check_history(name, changed(row, path, value))
            with self.assertRaises(ValueError):
                self.check_history(name, history(name, 'budget-before-v2'))
            with self.assertRaises(ValueError):
                self.check_history(name, history(name, 'fixed'))
            with self.assertRaises(ValueError):
                historical.validate_case(name, 'budget-before-v2', process(True),
                                           transcript(name, True, row), panic(name))

    def test_real_replay_and_exact_original_budget_are_required(self):
        name = next(iter(current.HISTORY))
        row = counterfactual_history(name)
        values = [(('replay', 'completed_native_replays'), 0),
                  (('replay', 'completed_native_replays'), True),
                  (('replay', 'actual_thread_cpu_ns'), 0),
                  (('replay', 'projected_paid_credit_ns'), 65_000_000),
                  (('before_epoch_close', 'cpu', 'burst_ns'), 3_000_000_000),
                  (('before_epoch_close', 'cpu', 'refill_ns_per_second'), 500_000_000),
                  (('before_epoch_close', 'cpu', 'start_reserve_ns'), 200_000_000),
                  (('before_epoch_close', 'cpu', 'worker_limit'), 4),
                  (('before_epoch_close', 'cpu', 'in_flight'), 1),
                  (('before_epoch_close', 'flow', 'initial_credit_ns'), 1),
                  (('before_epoch_close', 'flow', 'booked_reservation_ns'), 1),
                  (('before_epoch_close', 'flow', 'live_owners'), 1),
                  (('before_epoch_close', 'flow', 'paid_cpu_debit_ns'), 1),
                  (('before_epoch_close', 'flow', 'balance_identity_verified'), False)]
        for path, value in values:
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.check_history(name, changed(row, path, value))

    def test_actual_two_packet_identity_and_complete_unstarted_successor_are_required(self):
        name = next(iter(current.HISTORY))
        row = counterfactual_history(name)
        values = [(('history', 'packets'), row['history']['packets'][:1]),
                  (('history', 'packets', 1, 'packet_id'), [17] * 32),
                  (('history', 'packets', 1, 'packet_id'), [True] * 32),
                  (('history', 'packets', 1, 'packet_index'), 0),
                  (('history', 'packets', 0, 'packet_index'), False),
                  (('history', 'tip'), [17] * 32),
                  (('history', 'supplied_packets'), True),
                  (('history', 'observation_has_consensus_authority'), True),
                  (('history', 'measurement_failures'), 1),
                  (('history', 'packets', 1, 'phases'), []),
                  (('history', 'packets', 1, 'phases'), row['history']['packets'][1]['phases'][:-1])]
        for index in range(len(row['history']['packets'][1]['phases'])):
            for key, value in [('started', True), ('completed', True), ('accepted', True)]:
                values.append((('history', 'packets', 1, 'phases', index, key), value))
        for path, value in values:
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.check_history(name, changed(row, path, value))

    def test_no_refill_and_actual_budget_error_are_both_required(self):
        name = next(iter(current.HISTORY))
        row = counterfactual_history(name)
        for path, value in [(('refill_resource_checks',), 1), (('refill_resource_checks',), False),
                            (('first_refill_credited_ns',), 0),
                            (('history', 'packets', 0, 'phases', 3, 'error_code'), 'PUBLIC_REQUEST_CANCELLED'),
                            (('history', 'packets', 0, 'phases', 5, 'error_code'), 'PUBLIC_REQUEST_DEADLINE')]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.check_history(name, changed(row, path, value))

    def test_original_epoch_fence_and_settlement_are_not_bypassed(self):
        name = next(name for name, mode in current.HISTORY.items() if mode == 'Cancel')
        row = counterfactual_history(name)
        for path, value in [(('epoch_marker',), None), (('flow',), row['before_epoch_close']['flow']),
                            (('after_epoch_close_cpu', 'accounting_unavailable'), False),
                            (('after_epoch_close_cpu', 'stored_credit_ns'), 0),
                            (('history', 'phases', 0, 'accepted'), False),
                            (('history', 'phases', 1, 'accepted'), True),
                            (('outcome',), {'Err': 'PUBLIC_MUTATION_CPU_BUDGET'})]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.check_history(name, changed(row, path, value))

    def test_missing_refill_field_duplicate_records_and_nonfinite_cpu_are_refused(self):
        name = next(iter(current.HISTORY))
        row = counterfactual_history(name)
        missing = copy.deepcopy(row)
        del missing['first_refill_credited_ns']
        with self.assertRaises(ValueError):
            self.check_history(name, missing)
        raw = transcript(name, True, row)
        with self.assertRaises(ValueError):
            current.history_counterfactual_evidence(raw + raw, name)
        with self.assertRaises(ValueError):
            self.check_history(name, changed(row, ('replay', 'actual_thread_cpu_ns'), float('inf')))

    def test_only_actual_named_259_panic_can_establish_current_refusal(self):
        name = next(iter(current.HISTORY))
        row = counterfactual_history(name)
        exact = counterfactual_panic(name)
        for stderr in ('', panic(name), exact + exact, exact.replace(':259:', ':221:'),
                       exact.replace('history_import_detached_budget_tests.rs', 'unrelated.rs'),
                       exact.replace(name, 'wrong::test'), exact.replace('complete native continuation', 'fixture')):
            with self.subTest(stderr=stderr), self.assertRaises(ValueError):
                self.check_history(name, row, stderr=stderr)
        for status in (process(), dict(process(True), exit_code=-9),
                       dict(process(True), started=False), dict(process(True), failure='spawn failed'),
                       dict(process(True), cleanup_errors=['changed binary'])):
            with self.subTest(status=status), self.assertRaises(ValueError):
                self.check_history(name, row, status=status)

    def test_shared_pool_and_scan_criteria_are_unmodified(self):
        for name in historical.POOL_CONTROLS:
            failed = name in historical.POOL_FAILURES
            args = (process(failed), transcript(name, failed), pool_panic(name) if failed else '')
            self.assertEqual(current.validate_control(name, 'pool-counterfactual-v3', *args),
                             historical.validate_pool_case(name, 'pool-before-v2', *args))
        for name in historical.POOL_SCAN_CONTROLS:
            args = (process(True), transcript(name, True), pool_scan_panic(name))
            self.assertEqual(current.validate_control(name, 'pool-scan-counterfactual-v3', *args),
                             historical.validate_pool_scan_case(name, 'pool-scan-before', *args))
            with self.assertRaises(ValueError):
                current.validate_control(name, 'pool-scan-counterfactual-v3',
                    *args[:2], args[2].replace('left: 6', 'left: 2'))

    def test_preparation_and_current_fixed_success_criteria_are_unmodified(self):
        for name in historical.MINING_FAILURES:
            args = (process(True), transcript(name, True), panic(name))
            self.assertEqual(current.validate_control(name, 'budget-counterfactual-v3', *args),
                             historical.validate_case(name, 'budget-before-v2', *args))
        for name in historical.controls_for_mode('fixed'):
            observation = history(name, 'fixed') if name in historical.HISTORY else None
            args = (process(), transcript(name, observation=observation), '')
            self.assertEqual(current.validate_control(name, 'fixed', *args),
                             historical.validate_control(name, 'fixed', *args))

    def test_workflows_separate_event_identity_from_historical_driver_and_keep_both_generations(self):
        old = (current.ROOT / '.github/workflows/pon-budget-controls.yml').read_text()
        new = (current.ROOT / '.github/workflows/pon-budget-counterfactuals-v3.yml').read_text()
        self.assertIn('source: [budget-before-v2, pool-before-v2, pool-scan-before, fixed]', old)
        self.assertIn(current.HISTORICAL_COMPARISON_DRIVER_SHA, old)
        self.assertIn("matrix.source == 'fixed' && (github.event.pull_request.head.sha || github.sha)", old)
        self.assertIn('source: [budget-counterfactual-v3, pool-counterfactual-v3, pool-scan-counterfactual-v3]', new)
        self.assertIn('DRIVER_SHA: ${{ github.event.pull_request.head.sha || github.sha }}', new)
        for sha, _ in historical.BEFORE_SOURCES.values():
            self.assertIn(sha, old)
        for sha, _ in current.BEFORE_SOURCES.values():
            self.assertIn(sha, new)
        for text in (old, new):
            for expected in ('EVENT_HEAD_SHA: ${{ github.event.pull_request.head.sha || github.sha }}',
                             '"$EVENT_HEAD_SHA" "$GITHUB_SHA" "$DRIVER_SHA" "$SUBJECT_SHA"',
                             'cp "$GITHUB_EVENT_PATH" "$out/github-event.json"',
                             'path: driver', 'path: subject', 'fetch-depth: 0',
                             'persist-credentials: false', 'fail-fast: false',
                             'cancel-in-progress: false', 'CARGO_BUILD_JOBS: "1"',
                             'rustup toolchain install 1.95.0', 'if: always()',
                             '--driver-sha "$DRIVER_SHA" --source-sha "$SUBJECT_SHA"'):
                self.assertIn(expected, text)
            self.assertNotIn('continue-on-error:', text)
            self.assertNotIn('GITHUB_SHA=', text)


if __name__ == '__main__':
    unittest.main(verbosity=2)
