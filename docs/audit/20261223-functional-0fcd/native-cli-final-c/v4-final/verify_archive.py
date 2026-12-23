#!/usr/bin/env python3
"""Verify downloaded V4 originals and their declared scope; run no project code."""
from pathlib import Path, PurePosixPath
import ast
import hashlib
import json
import re
import tarfile

ROOT = Path(__file__).resolve().parent
CODE = '384220a665ef27bd830a0e873829c550fefea9b0'
JOB = '1a2a377ac82-d253-13d3a'
PINS = {
    'native-cli-v4-final.tar.gz': (4860493, '24abbd0330e94da6ec6f9c7bb07f00ab4409548a2a499d922d976ea7b331840d'),
    'transfer-manifest.json': (142576, '1b7f8d826a82327c6d0f808313188b58210f258111488ff4aaed7539237dadc6'),
    'transfer-result.json': (793, 'cc16b72947b4cb8e6d6e739d7389ab2973bac8489b19b812f4515d6d94ce4dd0'),
    'archive_v4_completed.py': (16135, '8ebe8016c62dc4e6c92e2185355c8fac3d801f9d225fbad90128ec9b4d2221a6'),
}


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return len(raw), hashlib.sha256(raw).hexdigest()


def write_exact(name, value):
    encoded = (json.dumps(value, indent=2, sort_keys=True) + '\n').encode()
    path = ROOT / name
    if path.exists():
        require(path.read_bytes() == encoded, 'Existing local verification differs: ' + name)
    else:
        with path.open('xb') as stream:
            stream.write(encoded)


