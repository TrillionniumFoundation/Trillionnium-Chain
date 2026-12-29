#!/usr/bin/env python3
"""Negative controls for process scope; synthetic numbers are not service evidence."""
import copy
import unittest
from from_zero_phase_cost import BOUNDARIES, compact_process_cost_diagnostic, read_phase_process_cost


def sample():
    cpu = [100, 120, 400, 450]
    wall = [0, 50, 4_000_000_050, 4_000_000_100]
    samples = [dict(boundary=name, elapsed_ns=wall[i], process_cpu_counter_ns=cpu[i])
               for i, name in enumerate(BOUNDARIES)]
    def interval(a, b):
        return dict(from_=BOUNDARIES[a], to=BOUNDARIES[b], wall_ns=wall[b] - wall[a],
                    process_cpu_ns=cpu[b] - cpu[a], cpu_state='observed')
    def fixed(a, b):
        row = interval(a, b)
        row['from'] = row.pop('from_')
        return row
    return dict(schema='public-v3-confirmation-phase-process-cost-v1',
                cpu_clock='CLOCK_PROCESS_CPUTIME_ID', process_id=1,
                samples=samples, intervals=[fixed(i, i + 1) for i in range(3)],
                whole_phase=fixed(0, 3),
                retained_files_before=dict(state='absent', regular_files=0, logical_file_bytes=0, error=None),
                retained_files_after=dict(state='observed', regular_files=2, logical_file_bytes=90, error=None),
                physical_network_bytes=None, energy_joules=None, business_acceptance_authority=False)


class PhaseProcessCostTests(unittest.TestCase):
    def test_complete_envelope_does_not_become_window_cost_or_success(self):
        result = read_phase_process_cost(sample())
        self.assertEqual(result['whole_phase']['process_cpu_ns'], 350)
        self.assertEqual(result['retained_logical_file_growth_bytes'], 90)
        self.assertIsNone(result['exact_original_window_cpu_ns'])
        self.assertIsNone(result['physical_disk_io_bytes'])
        self.assertFalse(result['business_acceptance_authority'])

    def test_missing_endpoint_retains_other_intervals_and_unknown_whole(self):
        raw = sample()
        raw['samples'][0]['process_cpu_counter_ns'] = None
        for row in (raw['intervals'][0], raw['whole_phase']):
            row.update(process_cpu_ns=None, cpu_state='clock_unavailable')
        result = read_phase_process_cost(raw)
        self.assertIsNone(result['whole_phase']['process_cpu_ns'])
        self.assertEqual(result['intervals'][1]['process_cpu_ns'], 280)

    def test_reversed_counter_never_becomes_zero(self):
        raw = sample()
        raw['samples'][1]['process_cpu_counter_ns'] = 90
        raw['intervals'][0].update(process_cpu_ns=None, cpu_state='counter_rewind')
        raw['intervals'][1]['process_cpu_ns'] = 310
        self.assertIsNone(read_phase_process_cost(raw)['intervals'][0]['process_cpu_ns'])
        raw['intervals'][0]['process_cpu_ns'] = 0
        with self.assertRaisesRegex(ValueError, 'PHASE_COST_CPU_DELTA'):
            read_phase_process_cost(raw)

    def test_forged_totals_boolean_cpu_boundaries_and_authority_rejected(self):
        original = sample()
        mutations = (
            lambda r: r['whole_phase'].update(process_cpu_ns=351),
            lambda r: r['whole_phase'].update(process_cpu_ns=True),
            lambda r: r['samples'][1].update(boundary='after_join'),
            lambda r: r['samples'][1].update(elapsed_ns=-1),
            lambda r: r.update(business_acceptance_authority=True),
            lambda r: r.update(physical_network_bytes=0),
        )
        for mutation in mutations:
            with self.subTest(mutation=mutation):
                raw = copy.deepcopy(original)
                mutation(raw)
                with self.assertRaises(ValueError):
                    read_phase_process_cost(raw)

    def test_disk_error_is_unknown_not_a_partial_or_zero_total(self):
        raw = sample()
        raw['retained_files_after'].update(state='unavailable', regular_files=None,
                                           logical_file_bytes=None, error='non_regular_entry')
        self.assertIsNone(read_phase_process_cost(raw)['retained_logical_file_growth_bytes'])
        raw['retained_files_after']['logical_file_bytes'] = 0
        with self.assertRaisesRegex(ValueError, 'PHASE_COST_UNKNOWN_DISK'):
            read_phase_process_cost(raw)

    def test_signed_disk_growth_keeps_deletions(self):
        raw = sample()
        raw['retained_files_before'].update(state='observed', regular_files=3, logical_file_bytes=100)
        self.assertEqual(read_phase_process_cost(raw)['retained_logical_file_growth_bytes'], -10)


