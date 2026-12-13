"""Verify retained cloud evidence; never starts or controls remote computation."""
from pathlib import Path
import hashlib
import json

CANDIDATE = Path(__file__).resolve().parent
ROOT = CANDIDATE.parents[1] / 'evidence/system-audit-20261210-ccee9c/revocation-dag-colab-v1'
REQUEST = 'trnm-ccee9c-revocation-dag01'
PROVISION = 'hc-19b1753590878dc16ba1b1191366e1912b6518cf'
CAPSULE = 'ec91b01ffd8f1980d9537e5a902504cd39c897d8de2456a54ae6d52a1285fa95'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(name):
    return json.loads((ROOT / name).read_text())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    receipt = read_json('router-receipt.json')
    collected = read_json('collect.stdout.json')
    executed = read_json('execute.stdout.json')
    report = read_json('revocation_report.json')
    require(collected['ok'] is True, 'collector failure')
    require(collected['result'] == receipt, 'router receipt differs from returned collector record')
    require(executed['ok'] is True, 'execute failure')
    for record in (receipt, executed['result']):
        require(record['request_id'] == REQUEST, 'request mismatch')
        require(record['provider_request_id'] == record['provision_key'] == PROVISION, 'provider identity mismatch')
        require(record['provider'] == 'colab' and record['account'] == 'qiqian', 'provider/account changed')
        require(record['intent']['source_sha256'] == CAPSULE, 'planned code changed')
        require(record['intent']['accelerator'] == 'cpu' and record['intent']['timeout'] == 300, 'intent drift')
        require(record['outcome']['compute_succeeded'] is True, 'cloud computation not successful')
        require(record['outcome']['provider_terminal_state'] == 'succeeded', 'provider not terminal-successful')
        run = record['receipts']['run']
        require(run['cloud_execution_stopped'] is True and run['state'] == 'succeeded', 'run not stopped-successful')
        require(run['code_sha256'] == CAPSULE and run['submit_attempts'] == 1, 'run code/attempt mismatch')
    require(receipt['state'] == 'COLLECTED', 'collection incomplete')
    require(executed['result']['state'] == 'REMOTE_TERMINAL', 'precollection state mismatch')
    require(receipt['artifact_manifest'] == executed['result']['artifact_manifest'], 'artifact manifest changed')
    require(receipt['outputs']['missing_expected_artifacts'] == [], 'missing expected artifact')
    release = receipt['receipts']['release']
    bind = receipt['receipts']['bind']
    require(release['phase'] == 'released' and release['owned_runtime'] is True, 'owned runtime release unconfirmed')
    require(release['key'] == PROVISION and release['release_submit_attempts'] == 1, 'release binding/attempt mismatch')
    require(release['runtime_submit_attempts'] == 1 and release['kernel_submit_attempts'] == 1, 'allocation multiplicity changed')
    require(release['endpoint'] == bind['endpoint'] and release['kernel_id'] == bind['kernel_id'], 'released a different runtime')
    require(receipt['effects']['release']['status'] == 'confirmed', 'release effect not confirmed')

    files = []
    for name, expected in sorted(receipt['artifact_manifest'].items()):
        local_name = name + '.log' if name in {'stdout', 'stderr'} else name
        data = (ROOT / local_name).read_bytes()
        require(len(data) == expected['size'] and sha(data) == expected['sha256'], 'artifact integrity failure: ' + name)
        files.append({'name': local_name, 'bytes': len(data), 'sha256': sha(data)})
    for output in receipt['outputs']['files']:
        expected = receipt['artifact_manifest'][output['name']]
        require(output['bytes'] == expected['size'] and output['sha256'] == expected['sha256'], 'retained output record mismatch')
    for name, output in receipt['outputs']['logs'].items():
        expected = receipt['artifact_manifest'][name]
        require(output['complete'] is True, 'incomplete log')
        require(output['bytes'] == expected['size'] and output['sha256'] == expected['sha256'], 'retained log record mismatch')

    capsule_data = (CANDIDATE / 'cloud_task.py').read_bytes()
    require(sha(capsule_data) == CAPSULE and len(capsule_data) == 66307, 'local frozen capsule changed')
    require(report['capsule']['sha256'] == CAPSULE and report['capsule']['bytes'] == len(capsule_data), 'executed capsule mismatch')
    require(report['capsule']['embedded_files_verified'] == 5, 'embedded sources not all verified')
    for name, expected in report['source_files'].items():
        data = (CANDIDATE / name).read_bytes()
        require(sha(data) == expected['sha256'] and len(data) == expected['bytes'], 'module source mismatch: ' + name)

    require(report['qualification_scope'] == 'finite_reference_model_only', 'scope changed')
    for name in ('production_authority', 'persistent_anti_rollback_qualified', 'actual_model_loading_qualified', 'final_use_authorized', 'global_source_truth_established', 'quantum_security_certified'):
        require(report[name] is False, 'unsupported qualification: ' + name)
    tests = report['unit_tests']
    require(tests['planned'] == tests['run'] == tests['passed'] == 39, 'test denominator mismatch')
    require(all(tests[k] == 0 for k in ('failed', 'errors', 'skipped', 'expected_failures', 'unexpected_successes')), 'non-passing unit result')
    random = report['random_dag_verification']
    require(random['seed'] == 20261210 and random['planned_graphs'] == random['graphs_constructed'] == 128, 'random graph plan drift')
    for keys in [('planned_comparisons', 'comparisons_attempted', 'comparisons_matched'), ('planned_linear_comparisons', 'linear_comparisons_attempted', 'linear_comparisons_matched'), ('planned_monotonic_steps', 'monotonic_steps_attempted', 'monotonic_steps_matched')]:
        require(all(random[k] == 1536 for k in keys), 'random comparison mismatch')
    benchmark = report['benchmark']
    require(benchmark['planned_rows'] == len(benchmark['rows']) == 18 and benchmark['all_rows_matched'] is True, 'benchmark row mismatch')
    require(benchmark['planned_measured_comparisons'] == 54 and benchmark['planned_warmup_comparisons'] == 18, 'benchmark denominator drift')
    for row in benchmark['rows']:
        require(row['planned_trials'] == row['attempted_trials'] == row['matching_trials'] == 3, 'benchmark trial mismatch')
        require(row['warmup_comparison_attempted'] == row['warmup_comparison_matched'] == 1, 'benchmark warmup mismatch')
        require(row['status'] == 'matched' and row['error'] is None, 'benchmark failure')
        require(all(len(row[k]) == 3 for k in ('indexed_ns', 'oracle_ns', 'linear_ns')), 'raw timing denominator mismatch')
    require(report['overall_model_checks_passed'] is True, 'reference checks did not all pass')
    summary = {
        'schema': 'trnm-cloud-revocation-evidence-review-v1',
        'request_id': REQUEST, 'provider_request_id': PROVISION,
        'provider': 'colab', 'account': 'qiqian', 'accelerator_requested': 'cpu',
        'adapter_job_id': receipt['adapter_job_id'], 'state': receipt['state'],
        'provider_terminal_state': receipt['outcome']['provider_terminal_state'],
        'compute_succeeded': True, 'owned_runtime_release_confirmed': True,
        'capsule_sha256': CAPSULE, 'capsule_bytes': len(capsule_data),
        'source_modules_verified': len(report['source_files']), 'artifact_and_log_files_verified': files,
        'qualification_scope': report['qualification_scope'], 'production_authority': False,
        'final_use_authorized': False, 'actual_model_loading_qualified': False,
        'duration_seconds': report['duration_seconds'], 'environment': report['environment'],
        'unit_methods': {'passed': 39, 'planned': 39, 'failed': 0, 'errors': 0, 'skipped': 0},
        'random_dags': 128, 'ancestry_matches': [1536, 1536], 'linear_oracle_matches': [1536, 1536],
        'monotonic_matches': [1536, 1536], 'benchmark_rows': [18, 18],
        'benchmark_measured_trials': [54, 54], 'benchmark_warmup_trials': [18, 18],
        'verification_basis': 'Original router run/terminal/ownership/release records and exact output hashes; not independent hardware or provider cryptographic attestation.',
        'no_execute_replay': True, 'no_new_compute_task': True,
    }
    require(summary == read_json('verification.json'), 'retained independent summary differs')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
