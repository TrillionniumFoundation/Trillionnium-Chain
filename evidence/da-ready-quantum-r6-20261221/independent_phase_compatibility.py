"""Verify only the preregistered R6 legacy-phase three-observation subset.
Per-parent arithmetic is retained from R3; no full-matrix qualification.
"""
import hashlib
import json
import statistics
import sys
from pathlib import Path

raw, manifest_path, output = map(Path, sys.argv[1:4])
rows = [json.loads(line) for line in raw.read_text().splitlines() if line.strip()]
manifest = json.loads(manifest_path.read_text())
source = {row['path']: row['sha256'] for row in manifest['records']}
prefix = 'trillionnium/crates/trnm-data-availability/'
names = [
    'input_full_validation', 'writer_permit', 'prewrite_file_checks',
    'pager_policy', 'wal_checkpoint_wrapper', 'begin_immediate',
    'sqlite_operation', 'commit', 'postwrite_sidecars',
]
checks = 0

def check(value, label):
    global checks
    checks += 1
    if not value:
        raise AssertionError(label)

def valid_time(value, label):
    check(type(value) is int and 0 <= value <= 2**64 - 1, label)
    return value

observations = []
for row in rows:
    if row['event'] == 'preregistered_limits':
        check('ready_batch' not in row and 'service_quantum' not in row, 'legacy invocation excludes batch and quantum selection')
        check(row.get('selected_condition', {}).get('payload_bytes') == 8388608, 'declared compatibility payload')
        check(row['selected_condition']['mode'] == 'parallel_2_w64' and row['selected_condition']['source_budget_on'] is True, 'declared compatibility condition')
        check(row['selected_condition']['full_matrix_qualification'] is False, 'subset cannot qualify full matrix')
        p = row['normal_phase']
        check(p['publication_subphases']['parts'] == names, 'fixed nine real parts')
        check(p['publication_subphases']['schema'] == 'trnm-normal-publication-subphases-v1', 'diagnostic schema')
        for field, suffix in [
            ('collector', 'src/normal_phase_observer.rs'),
            ('phase', 'examples/parallel_throughput_observer/phase.rs'),
            ('resources', 'examples/parallel_throughput_observer/phase/resources.rs'),
            ('publication_subphases', 'src/normal_phase_observer/publication_subphases.rs'),
        ]:
            check(p['source_sha256'][field] == source[prefix + suffix], 'embedded exact source ' + field)
    elif row['event'] == 'observation':
        value = row['observation']
        check('ready_batch_publication' not in value and 'service_quantum' not in value, 'legacy observation does not publish new batch/service diagnostics')
        chunks = value['payload_bytes'] // 4194304
        phase = value['normal_phase']
        client = phase['client']
        outer = client['phases']['receiver_chunk_publish']
        bank = client['publication_subphases']
        check(value['status'] == 'PASS_LOCAL_OBSERVATION', 'original functional observation')
        check(value['complete_payload_verified'] is True, 'original full verified readback')
        check(phase['complete_declared_scope'] is True, 'original diagnostics complete')
        check(phase['publication_subphase_counts_match'] is True, 'new counts marker')
        check(client['complete'] is True, 'combined counter complete')
        check(client['open_spans'] == 0 and client['peak_open_spans'] == 1, 'original scopes independent of inner bank')
        check(bank['schema'] == 'trnm-normal-publication-subphases-v1', 'bank schema')
        check(bank['complete'] is True, 'bank complete')
        check(bank['part_names'] == names and set(bank['parts']) == set(names), 'exact bank members')
        check(bank['parent_phase'] == 'receiver_chunk_publish', 'parent binding')
        for field in ['parents_started', 'parents_finished', 'complete_parents', 'parents_within_wall_and_cpu_bounds']:
            check(bank[field] == chunks, 'per-parent diagnostic count ' + field)
        check(bank['open_spans'] == 0 and bank['peak_open_spans'] == 1, 'inner mutual exclusion')
        check(bank['scope_fault'] is False and bank['overflow'] is False, 'scope/counter no fault')
        check(bank['parent_wall_clock_failures'] == 0, 'parent wall valid')
        check(bank['parent_cpu_clock_failures'] == 0, 'parent CPU valid')
        check(bank['outer_and_inner_banks_must_not_be_added'] is True, 'separate parent bank')
        check(bank['wall_and_cpu_must_not_be_added'] is True, 'separate time units')
        check(bank['exclusive_fsync_latency_measured'] is False, 'no exclusive fsync inference')
        check(bank['original_result_authority'] is True, 'business result authority')
        for name, count in [
            ('receiver_startup_inventory', 1), ('receiver_chunk_validation', chunks),
            ('receiver_chunk_publish', chunks), ('receiver_complete_readback', 1),
        ]:
            check(client['phases'][name]['calls'] == count, 'original fresh counter ' + name)
        check(client['phases']['socket_read_call']['bytes'] == value['client_network']['received_bytes'], 'client read wire count')
        check(client['phases']['socket_write_call']['bytes'] == value['client_network']['sent_bytes'], 'client write wire count')
        wall = cpu = 0
        for name in names:
            counter = bank['parts'][name]
            check(counter['calls'] == chunks, 'one part per chunk ' + name)
            check(counter['overflow'] is False, 'no part overflow ' + name)
            check(counter['wall_clock_failures'] == 0, 'no wall failure ' + name)
            check(counter['cpu_clock_failures'] == 0, 'no CPU failure ' + name)
            wall += valid_time(counter['wall_ns'], 'valid part wall ' + name)
            cpu += valid_time(counter['thread_cpu_ns'], 'valid part CPU ' + name)
        check(wall == bank['subphase_wall_ns'], 'independent wall sum')
        check(cpu == bank['subphase_thread_cpu_ns'], 'independent CPU sum')
        outer_wall = valid_time(outer['wall_ns'], 'valid original parent wall')
        outer_cpu = valid_time(outer['thread_cpu_ns'], 'valid original parent CPU')
        check(wall <= outer_wall, 'wall bounded inside parent')
        check(cpu <= outer_cpu, 'CPU bounded inside parent')
        check(bank['parent_residual']['wall_ns'] == outer_wall - wall, 'exact wall residual')
        check(bank['parent_residual']['thread_cpu_ns'] == outer_cpu - cpu, 'exact CPU residual')
        observations.append(value)

