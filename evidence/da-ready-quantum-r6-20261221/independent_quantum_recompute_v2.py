"""Recompute the complete preregistered ABBA evidence without native execution."""
import hashlib
import json
import math
import statistics
import subprocess
import sys
from pathlib import Path

root, manifest_path, output, original_checker = map(Path, sys.argv[1:5])
output.mkdir(exist_ok=True)
prereg = json.loads((root / 'preregistration.json').read_text())
manifest = json.loads(manifest_path.read_text())
source = {row['path']: row['sha256'] for row in manifest['records']}
prefix = 'trillionnium/crates/trnm-data-availability/'
checks, failures = 0, []


def check(value, label, cohort=None):
    global checks
    checks += 1
    if not value:
        failures.append({'cohort': cohort, 'check': label})
    return bool(value)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def valid_int(value):
    return type(value) is int and value >= 0


check(prereg['order'] == ['A1', 'B1', 'B2', 'A2'], 'fixed ABBA order')
check(prereg['fixed_service_quantum_choices'] == [1,64] and prereg['quantum_selection_or_repeated_tuning_permitted'] is False, 'fixed Q1/Q64 without tuning')
check(prereg['service_diagnostics_in_both_arms'] is True, 'same new counting entry in both arms')
check(prereg['input_service_checker_sha256'] == digest(Path(__file__)), 'preregistered service checker identity')
check(prereg['planned_full_matrix_observations'] == 144, 'full denominator 144')
check(prereg['phase_instrumentation_in_ABBA'] is False, 'unobserved phase bank in timing comparison')
check(prereg['source_manifest_sha256'] == digest(manifest_path), 'exact frozen manifest identity')
check(prereg['input_original_checker_sha256'] == digest(original_checker), 'unchanged original continuity checker')
check(prereg['filesystem']['mount']['filesystem_type'] == 'ext4', 'registered ext4')
by_cohort, cohort_results = {}, []
all_batch_rows = []
all_service_rows = []
reference_registrations = {}
original_check_count = 0
expected = {(p, m, arm, repeat) for p in [8388608, 33554432]
            for m in ['window_w64', 'parallel_1_w64', 'parallel_2_w64']
            for arm in [False, True] for repeat in range(3)}

