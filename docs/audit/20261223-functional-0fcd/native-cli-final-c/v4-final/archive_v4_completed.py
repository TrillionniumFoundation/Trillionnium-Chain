#!/usr/bin/env python3
"""Archive completed fixed-C Native V4 evidence; never execute project code."""
from pathlib import Path
import argparse
import gzip
import hashlib
import io
import json
import os
import re
import stat
import subprocess
import tarfile

ROOT = Path('/home/qian-qi/chain-audit-0fcd639f67e3-20261223')
EVIDENCE = Path('/home/qian-qi/chain-audit-0fcd639f67e3-evidence-20261223')
OUT = EVIDENCE / 'final-cli-native-384220a-v4'
CONTROL = EVIDENCE / 'final-cli-native-controller-384220a-v4'
TARGET = Path('/home/qian-qi/chain-audit-0fcd639f67e3-cli-native-384220a-v4-target')
DEST = EVIDENCE / 'final-cli-native-384220a-v4-transfer'
CODE = '384220a665ef27bd830a0e873829c550fefea9b0'
JOB = '1a2a377ac82-d253-13d3a'
PINS = {
    'run_final_cli_native_controller.py': '2bdb5edd4663e7ffa8b471288385f9b33ae3d3f3cf7c0568e99f5534f89d8348',
    'cli_native_guards.py': '5c55f0620ed3e84c9254d8ac175387c30b59771f66a0af79c5cb030c7a200aa7',
    'reference/a-artifact-inventory.json': '16095d060ac506c80197d3fab0224537bfec0949408b7a0b5439a5c31333d09a',
    'reference/a-original-elf-identities.json': '6963cea144cf3bd3d9fd1e0e5d66eb911881a7096313f4032743188096117d73',
    'prepared-inputs/source-manifest.json': '52ddb48554f0152f49e778c41d12fa4b79dbc2fa88e5821927526fe352674a00',
    'prepared-inputs/audit-additions.json': '99b07ccb55ddf79131f128a1829781ad63a25deca8a5b4286362c158d9e0b0c9',
}
CLI_NAMES = {
    'cli_bep52_fetches_complete_version_then_cache_only_still_reads_all_content',
    'cli_bep52_rejects_all_owner_inputs_before_cache_open_or_dial',
    'cli_bep52_one_connection_budget_covers_all_members_and_reports_failure',
    'cli_bep52_refused_endpoint_and_retry_share_the_release_reservation',
    'cli_bep52_metadata_only_cache_cannot_produce_a_completion_marker',
    'cli_bep52_publication_race_preserves_owner_file_and_completed_readback',
    'cli_bep52_bounds_descriptor_io_deadline_and_refuses_existing_marker',
}


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def stable_fields(value):
    return tuple(getattr(value, name) for name in (
        'st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))


def read_file(path, *, content=True):
    require(path.is_absolute() and path.resolve() == path, 'Noncanonical file: ' + str(path))
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode), 'Nonregular file: ' + str(path))
    digest, pieces, total = hashlib.sha256(), [], 0
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        require(stable_fields(os.fstat(stream.fileno())) == stable_fields(before), 'File replaced on open')
        while True:
            piece = stream.read(4 * 1024 * 1024)
            if not piece:
                break
            digest.update(piece)
            total += len(piece)
            if content:
                pieces.append(piece)
        require(stable_fields(os.fstat(stream.fileno())) == stable_fields(before), 'File changed on read')
    require(total == before.st_size and stable_fields(path.lstat()) == stable_fields(before),
            'File changed after read: ' + str(path))
    pin = {'bytes': total, 'sha256': digest.hexdigest(), 'mode': stat.S_IMODE(before.st_mode)}
    return pin, b''.join(pieces) if content else None


def write_json(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True) + '\n').encode()
    with path.open('xb') as stream:
        stream.write(raw)
    return identity(raw)


