#!/usr/bin/env python3
"""Preserve actual cancelled Native C V3. No test, build, repair, or qualification."""
from pathlib import Path
import argparse
import gzip
import hashlib
import importlib.util
import io
import json
import tarfile

HELPER_SHA = 'f7017ec5676a094f8de5a947a6bac0b076bd6a013819c9f8a0a7fcd51232d900'
STATUS_SHA = 'cde2d6338b8ce709f63d5e001adb2765839c0c1eee157a5cec1848c7015df3a7'
STDOUT_SHA = '111649e5f4962a66a42f01a00bad54bf899973cb457558c76668fef6de969a2e'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--helpers', type=Path, required=True)
    parser.add_argument('--runtime-status', type=Path, required=True)
    parser.add_argument('--runtime-stdout', type=Path, required=True)
    parser.add_argument('--runtime-stderr', type=Path, required=True)
    args = parser.parse_args()
    assert args.helpers.is_absolute() and args.helpers.resolve() == args.helpers
    assert hashlib.sha256(args.helpers.read_bytes()).hexdigest() == HELPER_SHA
    spec = importlib.util.spec_from_file_location('_reviewed_archive_helpers', args.helpers)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    require, read_file = helper.require, helper.read_file
    dest = helper.EVIDENCE / 'final-cli-native-384220a-v3-cancelled-transfer'
    require(not dest.exists() and not dest.is_symlink(), 'Fresh cancelled-evidence directory required')
    for path in (args.runtime_status, args.runtime_stdout, args.runtime_stderr):
        require(path.is_relative_to(helper.EVIDENCE), 'Runtime input outside external evidence')
    status_pin, status_raw = read_file(args.runtime_status)
    stdout_pin, stdout_raw = read_file(args.runtime_stdout)
    stderr_pin, stderr_raw = read_file(args.runtime_stderr)
    require(status_pin['sha256'] == STATUS_SHA and status_pin['bytes'] == 733
            and stdout_pin['sha256'] == STDOUT_SHA and stdout_pin['bytes'] == 3780
            and stderr_pin['bytes'] == 0, 'Actual cancelled-job original input differs')
    runtime = json.loads(status_raw)
    require(runtime['job_id'] == helper.JOB and runtime['state'] == 'cancelled'
            and runtime['cancelled'] is True and runtime['exit_code'] == -15
            and runtime['timed_out'] is False and runtime['automatic_retry'] is False
            and runtime['output_complete'] is True and runtime['output_durable'] is True
            and runtime['terminal_publication_confirmed'] is True
            and runtime['terminal_publication_protocol'] == 1
            and runtime['log_synced'] == {'stdout': True, 'stderr': True}
            and runtime['log_errors'] == {'stdout': None, 'stderr': None}
            and runtime['log_truncated'] == {'stdout': False, 'stderr': False}
            and runtime['log_bytes'] == {'stdout': {'seen': 3780, 'stored': 3780},
                                        'stderr': {'seen': 0, 'stored': 0}},
            'Expected exact complete cancelled runtime receipt')
    returned = [json.loads(line) for line in stdout_raw.decode().splitlines()]
    plan = json.loads(read_file(helper.OUT / 'plan.json')[1])
    require(len(returned) == 10 and plan['stage_count'] == 23
            and [row['stage'] for row in returned] == plan['stages'][:10]
            and all(row['passed'] is True for row in returned), 'Original completed prefix differs')
    before = json.loads(read_file(helper.OUT / 'sources.before.json')[1])
    git_before = helper.git_state()
    require(git_before == before['git'], 'Current source Git differs from original run admission')
    sources_before = helper.sources_now(before['files'])
    completed = {}
    for item in returned:
        stage = item['stage']
        row = json.loads(read_file(helper.OUT / 'stages' / (stage + '.json'))[1])
        require(row['stage'] == stage and row['passed'] is True and not row['errors']
                and row['validation'] == item['validation'], 'Completed stage receipt differs')
        command = row['command']
        require(command['returncode'] == 0 and command['timed_out'] is False
                and command['launch_error'] is None, 'Original completed command did not pass')
        for name in ('stdout', 'stderr'):
            record = command[name]
            path = Path(record['path'])
            require(path.is_relative_to(helper.OUT), 'Command output outside original namespace')
            actual, _ = read_file(path, content=False)
            require({key: actual[key] for key in ('bytes', 'sha256')} ==
                    {key: record[key] for key in ('bytes', 'sha256')}, 'Original raw output changed')
        completed[stage] = row
    node_raw = read_file(helper.OUT / 'node-initialization/result.json')[1]
    require(len(node_raw) == 1127504 and hashlib.sha256(node_raw).hexdigest() ==
            '74561083db071eee18f9fa93c77b2825c3a7f6c6e347925ea246fc0977a10dfc',
            'Original completed Node-initialization receipt differs')
    node = json.loads(node_raw)
    require(node['status'] == 'PASS' and node['original_tests_per_profile'] == 5
            and node['actual_cli_invocations'] == 8 and node['actual_cargo_artifacts'] == 6
            and node['whole_node_qualified'] is False and node['production_activation'] is False,
            'Node initialization scope differs')
    elfs = json.loads(read_file(helper.OUT / 'original-elf-identities.json')[1])
    require(set(elfs) == {mode + '/' + role for mode in ('default', 'selected')
                         for role in ('ordinary', 'unit', 'integration')}, 'Actual six Node ELF roster differs')
    artifact_checks = {}
    for role, item in sorted(elfs.items()):
        copies = {}
        for kind, key, base in (('capture', 'path', helper.OUT), ('cargo', 'cargo_path', helper.TARGET)):
            path = Path(item[key])
            require(path.is_relative_to(base), 'Node artifact outside original V3 namespace')
            pin, _ = read_file(path, content=False)
            require({key: pin[key] for key in ('bytes', 'sha256')} == item['identity'],
                    'Actual Node artifact differs: ' + role + '/' + kind)
            copies[kind] = dict(pin, path=str(path))
        artifact_checks[role] = copies
    observations = {}
    for name in ('summary.json', 'sources.after.json', 'cli-elf-identities.json'):
        path = helper.OUT / name
        try:
            path.lstat()
        except FileNotFoundError:
            observations[name] = {'state': 'absent_at_observation'}
        else:
            pin, _ = read_file(path, content=False)
            observations[name] = dict(pin, state='present')
    # No fabricated final summary or post-run guard is written inside the original output.
    included, excluded, payloads = {}, {}, {}
    for prefix, directory in (('qualification', helper.OUT), ('controller', helper.CONTROL)):
        require(directory.is_dir() and directory.resolve() == directory, 'Canonical original root required')
        for path in sorted(directory.rglob('*')):
            if path.is_dir() and not path.is_symlink():
                continue
            relative = path.relative_to(directory).as_posix()
            name = prefix + '/' + relative
            reason = None
            if prefix == 'qualification' and (path.suffix == '.elf' or relative == 'standalone/rust-boundary-tests'):
                reason = 'Actual native binary retained at original desktop path; complete identity recorded'
            elif prefix == 'qualification' and path.name.endswith('.index.raw'):
                reason = 'Large complete original index retained on desktop; complete identity recorded'
            elif prefix == 'qualification' and relative.startswith('standalone/historical-original-source-root/'):
                reason = 'Exact historical materialization retained on desktop; original identity receipts included'
            pin, raw = read_file(path, content=reason is None)
            record = dict(pin, original_path=str(path))
            if reason:
                excluded[name] = dict(record, reason=reason)
            else:
                included[name], payloads[name] = record, raw
    for name, path in (('status.json', args.runtime_status), ('stdout.raw', args.runtime_stdout),
                       ('stderr.raw', args.runtime_stderr), ('archive_helpers.py', args.helpers),
                       ('archive_cancelled.py', Path(__file__).resolve())):
        pin, raw = read_file(path)
        included['runtime/' + name] = dict(pin, original_path=str(path))
        payloads['runtime/' + name] = raw
    for name, record in {**included, **excluded}.items():
        actual, _ = read_file(Path(record['original_path']), content=False)
        require(actual == {key: record[key] for key in ('bytes', 'sha256', 'mode')},
                'Original evidence changed while preserving: ' + name)
    for role, copies in artifact_checks.items():
        for kind, record in copies.items():
            actual, _ = read_file(Path(record['path']), content=False)
            require(actual == {key: record[key] for key in ('bytes', 'sha256', 'mode')},
                    'Actual Node artifact changed: ' + role + '/' + kind)
    git_after = helper.git_state()
    require(git_after == git_before and helper.sources_now(before['files']) == sources_before,
            'Source changed during read-only post-cancellation preservation')
    manifest = {
        'schema': 'chain-cli-native-cancelled-evidence-transfer-v1', 'source_commit': helper.CODE,
        'original_job': helper.JOB, 'original_runtime_status': 'CANCELLED', 'original_exit_code': -15,
        'runtime_cancel_cause_established': False, 'project_cancel_command_sent_by_archiver': False,
        'original_planned_stage_count': 23, 'completed_stage_count': 10,
        'completed_stage_names': [row['stage'] for row in returned],
        'stages_without_completed_result': plan['stages'][10:],
        'completed_prefix_command_receipts_checked': True, 'complete_native_qualification': False,
        'new_cli_qualification_completed': False, 'known_node_initialization_artifacts': artifact_checks,
        'current_capture_count_observed': 6, 'current_cargo_count_observed': 6,
        'original_final_artifact_observations': observations,
        'source_count_observed': len(sources_before), 'source_git_before_archival': git_before,
        'source_git_after_archival': git_after, 'post_cancellation_observation_matches_admitted_C': True,
        'this_is_not_the_missing_original_final_guard': True,
        'included_files': included, 'excluded_files': excluded,
        'included_count': len(included), 'excluded_count': len(excluded),
        'included_bytes': sum(x['bytes'] for x in included.values()),
        'excluded_bytes': sum(x['bytes'] for x in excluded.values()),
        'historical_a_continuous_physical_preservation': False,
        'historical_a_available_elf_count_in_original_fixed_observation': 0,
        'historical_a_missing_paths_in_original_fixed_observation': 12,
        'tests_executed_by_archiver': 0, 'project_code_executed_by_archiver': False,
        'repository_modified_by_archiver': False, 'research_targets_executed': 0,
        'all_repository_source_bytes_archived': False,
    }
    dest.mkdir(mode=0o700)
    manifest_pin = helper.write_json(dest / 'transfer-manifest.json', manifest)
    payloads['transfer-manifest.json'] = (dest / 'transfer-manifest.json').read_bytes()
    archive = dest / 'native-cli-v3-cancelled.tar.gz'
    with archive.open('xb') as target:
        with gzip.GzipFile(fileobj=target, mode='wb', filename='', mtime=0) as gz:
            with tarfile.open(fileobj=gz, mode='w', format=tarfile.PAX_FORMAT) as tar:
                for name, raw in sorted(payloads.items()):
                    item = tarfile.TarInfo(name)
                    item.size = len(raw)
                    item.mode = included[name]['mode'] if name in included else 0o644
                    item.mtime = 0
                    tar.addfile(item, io.BytesIO(raw))
    archive_pin, _ = read_file(archive, content=False)
    result = {'schema': 'chain-cli-native-cancelled-transfer-result-v1',
              'archive': dict(archive_pin, remote_path=str(archive)),
              'manifest': dict(manifest_pin, remote_path=str(dest / 'transfer-manifest.json')),
              'original_runtime_status': 'CANCELLED', 'completed_stages': 10, 'planned_stages': 23,
              'full_native_pass': False, 'new_tests_executed': 0,
              'included_files': len(included), 'excluded_files': len(excluded),
              'source_and_evidence_unchanged_during_preservation': True}
    helper.write_json(dest / 'transfer-result.json', result)
    print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