check(len(observations) == 3, 'exact preregistered compatibility subset size')
check({(v['payload_bytes'],v['mode'],v['source_budget_on'],v['repeat']) for v in observations} == {(8388608,'parallel_2_w64',True,r) for r in range(3)}, 'exact three distinct selected keys')
check(sum(v['normal_phase']['client']['publication_subphases']['parents_finished'] for v in observations) == 6, 'all parent calls')
for name in names:
    check(sum(v['normal_phase']['client']['publication_subphases']['parts'][name]['calls'] for v in observations) == 6, 'all part calls ' + name)

def aggregate(values):
    parent_wall = sum(v['normal_phase']['client']['phases']['receiver_chunk_publish']['wall_ns'] for v in values)
    parent_cpu = sum(v['normal_phase']['client']['phases']['receiver_chunk_publish']['thread_cpu_ns'] for v in values)
    parts = []
    for name in names:
        counters = [v['normal_phase']['client']['publication_subphases']['parts'][name] for v in values]
        wall = sum(c['wall_ns'] for c in counters)
        cpu = sum(c['thread_cpu_ns'] for c in counters)
        count = sum(c['calls'] for c in counters)
        parts.append({'part': name, 'calls': count, 'wall_ns': wall, 'thread_cpu_ns': cpu,
                      'pooled_parent_wall_fraction': wall / parent_wall,
                      'pooled_parent_cpu_fraction': cpu / parent_cpu,
                      'mean_wall_ms_per_call': wall / count / 1e6,
                      'mean_thread_cpu_ms_per_call': cpu / count / 1e6})
    return {'observations': len(values), 'parent_wall_ns': parent_wall,
            'parent_thread_cpu_ns': parent_cpu, 'parts': parts,
            'residual_wall_ns': parent_wall - sum(p['wall_ns'] for p in parts),
            'residual_thread_cpu_ns': parent_cpu - sum(p['thread_cpu_ns'] for p in parts),
            'subphase_wall_coverage_fraction': sum(p['wall_ns'] for p in parts) / parent_wall,
            'subphase_cpu_coverage_fraction': sum(p['thread_cpu_ns'] for p in parts) / parent_cpu}

group = aggregate(observations)
group.update({'payload_bytes': 8388608, 'mode': 'parallel_2_w64', 'source_budget_on': True})
groups = [group]

result = {
    'schema': 'trnm-r6-legacy-phase-compatibility-recomputation-v1',
    'status': 'PASS_INDEPENDENT_LEGACY_PHASE_COMPATIBILITY_SUBSET',
    'raw_sha256': hashlib.sha256(raw.read_bytes()).hexdigest(),
    'source_manifest_sha256': hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
    'arithmetic_and_scope_checks': checks, 'observations': len(observations),
    'parent_calls': 6, 'subphase_calls': 54, 'pooled': aggregate(observations),
    'groups': groups, 'native_executions_added': 0,
    'interpretation': 'descriptive attribution within this instrumented run; pooled sequential publication time, not complete-transfer time',
    'limitations': [
        'per-parent bound counters are emitted by instrumented runtime; raw aggregate rows cannot independently reconstruct individual timestamps',
        'wrapper elapsed includes scheduling, kernel, SQLite and observer overhead; not exclusive fsync latency',
        'wall and CPU are separate; inner and enclosing banks overlap and must not be added',
        'normal successful synthetic payloads on one shared host; no failure-path, power-loss, WAN or model qualification',
        'no comparison against uninstrumented throughput, prior tails or statistical speedup claim',
    ],
    'full_matrix_qualification': False, 'included_in_ABBA_comparison': False,
    'whole_chain_qualification': False,
}
output.write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps({key: value for key, value in result.items() if key != 'groups'}))