def original_diagnostic():
    """Synthetic readback shape only; no native campaign or performance claim."""
    phases = []
    for index, mode in enumerate(('attack-free-baseline', 'from-zero-pressure')):
        phases.append({
            'mode': mode, 'window_ns': 4_000_000_000,
            'business': {'required_signed_transactions': 1,
                         'reported_independently_confirmed_in_window': 1 - index,
                         'unconfirmed': index, 'unknown': 0,
                         'observed_success_latency_ns': 3_200_000_000 if index == 0 else None,
                         'reported_finite_business_target_met': index == 0},
            'verification_errors': [] if index == 0 else ['PUBLIC_REQUEST_DEADLINE'],
            'signed_submit_ack': {'attempts': 7, 'successful_in_original_window': 7,
                                  'failed_or_late': 0},
            'history_response': {'attempts': 2, 'successful_in_original_window': 2,
                                 'failed_or_late': 0},
            'independent_page_replay': {
                'attempts': 2, 'accepted_in_original_window': 2 - index, 'failed_or_late': index,
                'last_bound_timing': {'status': 'bound', 'history_call_index': 1,
                                     'replay_accepted': index == 0,
                                     'replay_error': None if index == 0 else 'PUBLIC_REQUEST_DEADLINE',
                                     'intervals': {'replay_wall_ns': 200_000_000,
                                                   'window_remaining_at_replay_start_ns': 120_000_000,
                                                   'replay_end_over_original_window_ns': 80_000_000}}},
        })
    return {'schema': 'trnm-original-confirmation-process-cost-diagnostic-v1',
            'state': 'observed', 'error': None, 'original_native_passed': False,
            'original_native_failures': ['CONFIRMATION_TARGET'],
            'original_native_child_exit': 1, 'original_controller_exit': 1,
            'expected_source': 'a' * 40, 'source': {'commit': 'a' * 40, 'tree': 'b' * 40},
            'report_sha256': 'c' * 64,
            'original_observation': {'schema': 'trnm-original-confirmation-observation-v2',
                                     'sha256': 'c' * 64, 'original_gate_validated': False,
                                     'original_gate_validation_error': 'CONFIRMATION_TARGET',
                                     'phases': phases}}


class CompactDiagnosticTests(unittest.TestCase):
    def test_failed_business_keeps_ack_and_replay_denominators_and_original_exit(self):
        raw = original_diagnostic()
        before = copy.deepcopy(raw)
        result = compact_process_cost_diagnostic(raw)
        failed = result['phases'][1]
        self.assertEqual((failed['confirmed_in_window'], failed['required_signed_transactions']), (0, 1))
        self.assertEqual(failed['signed_submit_ack']['successful_in_original_window'], 7)
        self.assertEqual(failed['independent_page_replay']['failed_or_late'], 1)
        self.assertEqual(failed['last_replay']['replay_error'], 'PUBLIC_REQUEST_DEADLINE')
        self.assertEqual(result['original_native_failures']['values'], ['CONFIRMATION_TARGET'])
        self.assertEqual(result['original_native_child_exit'], 1)
        self.assertIs(result['original_native_passed'], False)
        self.assertIs(result['original_gate_validated'], False)
        self.assertIs(result['business_acceptance_authority'], False)
        self.assertEqual(raw, before)

    def test_disabled_passing_readback_preserves_actual_business_success(self):
        raw = original_diagnostic()
        raw.update(state='disabled_observed', original_native_passed=True,
                   original_native_failures=[], original_native_child_exit=0, original_controller_exit=0)
        observation = raw['original_observation']
        observation.update(original_gate_validated=True, original_gate_validation_error=None)
        observation['phases'][1] = copy.deepcopy(observation['phases'][0])
        observation['phases'][1]['mode'] = 'from-zero-pressure'
        result = compact_process_cost_diagnostic(raw)
        self.assertTrue(result['original_native_passed'])
        self.assertEqual([row['confirmed_in_window'] for row in result['phases']], [1, 1])
        self.assertFalse(result['business_acceptance_authority'])

    def test_unavailable_readback_does_not_promote_partial_observation(self):
        raw = original_diagnostic()
        raw.update(state='unavailable', error='PROCESS_COST_SOURCE_BINDING')
        result = compact_process_cost_diagnostic(raw)
        self.assertEqual(result['phases'], [])
        self.assertIsNone(result['report_sha256'])
        self.assertIsNone(result['original_gate_validated'])
        self.assertEqual(result['error'], 'PROCESS_COST_SOURCE_BINDING')
        self.assertFalse(result['original_native_passed'])

    def test_unknown_confirmation_is_not_failed_zero_or_success(self):
        raw = original_diagnostic()
        raw['original_observation']['phases'][1]['business'].update(
            reported_independently_confirmed_in_window=None, unconfirmed=None, unknown=1)
        row = compact_process_cost_diagnostic(raw)['phases'][1]
        self.assertIsNone(row['confirmed_in_window'])
        self.assertIsNone(row['unconfirmed'])
        self.assertEqual(row['unknown'], 1)
        self.assertIsNone(row['observed_success_latency_ns'])

    def test_changed_identity_window_and_denominator_are_not_logged_as_bound(self):
        mutations = (
            lambda r: r.update(expected_source='d' * 40),
            lambda r: r['original_observation'].update(sha256='d' * 64),
            lambda r: r['original_observation']['phases'][1].update(window_ns=5_000_000_000),
            lambda r: r['original_observation']['phases'][1]['business'].update(unknown=True),
            lambda r: r['original_observation']['phases'][1]['business'].update(required_signed_transactions=0),
            lambda r: r['original_observation']['phases'][1]['business'].update(unconfirmed=0),
            lambda r: r['original_observation']['phases'][1]['signed_submit_ack'].update(attempts=6),
            lambda r: r['original_observation']['phases'][1]['business'].update(observed_success_latency_ns=1),
        )
        for mutation in mutations:
            with self.subTest(mutation=mutation):
                raw = original_diagnostic()
                mutation(raw)
                with self.assertRaises(ValueError):
                    compact_process_cost_diagnostic(raw)

    def test_bounded_log_retains_error_counts_and_never_rewrites_original(self):
        raw = original_diagnostic()
        raw['original_native_failures'] = ['X' * 300 for _ in range(12)]
        before = copy.deepcopy(raw)
        errors = compact_process_cost_diagnostic(raw)['original_native_failures']
        self.assertEqual((errors['total'], errors['omitted'], errors['shortened']), (12, 4, 8))
        self.assertEqual([len(value) for value in errors['values']], [256] * 8)
        self.assertEqual(raw, before)


if __name__ == '__main__':
    unittest.main()