def git_state():
    env = {'HOME': '/home/qian-qi', 'PATH': '/usr/bin:/bin', 'LC_ALL': 'C.UTF-8',
           'LANG': 'C.UTF-8', 'GIT_OPTIONAL_LOCKS': '0'}
    def git(*args):
        return subprocess.check_output(['/usr/bin/git', '--no-optional-locks',
                                        '--no-replace-objects', *args], cwd=ROOT, env=env, timeout=60)
    head = git('rev-parse', '--verify', 'HEAD').decode().strip()
    tracked = git('status', '--porcelain=v1', '--untracked-files=no')
    require(head == CODE and not tracked, 'Archive requires unchanged, clean fixed C')
    return {'head': head, 'index': identity(git('ls-files', '--stage', '-z')),
            'tracked_status': identity(tracked)}


def sources_now(rows):
    actual = {}
    for name, expected in sorted(rows.items()):
        relative = Path(name)
        require(not relative.is_absolute() and '..' not in relative.parts
                and relative.as_posix() == name, 'Unsafe source name')
        pin, raw = read_file(ROOT / relative)
        actual[name] = dict(identity(raw), git_blob=hashlib.sha1(
            b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest())
        require(actual[name] == expected, 'Current source differs: ' + name)
    return actual


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--runtime-status', type=Path, required=True)
    parser.add_argument('--summary-sha256', required=True)
    args = parser.parse_args()
    require(re.fullmatch('[0-9a-f]{64}', args.summary_sha256), 'Exact summary pin required')
    require(args.runtime_status.is_relative_to(EVIDENCE), 'Runtime receipt must be external evidence')
    status_pin, status_raw = read_file(args.runtime_status)
    runtime = json.loads(status_raw)
    require(runtime['job_id'] == JOB and runtime['state'] == 'succeeded' and runtime['exit_code'] == 0
            and runtime['output_complete'] is True and runtime['output_durable'] is True
            and runtime['cancelled'] is False and runtime['timed_out'] is False
            and runtime['terminal_publication_confirmed'] is True
            and runtime['terminal_publication_protocol'] == 1
            and runtime['automatic_retry'] is False
            and runtime['log_synced'] == {'stdout': True, 'stderr': True}
            and runtime['log_errors'] == {'stdout': None, 'stderr': None}
            and runtime['log_truncated'] == {'stdout': False, 'stderr': False},
            'Successful durable original runtime required')
    require(set(runtime['log_bytes']) == {'stdout', 'stderr'}, 'Both runtime streams required')
    for stream in ('stdout', 'stderr'):
        counts = runtime['log_bytes'][stream]
        require(set(counts) == {'seen', 'stored'} and type(counts['seen']) is int
                and type(counts['stored']) is int and counts['seen'] == counts['stored']
                and counts['seen'] >= 0, 'Incomplete runtime stream: ' + stream)
    require(not DEST.exists() and not DEST.is_symlink(), 'Fresh archive directory required')
    for directory in (ROOT, EVIDENCE, OUT, CONTROL, TARGET):
        require(directory.is_dir() and directory.resolve() == directory, 'Canonical existing root required')
    summary_pin, summary_raw = read_file(OUT / 'summary.json')
    require(summary_pin['sha256'] == args.summary_sha256, 'Summary differs from observed original')
    summary = json.loads(summary_raw)
    require(summary['status'] == 'PASS' and summary['all_passed'] is True and summary['complete'] is True
            and summary['code_head'] == summary['expected_head'] == CODE
            and len(summary['stages']) == summary['planned_stages'] == 23
            and not summary['failed_stages'] and not summary['not_run_stages']
            and summary['actual_new_node_elfs'] == 6 and summary['actual_new_cli_elfs'] == 2
            and summary['cli_functional_methods_passed'] == 7, 'Completed exact C Native scope required')
    require(summary['historical_a_continuous_physical_preservation'] is False
            and summary['available_elf_count'] == 0 and summary['missing_paths'] == 12
            and summary['available_elf_count_scope'] == 'historical_A_receipt_paths'
            and summary['original_receipts_retained'] is True
            and summary['historical_observation_unchanged'] is True, 'Historical A gap must remain explicit')
    before = json.loads(read_file(OUT / 'sources.before.json')[1])
    after = json.loads(read_file(OUT / 'sources.after.json')[1])
    git_before = git_state()
    require(before['git'] == after['git'] == git_before and before['files'] == after['sources']
            and before['external_inputs'] == after['external_inputs']
            and before['tools'] == after['tools'] and after['unchanged_elf_count'] == 8,
            'Original source/tool/Git/current ELF interval differs')
    actual_sources = sources_now(before['files'])
    for name, pin in PINS.items():
        require(read_file(CONTROL / name)[0]['sha256'] == pin, 'Frozen controller/input differs: ' + name)
    node = json.loads(read_file(OUT / 'original-elf-identities.json')[1])
    cli = json.loads(read_file(OUT / 'cli-elf-identities.json')[1])
    require(set(node) == {mode + '/' + role for mode in ('default', 'selected')
                         for role in ('ordinary', 'unit', 'integration')}
            and set(cli) == {'cli/ordinary', 'cli/test'}, 'Current ELF roster differs')
    artifact_checks = {}
    for role, item in sorted({**node, **cli}.items()):
        observed = {}
        for kind, key, base in (('capture', 'path', OUT), ('cargo', 'cargo_path', TARGET)):
            path = Path(item[key])
            require(path.is_relative_to(base), 'Current artifact outside dedicated namespace')
            pin, _ = read_file(path, content=False)
            require({k: pin[k] for k in ('bytes', 'sha256')} == item['identity'],
                    'Actual current artifact differs: ' + role + '/' + kind)
            observed[kind] = dict(pin, path=str(path))
        artifact_checks[role] = observed
    stage_names = [row['stage'] for row in summary['stages']]
    require(len(set(stage_names)) == 23, 'Duplicate stage')
    for row in summary['stages']:
        require(row['passed'] is True and not row['errors'], 'Failed stage')
        command = row['command']
        require(command['returncode'] == 0 and not command['timed_out']
                and command['launch_error'] is None, 'Failed command')
        for stream in ('stdout', 'stderr'):
            record = command[stream]
            path = Path(record['path'])
            require(path.is_relative_to(OUT), 'Command output outside V4 directory')
            pin, raw = read_file(path)
            require({k: pin[k] for k in ('bytes', 'sha256')} ==
                    {k: record[k] for k in ('bytes', 'sha256')}, 'Raw command output changed')
            if row['stage'] == 'cli-functional-tests' and stream == 'stdout':
                text = raw.decode()
                names = re.findall(r'(?m)^test (\S+) \.\.\. ok$', text)
                require(len(names) == len(set(names)) == 7 and set(names) == CLI_NAMES,
                        'CLI actual seven-method roster differs')
                require(len(re.findall(r'(?m)^test result: ok\. 7 passed; 0 failed; 0 ignored; '
                                       r'0 measured; 0 filtered out;', text)) == 1,
                        'CLI result count differs')
    included, excluded, payloads = {}, {}, {}
    for prefix, directory in (('qualification', OUT), ('controller', CONTROL)):
        for path in sorted(directory.rglob('*')):
            if path.is_dir() and not path.is_symlink():
                continue
            relative = path.relative_to(directory).as_posix()
            archive_path = prefix + '/' + relative
            reason = None
            if prefix == 'qualification' and (path.suffix == '.elf' or relative == 'standalone/rust-boundary-tests'):
                reason = 'Actual native binary retained at original desktop path; complete identity recorded'
            elif prefix == 'qualification' and path.name.endswith('.index.raw'):
                reason = 'Large complete index retained at original desktop path; complete identity recorded'
            elif prefix == 'qualification' and relative.startswith('standalone/historical-original-source-root/'):
                reason = 'Exact historical materialization retained on desktop; original identity receipts archived'
            pin, raw = read_file(path, content=reason is None)
            entry = dict(pin, original_path=str(path))
            if reason:
                excluded[archive_path] = dict(entry, reason=reason)
            else:
                included[archive_path] = entry
                payloads[archive_path] = raw
    included['runtime/status.json'] = dict(status_pin, original_path=str(args.runtime_status))
    payloads['runtime/status.json'] = status_raw
    require(sources_now(before['files']) == actual_sources and git_state() == git_before,
            'Current source/Git changed during archive read')
    for name, entry in {**included, **excluded}.items():
        pin, _ = read_file(Path(entry['original_path']), content=False)
        require(pin == {k: entry[k] for k in ('bytes', 'sha256', 'mode')}, 'Evidence changed: ' + name)
    for role, copies in artifact_checks.items():
        for kind, entry in copies.items():
            pin, _ = read_file(Path(entry['path']), content=False)
            require(pin == {k: entry[k] for k in ('bytes', 'sha256', 'mode')},
                    'Current artifact changed during archive read: ' + role + '/' + kind)
    git_after = git_state()
    require(git_after == git_before and sources_now(before['files']) == actual_sources,
            'Current source/Git changed before final archival receipt')
    manifest = {
        'schema': 'chain-cli-native-completed-evidence-transfer-v1', 'source_commit': CODE,
        'original_job': JOB, 'original_status': 'PASS', 'original_stage_count': 23,
        'included_files': included, 'excluded_files': excluded,
        'included_count': len(included), 'excluded_count': len(excluded),
        'included_bytes': sum(x['bytes'] for x in included.values()),
        'excluded_bytes': sum(x['bytes'] for x in excluded.values()),
        'current_artifacts': artifact_checks, 'current_capture_count': 8, 'current_cargo_count': 8,
        'current_source_count': len(actual_sources), 'source_git_before': git_before,
        'source_git_after': git_after, 'source_and_evidence_interval_unchanged': True,
        'historical_a_continuous_physical_preservation': False,
        'historical_a_available_elf_count': 0, 'historical_a_missing_paths': 12,
        'tests_executed_by_archiver': 0, 'project_code_executed_by_archiver': False,
        'repository_modified_by_archiver': False, 'research_targets_executed': 0,
        'all_repository_source_bytes_archived': False,
        'scope': 'Original V4 result/logs/controller and full provenance identities; no rerun or production claim',
    }
    DEST.mkdir(mode=0o700)
    manifest_pin = write_json(DEST / 'transfer-manifest.json', manifest)
    payloads['transfer-manifest.json'] = (DEST / 'transfer-manifest.json').read_bytes()
    archive = DEST / 'native-cli-v4-final.tar.gz'
    with archive.open('xb') as target:
        with gzip.GzipFile(fileobj=target, mode='wb', filename='', mtime=0) as gz:
            with tarfile.open(fileobj=gz, mode='w', format=tarfile.PAX_FORMAT) as tar:
                for name, raw in sorted(payloads.items()):
                    entry = tarfile.TarInfo(name)
                    entry.size = len(raw)
                    entry.mode = included[name]['mode'] if name in included else 0o644
                    entry.mtime = 0
                    tar.addfile(entry, io.BytesIO(raw))
    archive_pin, _ = read_file(archive, content=False)
    result = {'schema': 'chain-cli-native-completed-transfer-result-v1',
              'archive': dict(archive_pin, remote_path=str(archive)),
              'manifest': dict(manifest_pin, remote_path=str(DEST / 'transfer-manifest.json')),
              'included_files': len(included), 'excluded_files': len(excluded),
              'current_capture_count': 8, 'current_cargo_count': 8,
              'source_and_evidence_interval_unchanged': True, 'new_tests_executed': 0}
    write_json(DEST / 'transfer-result.json', result)
    print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
