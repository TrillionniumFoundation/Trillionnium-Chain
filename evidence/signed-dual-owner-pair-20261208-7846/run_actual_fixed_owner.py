#!/usr/bin/env python3
"""Run actual frozen signed-dual artifacts through the native fixed owner.

Execute on ai395 in the independent Chain checkout. All outputs, including
refusals and zero gains, remain observations without useful-work authority.
"""
from pathlib import Path
import hashlib
import json
import os
import resource
import subprocess
import sys

SOURCE = Path('/home/qq/work/chain-owner-paired-7846-20261208/source')
BASE = SOURCE.parent / 'paired15'
EXPORT = BASE / 'signed-setup-01/export'
OUT = BASE / 'actual-signed-04'
BINARY = BASE / 'runtime-signed-03/hepta_head_owned_target'
PIN = '1f065a3ef7d385ac872755c36d75d2a2e7ba0a1c31d5ddb39619ff93cf5d2a38'

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    OUT.mkdir(exist_ok=False)
    assert digest(BINARY) == PIN
    build = json.loads((BASE / 'signed-adapter-gates-06/NATIVE_BUILD_IDENTITY.json').read_text())
    assert build['sha256'] == PIN
    for item in build['source_files']:
        assert digest(SOURCE / item['path']) == item['sha256'], item['path']
    for item in json.loads((EXPORT / 'INPUT_MANIFEST.json').read_text())['files']:
        assert digest(EXPORT / item['path']) == item['sha256'], item['path']
    subprocess.run(['/bin/bash', 'scripts/project-preflight.sh'], cwd=SOURCE, check=True)
    sys.path.insert(0, str(SOURCE / 'scripts/ci'))
    from ci_observation import run
    observations = []
    env = dict(os.environ)
    env['PATH'] = '/home/qq/.cargo/bin:/usr/local/bin:/usr/bin:/bin'
    def call(name, args):
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        record = run([str(BINARY), *map(str, args)], OUT / (name + '.log'),
                     timeout=90, env=env, cwd=SOURCE)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        record.update({
            'children_user_seconds': after.ru_utime - before.ru_utime,
            'children_system_seconds': after.ru_stime - before.ru_stime,
            'max_children_rss_kib_observed': after.ru_maxrss,
            'binary_sha256': PIN,
        })
        (OUT / (name + '-receipt.json')).write_text(json.dumps(record, indent=2) + '\n')
        observations.append({'name': name, **record})
        print(json.dumps({'name': name, 'exit_code': record['exit_code'],
                          'wall_ns': record['elapsed_ns']}), flush=True)
        return record, (OUT / (name + '.log')).read_text()
    root = OUT / 'owned-target'
    record, log = call('prepare', ['prepare', root, EXPORT / 'inputs'])
    assert record['exit_code'] == 0, log
    prepared = json.loads(log)
    assert prepared['status'] == 'PREPARED_DEVELOPMENT_TARGET'
    record, log = call('known-overlap-refusal', ['panel-prepare', root,
                       EXPORT / 'inputs/labels.json', EXPORT / 'inputs/exposure.json'])
    assert record['exit_code'] != 0 and 'DENSE_EVAL_KNOWN_FUTURE_INPUT' in log, log
    overlap = {'actual_error': log, 'all_15_known_inputs': True,
        'panel_publication_created': (root / 'PANEL.json').exists(),
        'retained_panel_directory_created': (root / 'retained-panel').exists()}
    assert not overlap['panel_publication_created']
    assert not overlap['retained_panel_directory_created']
    record, log = call('raw-owned-compute', ['run', root, 'finish'])
    assert record['exit_code'] == 0, log
    fresh = json.loads(log)
    assert fresh['status'] == 'FRESH_UNQUALIFIED_COMPUTATION'
    assert fresh['m12_unsettled'] and fresh['declared_label_grade'] is None
    domain = json.loads((EXPORT / 'upstream/ALL_EXPOSED_DOMAIN.json').read_text())
    assert len(fresh['prediction']['rows']) == len(domain['rows']) == 15
    counts = {'gain': 0, 'NoGain': 0, 'negative': 0}
    comparison = []
    for source, observed in zip(domain['rows'], fresh['prediction']['rows']):
        assert source['request_id'] == observed['request_id']
        actions = domain['candidate_ids']
        assert observed['parent_action_id'] == actions[source['parent_action']]
        assert observed['candidate_action_id'] == actions[source['candidate_action']]
        before = observed['parent_action_id'] == source['expected_action_id']
        after = observed['candidate_action_id'] == source['expected_action_id']
        category = 'gain' if after and not before else 'negative' if before and not after else 'NoGain'
        counts[category] += 1
        comparison.append({'request_id': source['request_id'], 'case': source['case'],
            'input_q24': source['input_q24'], 'chain_input_digest': observed['input_digest'],
            'upstream_owner_input_digest': source['input_digest'],
            'expected_action_id': source['expected_action_id'],
            'parent_action_id': observed['parent_action_id'],
            'candidate_action_id': observed['candidate_action_id'],
            'parent_correct': before, 'candidate_correct': after,
            'category': category, 'exposed': True})
    assert counts == {'gain': 5, 'NoGain': 10, 'negative': 0}
    record, log = call('raw-replay', ['run', root, 'finish'])
    assert record['exit_code'] == 0, log
    replay = json.loads(log)
    assert replay['status'] == 'HISTORICAL_ONLY'
    record, log = call('duplicate-effective-input', ['prepare', OUT / 'duplicate-target',
                       EXPORT / 'duplicate_inputs'])
    assert record['exit_code'] != 0 and 'DENSE_EVAL_REPEATED_EFFECTIVE_INPUT' in log, log
    assert not (OUT / 'duplicate-target').exists()
    record, log = call('final-inspect', ['inspect', root])
    assert record['exit_code'] == 0, log
    for item in build['source_files']:
        assert digest(SOURCE / item['path']) == item['sha256'], item['path']
    report = {'profile': 'actual-owner-successor-chain-signed-dual-known-domain-result-v1',
        'native_build_identity': build, 'binary_sha256': PIN,
        'input_archive_sha256': '9032f51af68a62930b927a4a77cca2620185d7dc8abf990f10da08d4dbfce8aa',
        'target_id': prepared['target_id'], 'known_overlap': overlap,
        'duplicate_effective_input_rejected': True,
        'cold_raw_replay_status': replay['status'],
        'same_native_actions_as_upstream': True,
        'native_test_exact_logit_parity_rows': 15,
        'parent_correct': sum(x['parent_correct'] for x in comparison),
        'candidate_correct': sum(x['candidate_correct'] for x in comparison),
        'counts': counts, 'all_rows': comparison,
        'protocol_command_observations': observations,
        'fixed_process_observation': fresh['observed_process_cost'],
        'all_15_exposed': True, 'independent_future_holdout': False,
        'evaluation_source_permission': False,
        'live_original_owner_permission_transferred': False,
        'm12_unsettled': True, 'consensus_authority': False,
        'end_to_end_quality_cost_complete': False,
        'missing_costs': ['historical parent head training', 'historical teacher generation', 'historical execution/cost of retired-unobserved launch 1a253d0bfb7-e37d-1a54e'],
        'retired_unobserved_launch': {'job_id': '1a253d0bfb7-e37d-1a54e', 'future_original_launch_fenced': True, 'historical_execution_outcome': 'unknown'},
        'old_profile_failure_retained': 'paired15/actual-01/prepare.log',
        'cargo_hardlink_failure_retained': 'paired15/actual-signed-01/prepare.log',
        'adapter_profile_failure_retained': 'paired15/actual-signed-03/raw-owned-compute.log',
        'failed_attempt_replay_status': 'HISTORICAL_ONLY / running_unresolved',
        'scope': 'Fixed-owner native computation and duplicate/known-overlap refusals over the frozen exposed finite domain; no future useful-work authorization or net utility claim.'}
    (OUT / 'RESULT.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: report[k] for k in ['profile', 'binary_sha256', 'parent_correct',
        'candidate_correct', 'counts', 'cold_raw_replay_status',
        'duplicate_effective_input_rejected', 'evaluation_source_permission',
        'm12_unsettled', 'end_to_end_quality_cost_complete']}), flush=True)

if __name__ == '__main__':
    main()