def main():
    for name, expected in PINS.items():
        require(identity((ROOT / name).read_bytes()) == expected, 'Downloaded original differs: ' + name)
    constants = {}
    for row in ast.parse((ROOT / 'archive_v4_completed.py').read_bytes()).body:
        if isinstance(row, ast.Assign) and len(row.targets) == 1 and isinstance(row.targets[0], ast.Name):
            if row.targets[0].id in ('PINS', 'CLI_NAMES'):
                constants[row.targets[0].id] = ast.literal_eval(row.value)
    raw_manifest = (ROOT / 'transfer-manifest.json').read_bytes()
    manifest = json.loads(raw_manifest)
    result = json.loads((ROOT / 'transfer-result.json').read_bytes())
    require(manifest['source_commit'] == CODE and manifest['original_job'] == JOB
            and manifest['original_status'] == 'PASS' and manifest['original_stage_count'] == 23,
            'Fixed original scope differs')
    require(len(manifest['included_files']) == manifest['included_count'] == result['included_files'] == 327
            and len(manifest['excluded_files']) == manifest['excluded_count'] == result['excluded_files'] == 22,
            'Manifest denominators differ')
    selected = {}
    with tarfile.open(ROOT / 'native-cli-v4-final.tar.gz', 'r:gz') as archive:
        members = archive.getmembers()
        names = [row.name for row in members]
        require(len(names) == len(set(names)) == 328
                and set(names) == set(manifest['included_files']) | {'transfer-manifest.json'},
                'Duplicate or extra archive member')
        for member in members:
            path = PurePosixPath(member.name)
            require(member.isfile() and not path.is_absolute() and '..' not in path.parts
                    and str(path) == member.name, 'Unsafe/nonregular archive member')
            raw = archive.extractfile(member).read()
            if member.name == 'transfer-manifest.json':
                require(raw == raw_manifest and member.mode == 0o644, 'Embedded manifest differs')
                continue
            expected = manifest['included_files'][member.name]
            require(identity(raw) == (expected['bytes'], expected['sha256'])
                    and member.size == expected['bytes'] and member.mode == expected['mode'],
                    'Archived bytes/mode differ: ' + member.name)
            selected[member.name] = raw
    require(sum(row['bytes'] for row in manifest['included_files'].values()) == manifest['included_bytes']
            and sum(row['bytes'] for row in manifest['excluded_files'].values()) == manifest['excluded_bytes'],
            'Manifest byte totals differ')
    for name, expected in constants['PINS'].items():
        require(hashlib.sha256(selected['controller/' + name]).hexdigest() == expected,
                'Frozen controller/input differs: ' + name)
    status_raw = selected['runtime/status.json']
    require(identity(status_raw) ==
            (732, '9828e317b7e1308b9e91cf4d8a779ec8a4ee25867ed97206f93ceda5d6483314'),
            'Original Native runtime identity differs')
    status = json.loads(status_raw)
    require(status['job_id'] == JOB and status['state'] == 'succeeded' and status['exit_code'] == 0
            and status['cancelled'] is False and status['timed_out'] is False
            and status['automatic_retry'] is False and status['output_complete'] is True
            and status['output_durable'] is True and status['terminal_publication_confirmed'] is True
            and status['log_synced'] == {'stdout': True, 'stderr': True}
            and status['log_errors'] == {'stdout': None, 'stderr': None}
            and status['log_truncated'] == {'stdout': False, 'stderr': False},
            'Successful durable Native runtime required')
    runtime = ROOT.parent / 'runtime/v4/native'
    require((runtime / 'runtime-final-status.json').read_bytes() == status_raw,
            'Two original runtime copies differ')
    stdout, stderr = (runtime / 'stdout.raw').read_bytes(), (runtime / 'stderr.raw').read_bytes()
    require(identity(stdout) == (9122, '5066baa17330218ac5f24910aac065204e1b1d29f5b2f78cd77d414865d811bc')
            and stderr == b'' and status['log_bytes'] == {
                'stdout': {'seen': len(stdout), 'stored': len(stdout)},
                'stderr': {'seen': 0, 'stored': 0}}, 'Original full runtime streams differ')
    summary_raw = selected['qualification/summary.json']
    require(identity(summary_raw) ==
            (106038, '4c2c10d09469a4352f10143bbe4fe1c50b86a0c3680034b5f027f0155d2f9959')
            and (runtime / 'summary.json').read_bytes() == summary_raw, 'Original final summary differs')
    summary = json.loads(summary_raw)
    require(summary['status'] == 'PASS' and summary['all_passed'] is True and summary['complete'] is True
            and summary['code_head'] == summary['expected_head'] == CODE
            and len(summary['stages']) == summary['planned_stages'] == 23
            and not summary['failed_stages'] and not summary['not_run_stages'],
            'All 23 original stages must be complete')
    plan = json.loads(selected['qualification/plan.json'])
    returned = [json.loads(line) for line in stdout.splitlines()]
    names = [row['stage'] for row in summary['stages']]
    require(len(set(names)) == 23 and plan['stages'] == names
            and [row['stage'] for row in returned[:-1]] == names
            and len(returned) == 24 and returned[-1]['status'] == 'PASS'
            and returned[-1]['stages_recorded'] == 23, 'Ordered original stage roster differs')
    validations = []
    for row, console_row in zip(summary['stages'], returned[:-1]):
        original = json.loads(selected['qualification/stages/' + row['stage'] + '.json'])
        require(original == row and row['passed'] is console_row['passed'] is True
                and not row['errors'] and row['validation'] == console_row['validation'],
                'Stage summary/console/original receipt differ')
        command = row['command']
        require(command['returncode'] == 0 and command['timed_out'] is False
                and command['launch_error'] is None, 'Original stage command did not pass')
        for stream in ('stdout', 'stderr'):
            expected = command[stream]
            matches = [name for name, pin in manifest['included_files'].items()
                       if pin['original_path'] == expected['path']]
            require(len(matches) == 1 and identity(selected[matches[0]]) ==
                    (expected['bytes'], expected['sha256']), 'Raw command output differs')
            if row['stage'] == 'cli-functional-tests' and stream == 'stdout':
                text = selected[matches[0]].decode()
                methods = re.findall(r'(?m)^test (\S+) \.\.\. ok$', text)
                require(len(methods) == len(set(methods)) == 7 and set(methods) == constants['CLI_NAMES'],
                        'Actual seven CLI methods differ')
                require(len(re.findall(r'(?m)^test result: ok\. 7 passed; 0 failed; 0 ignored; '
                                       r'0 measured; 0 filtered out;', text)) == 1,
                        'Actual CLI result differs')
        validations.append({'stage': row['stage'], 'passed': True, 'validation': row['validation']})
    before = json.loads(selected['qualification/sources.before.json'])
    after = json.loads(selected['qualification/sources.after.json'])
    require(before['files'] == after['sources'] and len(before['files']) == 2394
            and before['git'] == after['git'] == manifest['source_git_before'] == manifest['source_git_after']
            and before['tools'] == after['tools'] and before['external_inputs'] == after['external_inputs']
            and before['cargo_configuration_candidates'] == after['cargo_configuration_candidates']
            and after['unchanged_elf_count'] == 8, 'Original source/tool/Git/artifact interval differs')
    historical_before = before['protected_historical_interval']
    historical_after = after['protected_historical_interval']
    require(historical_after == {
                'available_elf_count': 0, 'hia_toolchain_git_unchanged': True,
                'historical_a_continuous_physical_preservation': False,
                'historical_observation_unchanged': True, 'missing_paths': 12,
                'original_receipts_retained': True},
            'Original final historical interval verdict differs')
    require(set(historical_before) == {
                'available_elf_count', 'hia_toolchain_git', 'historical_a_artifact_observation',
                'historical_a_continuous_physical_preservation', 'missing_paths', 'original_receipts_retained'}
            and historical_before['available_elf_count'] == 0
            and historical_before['historical_a_continuous_physical_preservation'] is False
            and historical_before['missing_paths'] == 12
            and historical_before['original_receipts_retained'] is True,
            'Original full historical admission snapshot differs')
    historical_observation = historical_before['historical_a_artifact_observation']
    require(historical_observation['inventory']['sha256'] ==
                constants['PINS']['reference/a-artifact-inventory.json']
            and historical_observation['original_receipt']['sha256'] ==
                constants['PINS']['reference/a-original-elf-identities.json']
            and historical_before['hia_toolchain_git']['head'] ==
                'f33d8da316de8fdf27b504371f1a5310997ff548',
            'Historical admission binding differs')
    require(len(json.loads(selected['controller/prepared-inputs/source-manifest.json'])['files']) == 28
            and len(json.loads(selected['controller/prepared-inputs/audit-additions.json'])['files']) == 30
            and summary['source_changes'] == 8 and summary['total_commit_changes'] == 38
            and summary['original_b_audit_files'] == 669, 'Commit/source manifest scope differs')
    node = json.loads(selected['qualification/original-elf-identities.json'])
    cli = json.loads(selected['qualification/cli-elf-identities.json'])
    require(len(node) == 6 and set(cli) == {'cli/ordinary', 'cli/test'}
            and set(manifest['current_artifacts']) == set(node) | set(cli), 'Current eight-role roster differs')
    for role, receipt in {**node, **cli}.items():
        for kind, key in (('capture', 'path'), ('cargo', 'cargo_path')):
            observed = manifest['current_artifacts'][role][kind]
            require(observed['path'] == receipt[key]
                    and {k: observed[k] for k in ('bytes', 'sha256')} == receipt['identity'],
                    'Observed artifact/receipt mismatch: ' + role + '/' + kind)
    require(manifest['current_capture_count'] == result['current_capture_count'] == 8
            and manifest['current_cargo_count'] == result['current_cargo_count'] == 8
            and manifest['current_source_count'] == summary['source_count'] == 2394
            and summary['historical_a_continuous_physical_preservation'] is False
            and summary['available_elf_count'] == 0 and summary['missing_paths'] == 12
            and summary['whole_node_qualified'] is False and summary['whole_chain_qualified'] is False
            and summary['production_activation'] is False and summary['research_targets_executed'] == 0
            and manifest['all_repository_source_bytes_archived'] is False, 'Scope/qualification boundary differs')
    verification = {
        'schema': 'native-c-v4-completed-download-verification-v1', 'source_commit': CODE,
        'original_native_job': JOB, 'original_native_status': 'PASS', 'ordered_stage_count': 23,
        'archive_identity_verified': True, 'all_included_member_bytes_and_modes_verified': True,
        'included_count': 327, 'excluded_count': 22, 'tar_member_count': 328,
        'source_count': 2394, 'manifest_files': 28, 'audit_additions': 30,
        'actual_cli_methods_passed': 7, 'actual_cli_failed': 0, 'actual_cli_ignored': 0,
        'actual_cli_filtered_out': 0, 'current_capture_count_at_archival': 8,
        'current_cargo_count_at_archival': 8, 'original_full_native_functional_gate_pass': True,
        'whole_node_qualified': False, 'whole_chain_qualified': False, 'production_activation': False,
        'historical_a_continuous_physical_preservation': False, 'historical_a_missing_paths': 12,
        'all_repository_source_bytes_archived': False, 'large_snapshots_kept_only_in_tar': True,
        'tests_executed_by_this_verifier': 0, 'project_code_executed_by_this_verifier': False,
        'original_native_job_queried_by_this_verifier': False,
    }
    write_exact('actual-roster.json', {'original_native_job': JOB, 'source_commit': CODE,
                                    'ordered_stages': validations, 'actual_cli_methods': methods,
                                    'test_listing_is_not_test_execution': True})
    write_exact('archive-verification.json', verification)
    print(json.dumps(verification, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