for invocation in prereg['invocations']:
    label, arm = invocation['id'], invocation['arm']
    quantum = 1 if arm == 'A' else 64
    check(invocation['quantum'] == quantum and invocation['argv'][1:] == ['--matched-io-v2', '--ready-quantum-v1', str(quantum)], 'exact fixed quantum invocation', label)
    raw = root / label / 'native.stdout'
    original_output = output / (label + '-original.json')
    command = subprocess.run([sys.executable, str(original_checker), str(raw), str(original_output)],
                             capture_output=True, timeout=30)
    (output / (label + '-original.stdout')).write_bytes(command.stdout)
    (output / (label + '-original.stderr')).write_bytes(command.stderr)
    original = json.loads(original_output.read_text()) if original_output.exists() else None
    check(command.returncode == 0 and original is not None, 'original raw owner/arithmetic verification', label)
    if original:
        original_check_count += original['arithmetic_and_continuity_checks']
    native = json.loads((root / label / 'summary.json').read_text())
    check(native['native_exit_code'] == 0 and native['timed_out'] is False, 'native success without timeout', label)
    check(native['raw_stdout_sha256'] == digest(raw), 'native raw identity', label)
    check(native['raw_stderr_sha256'] == digest(root / label / 'native.stderr'), 'stderr identity', label)
    rows, parsing_errors = [], []
    for number, line in enumerate(raw.read_text().splitlines(), 1):
        if line.strip():
            try:
                rows.append(json.loads(line))
            except ValueError as error:
                parsing_errors.append({'line': number, 'error': str(error)})
    check(not parsing_errors, 'all raw lines parse', label)
    check(len(rows) == 42, 'all 42 native rows', label)
    registrations = [row for row in rows if row.get('event') == 'preregistered_limits']
    observations = [row for row in rows if row.get('event') == 'observation']
    finals = [row for row in rows if row.get('event') == 'source_final']
    check(len(registrations) == 2 and len(finals) == 4, 'all registrations and final source-owner pairs', label)
    values = [row['observation'] for row in observations]
    keys = [(o['payload_bytes'], o['mode'], o['source_budget_on'], o['repeat']) for o in values]
    check(len(keys) == 36 and len(set(keys)) == 36 and set(keys) == expected, 'complete distinct 36-case set', label)
    by_cohort[label] = {key: value for key, value in zip(keys, values)}
    wanted_schema = 'trnm-bep52-ready-quantum-throughput-owned-v1'
    for row in rows:
        check(row.get('schema') == wanted_schema, 'explicit cohort schema', label)
    for registration in registrations:
        check('selected_condition' not in registration, 'no selected subset substituted', label)
        check('normal_phase' not in registration, 'legacy nine-part collection excluded', label)
        payload = registration['payload_bytes']
        comparable = {field: registration[field] for field in [
            'payload_sha256', 'manifest_id', 'mapping_id', 'release_plan_commitment',
            'tensor_contract', 'per_peer_limits', 'aggregate_limits_per_arm',
            'original_deadline_after_experiment_start_ns', 'request_timeout_ns',
            'repetitions_per_arm_mode', 'modes', 'source_work_arms', 'source_sha256',
        ]}
        if label == 'A1':
            reference_registrations[payload] = comparable
        else:
            check(comparable == reference_registrations.get(payload),
                  'identical fixture, numeric policies, source bytes and schedule across A/B', label)
        for field, rel in [('observer', 'examples/parallel_throughput_observer.rs'),
                           ('fixture', 'examples/parallel_throughput_observer/fixture.rs'),
                           ('sources', 'examples/parallel_throughput_observer/sources.rs'),
                           ('selection', 'examples/parallel_throughput_observer/selection.rs')]:
            check(registration['source_sha256'][field] == source[prefix + rel], 'embedded frozen source ' + field, label)
        p = registration.get('ready_batch', {})
        check(p.get('per_chunk_nine_part_diagnostics') is False, 'batch not presented as per-chunk diagnostics', label)
        check(p.get('original_numeric_caps_and_deadlines_unchanged') is True, 'unchanged numeric policy marker', label)
        service = registration.get('service_quantum', {})
        check(service.get('schema') == 'trnm-bep52-ready-quantum-selection-v1', 'separate service selection namespace', label)
        check(service.get('maximum_steps_per_peer_round') == quantum, 'registered fixed call quantum', label)
        check(service.get('fixed_choices') == [1,64], 'no parameter sweep', label)
        check(service.get('original_numeric_caps_and_deadlines_unchanged') is True and service.get('original_owner_lifetimes_unchanged') is True, 'unchanged service limits and owner markers', label)
    batch_totals = {'published_chunks': 0, 'successful_batches': 0, 'saved_chunk_transactions': 0,
                    'observations_with_multiple_chunk_batch': 0, 'parallel_observations': 0}
    service_totals = {'step_calls': 0, 'peer_service_rounds': 0, 'largest_peer_service_calls': 0, 'parallel_observations': 0}
    for row in observations:
        o = row['observation']
        check(row['proxy_one_way_delay_ns'] == 10_000_000, 'original 10 ms delay', label)
        check(o.get('status') == 'PASS_LOCAL_OBSERVATION', 'no failed observation discarded', label)
        check('normal_phase' not in o, 'no instrumented phase values substituted for default timing', label)
        peers = 2 if o['mode'] == 'parallel_2_w64' else 1
        check(o.get('original_payload_staging_bound_or_observed_peak', 2**64) <= peers * 4_194_304,
              'original payload staging ceiling', label)
        applicable = o['mode'].startswith('parallel_')
        check(o.get('ready_batch_applicable') is applicable, 'explicit per-mode applicability', label)
        check(o.get('service_quantum_applicable') is applicable, 'explicit service per-mode applicability', label)
        report = o.get('ready_batch_publication')
        if not applicable:
            check(report is None, 'unchanged window mode has no invented batch count', label)
            check(o.get('service_quantum') is None, 'unchanged window mode has no invented step count', label)
            continue
        if not check(isinstance(report, dict), 'successful parallel row contains batch report', label):
            continue
        n, k, largest = report.get('published_chunks'), report.get('successful_batches'), report.get('largest_batch')
        check(report.get('schema') == 'trnm-bep52-ready-batch-publication-v1', 'batch report namespace', label)
        if not check(all(valid_int(x) for x in [n, k, largest]), 'integer publication counts', label):
            continue
        expected_chunks = o['payload_bytes'] // 4_194_304
        check(n == expected_chunks, 'all original distinct fixture chunks published', label)
        check((n + peers - 1) // peers <= k <= n, 'ceil(N/P) <= K <= N', label)
        check(1 <= largest <= peers, 'actual maximum batch bound', label)
        check(largest + k - 1 <= n <= largest * k, 'batch max and membership consistency', label)
        if peers == 1:
            check(k == n and largest == 1, 'single peer cannot merge distinct staging slots', label)
        check(report.get('waiting_to_fill_batch') is False and report.get('additional_payload_copy') is False,
              'declared no waiting/payload copying', label)
        check(report.get('per_chunk_nine_part_diagnostics') is False, 'no false nine-part completeness', label)
        batch_totals['published_chunks'] += n
        batch_totals['successful_batches'] += k
        batch_totals['saved_chunk_transactions'] += n - k
        batch_totals['observations_with_multiple_chunk_batch'] += int(largest > 1)
        batch_totals['parallel_observations'] += 1
        all_batch_rows.append({'cohort': label, 'arm': arm, 'quantum': quantum,
                               'payload_bytes': o['payload_bytes'], 'mode': o['mode'],
                               'source_budget_on': o['source_budget_on'], 'repeat': o['repeat'],
                               'published_chunks': n, 'successful_batches': k, 'largest_batch': largest})
        service = o.get('service_quantum')
        if not check(isinstance(service, dict), 'successful parallel row contains service report', label):
            continue
        check(service.get('schema') == 'trnm-bep52-ready-quantum-service-v1', 'service report namespace', label)
        check(service.get('complete') is True, 'exact service counters complete', label)
        check(service.get('maximum_steps_per_peer_round') == quantum, 'actual report selected call quantum', label)
        calls, rounds, largest_calls = (service.get('step_calls'), service.get('peer_service_rounds'), service.get('largest_peer_service_calls'))
        if not check(all(valid_int(x) and x <= 2**64-1 for x in [calls, rounds, largest_calls]), 'bounded integer actual service counts', label):
            continue
        check(0 < rounds <= calls <= rounds * quantum, 'R <= C <= R*Q', label)
        check(1 <= largest_calls <= quantum, 'actual largest peer service bound', label)
        check(largest_calls + rounds - 1 <= calls <= largest_calls * rounds, 'actual service max and total consistency', label)
        if quantum == 1:
            check(calls == rounds and largest_calls == 1, 'Q1 control one attempt per serviced round', label)
        check(service.get('includes_setup_or_control_window') is False, 'service counter declared data-phase scope', label)
        check(service.get('wait_to_fill_batch') is False, 'service does not wait to fill batch', label)
        service_totals['step_calls'] += calls
        service_totals['peer_service_rounds'] += rounds
        service_totals['largest_peer_service_calls'] = max(service_totals['largest_peer_service_calls'], largest_calls)
        service_totals['parallel_observations'] += 1
        all_service_rows.append({'cohort': label, 'arm': arm, 'quantum': quantum,
                                'payload_bytes': o['payload_bytes'], 'mode': o['mode'],
                                'source_budget_on': o['source_budget_on'], 'repeat': o['repeat'],
                                'step_calls': calls, 'peer_service_rounds': rounds, 'largest_peer_service_calls': largest_calls})
    proof = json.loads((root / label / 'actual-tempfile-paths.json').read_text())
    check(proof.get('complete') is True and proof.get('errors') == [], 'actual native ext4 path proof', label)
    check(1 <= proof['polls'] <= 31 and proof['read_file_contents'] is False, 'bounded metadata-only SQLite probe', label)
    trigger = proof.get('trigger', {})
    first_line = raw.read_bytes().split(b'\n', 1)[0]
    check(trigger.get('observed') is True and trigger.get('errors') == [], 'original registration trigger observed', label)
    check(trigger.get('first_line_sha256') == hashlib.sha256(first_line).hexdigest() and trigger.get('first_line_bytes') == len(first_line), 'trigger binds exact original first control line', label)
    check(trigger.get('prefix_limit_bytes') == 65536 and trigger.get('maximum_prefix_reads') == 8 and trigger.get('maximum_total_prefix_bytes') == 524288, 'fixed bounded stdout metadata read caps', label)
    check(1 <= trigger.get('prefix_reads', 0) <= 8 and len(first_line)+1 <= trigger.get('prefix_bytes_read', -1) <= 524288, 'actual bounded metadata read counts', label)
    check(trigger.get('poll_interval_seconds') == 0.1 and proof.get('interval_seconds') == 0.1, 'fixed 100ms wait and fd scan intervals', label)
    check(proof.get('maximum_probe_seconds') == 3.0 and proof.get('sampling_deadline_begins_after_registration_trigger') is True, 'three-second cooperative fd window after explicit trigger', label)
    check(trigger.get('native_outer_timeout_unchanged') is True and invocation['outer_timeout_seconds'] == 1100, 'unchanged native outer timeout from original start', label)
    check(trigger.get('observed_timestamp_is_not_native_emit_timestamp') is True and trigger.get('delays_native_child') is False, 'parent observation timestamp and no child synchronization', label)
    check(native['native_start_unix_ns'] <= trigger['wait_started_unix_ns'] <= trigger['observed_unix_ns'] <= trigger['wait_ended_unix_ns'] <= proof['start_unix_ns'] <= proof['end_unix_ns'] <= native['native_end_unix_ns'], 'recorded trigger and sample chronology', label)
    check(proof.get('source_observed') is True and proof.get('destination_observed') is True, 'both role-specific stop conditions attained', label)
    names = set()
    for capture in proof['captures']:
        check(capture['actual_open_path'].startswith(invocation['TMPDIR'] + '/'), 'actual own TMPDIR', label)
        check(capture['st_dev'] == prereg['filesystem']['st_dev'], 'actual ext4 device', label)
        names.add(Path(capture['actual_open_path'].removesuffix(' (deleted)')).name)
    check('source.sqlite' in names and 'destination.sqlite' in names, 'both actual database roles observed', label)
    cohort_results.append({'id': label, 'arm': arm, 'observations': len(values),
                           'original_checks': original['arithmetic_and_continuity_checks'] if original else None,
                           'native_monotonic_wall_ns': native['native_monotonic_wall_ns'],
                           'native_start_unix_ns': native['native_start_unix_ns'], 'native_end_unix_ns': native['native_end_unix_ns'],
                           'raw_sha256': digest(raw), 'quantum': quantum, 'batch_totals': batch_totals, 'service_totals': service_totals,
                           'rusage_raw': native['rusage_raw']})

for previous, current in zip(cohort_results, cohort_results[1:]):
    check(previous['native_end_unix_ns'] <= current['native_start_unix_ns'], 'native ABBA intervals do not overlap')
check(len(all_batch_rows) == 96 and len(all_service_rows) == 96, 'all 96 parallel batch and service observations retained')
groups = []
if not failures:
    for payload, mode, metered in sorted({key[:3] for key in expected}):
        values = {label: [by_cohort[label][(payload, mode, metered, r)] for r in range(3)]
                  for label in prereg['order']}
        medians = {label: statistics.median(v['verified_goodput_mib_s'] for v in group) for label, group in values.items()}
        ratio_pairs = [medians['B1'] / medians['A1'], medians['B2'] / medians['A2']]
        ratios = [values[b][r]['verified_goodput_mib_s'] / values[a][r]['verified_goodput_mib_s']
                  for a, b in [['A1', 'B1'], ['A2', 'B2']] for r in range(3)]
        source_cpu_ratios = [sum(s['source_thread_cpu_ns'] for s in values[b][r]['sources']) /
                            sum(s['source_thread_cpu_ns'] for s in values[a][r]['sources'])
                            for a, b in [['A1', 'B1'], ['A2', 'B2']] for r in range(3)]
        batches_by_arm = {arm: [row for row in all_batch_rows if row['arm'] == arm and (row['payload_bytes'], row['mode'], row['source_budget_on']) == (payload, mode, metered)] for arm in ['A','B']}
        batches = batches_by_arm['B']
        service_by_arm = {arm: [row for row in all_service_rows if row['arm'] == arm and (row['payload_bytes'], row['mode'], row['source_budget_on']) == (payload, mode, metered)] for arm in ['A','B']}
        groups.append({'payload_bytes': payload, 'mode': mode, 'source_budget_on': metered,
                       'observations_per_arm': 6, 'independent_invocations_per_arm': 2,
                       'median_goodput_mib_s_by_invocation': medians, 'B_over_A_median_ratios_by_order': ratio_pairs,
                       'B_over_A_paired_geometric_goodput_ratio': math.exp(statistics.mean(math.log(x) for x in ratios)),
                       'both_order_medians_favor_B': all(x > 1 for x in ratio_pairs),
                       'B_over_A_paired_geometric_source_thread_cpu_ratio': math.exp(statistics.mean(math.log(x) for x in source_cpu_ratios)),
                       'A_successful_batches': sum(row['successful_batches'] for row in batches_by_arm['A']) if batches_by_arm['A'] else None,
                       'A_published_chunks': sum(row['published_chunks'] for row in batches_by_arm['A']) if batches_by_arm['A'] else None,
                       'service_by_arm': {arm: {'step_calls': sum(row['step_calls'] for row in service_by_arm[arm]), 'peer_service_rounds': sum(row['peer_service_rounds'] for row in service_by_arm[arm]), 'largest_peer_service_calls': max((row['largest_peer_service_calls'] for row in service_by_arm[arm]), default=None)} if service_by_arm[arm] else None for arm in ['A','B']},
                       'B_successful_batches': sum(row['successful_batches'] for row in batches) if batches else None,
                       'B_published_chunks': sum(row['published_chunks'] for row in batches) if batches else None,
                       'B_saved_chunk_transactions': sum(row['published_chunks'] - row['successful_batches'] for row in batches) if batches else None,
                       'B_batch_rows': batches})
primary = next((g for g in groups if (g['payload_bytes'], g['mode'], g['source_budget_on']) == (33554432, 'parallel_2_w64', True)), None)
result = {'schema': 'trnm-r6-independent-ready-quantum-full-abba-v2',
          'status': 'PASS_COMPLETE_INDEPENDENT_ABBA_RECOMPUTATION' if not failures else 'FAILED_RECOMPUTATION_PRESERVED',
          'preregistration_sha256': digest(root / 'preregistration.json'),
          'checks': checks, 'original_arithmetic_owner_checks': original_check_count,
          'planned_observations': 144, 'observed_observations': sum(c['observations'] for c in cohort_results),
          'failures': failures, 'cohorts': cohort_results, 'groups': groups, 'primary_condition': primary,
          'all_batch_rows': all_batch_rows, 'all_service_rows': all_service_rows, 'legacy_phase_subset_not_included': True,
          'native_executions_added': 0, 'performance_scope': 'descriptive synthetic tensor loopback/ext4 comparison; two independent complete invocations per arm',
          'production_default_changed': False, 'whole_chain_qualification': False,
          'power_loss_durability_qualification': False, 'causal_fsync_speedup_claim': False}
(output / 'summary.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps({k: v for k, v in result.items() if k not in ['groups', 'all_batch_rows', 'all_service_rows']}))
if failures:
    sys.exit(1)
