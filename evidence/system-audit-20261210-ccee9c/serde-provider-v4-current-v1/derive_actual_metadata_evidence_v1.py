#!/usr/bin/env python3
"""Derive a V4-compatible receipt from reviewed actual input-A observations.

This external tool never runs Cargo, Git, a project command or a network request.
It preserves original bytes and emits only a new external candidate namespace.
Root separately reviews the actual staged map and performs any source adoption.
"""
from __future__ import annotations
import argparse
import datetime
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import stat
import sys
from types import ModuleType

PREFIX = 'evidence/system-audit-20261210-ccee9c/serde-provider-v4-current-v1'
BASE = '16238e5c278b7b011e140877d6c76998d520186c'
RUNNER_SHA = '2e043c58e4cfed64b4c6666e57128129919ef4d016fd36eaea03ef92c666d875'
CHECKER_SHA = '57c13d38906aa3913ea2eb9d37d46af92ea8a56fba3b3df95bf8c929eba47776'
PLAN_SHA = 'c0c796fbad206f4ccd5c36d7ea0479e79148f3b90e2d78d006487c78d6670901'
LOCK_SHA = '97ff9661eb8b3285221cecd698dcd41faddc32234b230a6c8ed15028df42446c'
FUZZ_LOCK_SHA = '0399dbce281567af88d8836efa5d638f175bede7d685b8f793cfba2590bdf034'
CACHE_SHA = 'b01a2b3bde851931427269bdb97e1f8cea7e945d328eebd116580416d56e8402'
CARGO = '/Users/qianqi/.rustup/toolchains/1.95.0-aarch64-apple-darwin/bin/cargo'
RUSTC = '/Users/qianqi/.rustup/toolchains/1.95.0-aarch64-apple-darwin/bin/rustc'
TOOLS = {CARGO: (31232696, 'c512bff73c86143b557463f021d0c3d5b0490d97d65040ba59ea2b3427784758'),
         RUSTC: (412504, 'b829b733131d4e1673eeebd1f34d06ae1e9ff4977b051313cf42e2a9e79ecf1c')}
ARGV = [CARGO, 'metadata', '--locked', '--offline', '--manifest-path', 'trillionnium/Cargo.toml',
        '--format-version', '1', '--filter-platform', 'aarch64-apple-darwin']
ARTIFACTS = frozenset(('input-a-commit-result.json', 'source-inventory.json', 'executed-runner.py',
    'index-before.bin', 'normal-flags-before.bin', 'stored-flags-before.bin', 'refs-before.raw',
    'SOURCE_BEFORE.json', 'original-preflight.stdout', 'original-preflight.stderr',
    'original-preflight.receipt.json', 'CACHE_PREPARATION.json', 'ENVIRONMENT.json',
    'native-default-filtered-metadata.stdout', 'native-default-filtered-metadata.stderr',
    'native-default-filtered-metadata.receipt.json', 'METADATA_GRAPH_OBSERVATION.json',
    'metadata.json.gz', 'SOURCE_AFTER.json', 'RESULT.json', 'events.jsonl'))
EXTERNAL_ONLY = frozenset(('index-before.bin', 'normal-flags-before.bin',
                           'stored-flags-before.bin', 'refs-before.raw'))
PRESERVED = ('config/pon/pq-cross-branch-corpus-v1.json', 'scripts/ci/check_pq_research_integration.py',
    'scripts/ci/test_pq_research_integration.py', 'scripts/ci/pq_source_reader.py',
    'config/pon/pq-corpus-current-source-v2.json', 'scripts/ci/pq_corpus_current_v2.py',
    'scripts/ci/test_pq_corpus_current_v2.py')
OLD_PREFIX = 'evidence/system-audit-20261210-6e512/provider-v4-source33e8-v1/'
OLD_FIVE = tuple(OLD_PREFIX + p for p in ('native-metadata.original.json.gz',
    'native-metadata-locked.original.receipt.json', 'metadata-source-inputs.original.json',
    'metadata-job05-terminal.original-payload.json', 'metadata-correspondence.receipt.json'))


def need(value, reason):
    if not value:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def strict_json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, 'duplicate JSON key')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError('nonfinite JSON')))


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + '\n').encode()


def relative(value):
    need(isinstance(value, str) and bool(value) and not PurePosixPath(value).is_absolute()
         and all(x not in ('', '.', '..') for x in value.split('/')), 'noncanonical relative path')
    return value


def absolute(value):
    need(isinstance(value, str) and PurePosixPath(value).is_absolute()
         and str(PurePosixPath(value)) == value and '..' not in PurePosixPath(value).parts,
         'noncanonical absolute recorded path')
    return value


def hex_id(value, size):
    need(isinstance(value, str) and re.fullmatch('[0-9a-f]{' + str(size) + '}', value)
         and set(value) != {'0'}, 'explicit complete reviewed identity required')
    return value


def read(path, cap=64 * 1024 * 1024):
    need(path.is_absolute() and path.resolve(strict=True) == path, 'canonical regular input required')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        first = os.fstat(fd)
        ident = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        need(stat.S_ISREG(first.st_mode) and first.st_nlink == 1 and first.st_size <= cap, 'input type/size')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            raw = stream.read(cap + 1)
        need(len(raw) == first.st_size and ident(first) == ident(os.fstat(fd)) == ident(path.lstat()),
             'input changed while reading')
        return raw, ident(first)
    finally:
        os.close(fd)


def original_payload(raw):
    wrapper = strict_json(raw)
    need(set(wrapper) <= {'content', 'structuredContent', 'isError'} and wrapper.get('isError') is False
         and wrapper.get('structuredContent') is None and len(wrapper['content']) == 1,
         'retain a single complete original successful h tool wrapper')
    item = wrapper['content'][0]
    need(set(item) == {'type', 'text'} and item['type'] == 'text' and isinstance(item['text'], str),
         'original h JSON-text payload required')
    payload_raw = item['text'].encode('utf-8')
    return strict_json(payload_raw), payload_raw


def complete_stream(row):
    need(row['offset'] == 0 and row['eof'] is True and row['next_offset'] == row['size']
         and type(row['size']) is int and 0 <= row['size'] <= 16384, 'complete bounded original h stream required')
    raw = bytes.fromhex(row['bytes_hex'])
    need(len(raw) == row['size'] and raw.decode('utf-8') == row['text'], 'h raw/text stream correspondence')
    return raw


def launch_arguments(command, runner):
    tokens = shlex.split(command, posix=True)
    if tokens and tokens[0] == 'exec':
        tokens = tokens[1:]
    need(tokens[:3] == ['/opt/homebrew/bin/python3', '-B', runner], 'exact reviewed Python runner launch required')
    rest = tokens[3:]
    need(len(rest) == 24, 'one exact runner invocation with twelve explicit options required')
    result = {}
    for key, value in zip(rest[::2], rest[1::2]):
        need(key.startswith('--') and key not in result, 'duplicate or non-option launch argument')
        result[key] = value
    need(set(result) == {'--repo', '--input-a-result', '--inventory', '--package', '--apply-primitives',
         '--cache-manifest', '--out', '--tmpdir', '--expected-head', '--expected-tree',
         '--input-a-result-sha256', '--inventory-sha256'}, 'runner launch option domain differs')
    for key in ('--repo', '--input-a-result', '--inventory', '--package', '--apply-primitives',
                '--cache-manifest', '--out', '--tmpdir'):
        absolute(result[key])
    return result


def pointer(document, value):
    need(value.startswith('/'), 'exact nonempty JSON pointer required')
    for item in value.split('/')[1:]:
        key = item.replace('~1', '/').replace('~0', '~')
        document = document[int(key)] if isinstance(document, list) else document[key]
    return document


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('observation-dir', 'h-launch', 'h-terminal', 'h-read', 'reviewed-plan', 'native-lock', 'checker', 'out'):
        p.add_argument('--' + name, type=Path, required=True)
    for name in ('approved-result-sha256', 'approved-artifact-manifest-sha256', 'approved-h-launch-sha256',
                 'approved-h-terminal-sha256', 'approved-h-read-sha256', 'expected-input-a-result-sha256',
                 'expected-inventory-sha256', 'expected-commit', 'expected-tree', 'expected-job-id',
                 'expected-request-key', 'expected-runner-path', 'expected-observation-root'):
        p.add_argument('--' + name, required=True)
    args = p.parse_args()
    need(__debug__, 'optimized execution not admitted')
    for name, value in vars(args).items():
        if name.endswith('_sha256'):
            hex_id(value, 64)
    hex_id(args.expected_commit, 40); hex_id(args.expected_tree, 40)
    need(args.expected_commit != BASE, 'actual later input A is required')
    absolute(args.expected_runner_path); absolute(args.expected_observation_root)
    need(re.fullmatch(r'[a-z0-9]+-[a-z0-9]+-[a-z0-9]+', args.expected_job_id)
         and args.expected_request_key and not any(c.isspace() for c in args.expected_request_key), 'explicit original task identity')
    need(args.observation_dir.resolve(strict=True) == args.observation_dir
         and args.out.is_absolute() and args.out.parent.resolve(strict=True) == args.out.parent,
         'canonical observation and output roots required')
    need(not args.out.is_relative_to(args.observation_dir), 'output must be outside original observations')
    for ancestor in (args.out.parent, *args.out.parent.parents):
        need(not os.path.lexists(ancestor / '.git'), 'candidate output cannot be inside a Git worktree')
    args.out.mkdir(mode=0o700, exist_ok=False)
    external = {}; staged = {}; failure = None; produced = []; fields = None

    def observe(path, expected=None, cap=64 * 1024 * 1024):
        raw, identity = read(path, cap)
        need(expected is None or sha(raw) == expected, 'reviewed original digest differs: ' + path.name)
        external[path] = (raw, identity)
        return raw

    def put(name, raw):
        relative(name); target = args.out / name
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        need(target.parent.resolve(strict=True) == target.parent, 'output parent alias')
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            with os.fdopen(fd, 'wb', closefd=False) as stream:
                stream.write(raw); stream.flush(); os.fsync(fd)
        finally:
            os.close(fd)
        need(read(target)[0] == raw, 'new output readback differs')
        produced.append({'path': name, 'bytes': len(raw), 'sha256': sha(raw)})

    try:
        self_raw = observe(Path(__file__).absolute(), cap=128 * 1024)
        plan = strict_json(observe(args.reviewed_plan, PLAN_SHA, 128 * 1024))
        checker_raw = observe(args.checker, CHECKER_SHA, 128 * 1024)
        lock_raw = observe(args.native_lock, LOCK_SHA, 4 * 1024 * 1024)
        manifest_raw = observe(args.observation_dir / 'ARTIFACT_MANIFEST.json', args.approved_artifact_manifest_sha256, 128 * 1024)
        manifest = strict_json(manifest_raw); rows = {r['path']: r for r in manifest['files']}
        need(manifest['schema'] == 'trnm-serde-actual-metadata-original-artifacts-v1'
             and set(rows) == ARTIFACTS and len(rows) == len(manifest['files'])
             and manifest['excluded_directories'] == ['cargo-home', 'unused-metadata-target']
             and manifest['qualification_granted'] is False, 'exact complete runner artifact manifest required')
        originals = {}
        for name, row in rows.items():
            raw = observe(args.observation_dir / relative(name), row['sha256'])
            need(len(raw) == row['bytes'], 'original artifact length differs')
            originals[name] = raw
        need(sum(map(len, originals.values())) <= 128 * 1024 * 1024, 'original artifact total byte cap')
        need(sha(originals['RESULT.json']) == args.approved_result_sha256
             and sha(originals['executed-runner.py']) == RUNNER_SHA, 'actual accepted runner/result required')
        result = strict_json(originals['RESULT.json']); before = strict_json(originals['SOURCE_BEFORE.json'])
        after = strict_json(originals['SOURCE_AFTER.json']); actual = strict_json(originals['input-a-commit-result.json'])
        inventory = strict_json(originals['source-inventory.json']); env = strict_json(originals['ENVIRONMENT.json'])
        need(result['schema'] == 'trnm-serde-actual-input-A-filtered-metadata-result-v1'
             and result['result'] == 'RECORDED_METADATA_SOURCE_OBSERVATION' and result['helper_sha256'] == RUNNER_SHA
             and result['source_commit'] == result['expected_source_commit'] == args.expected_commit
             and result['source_tree'] == result['expected_source_tree'] == args.expected_tree
             and result['input_commit_parent'] == BASE and result['metadata_attempts'] == result['requested_metadata_commands'] == 1
             and result['failure'] is None and result['final_guard_error'] is None
             and result['source_index_flags_refs_unchanged'] is True and result['before'] == result['after'] == before == after,
             'successful actual single metadata observation with complete source continuity required')
        for key in ('actual_provider_receipt_adapter_created', 'current_provider_gate_passed', 'native_build_or_test_executed',
                    'lock_update_or_generation_executed', 'global_cargo_cache_written', 'automatic_retry', 'production_authority'):
            need(result[key] is False, 'unreviewed execution or qualification: ' + key)
        need(sha(originals['input-a-commit-result.json']) == result['actual_input_commit_receipt_sha256'] == args.expected_input_a_result_sha256
             and sha(originals['source-inventory.json']) == result['source_inventory_sha256'] == args.expected_inventory_sha256,
             'actual A result/inventory original identity differs')
        need(actual['schema'] == 'trnm-serde-source-input-actual-commit-v1' and actual['status'] == 'COMMITTED_INPUT_ONLY'
             and actual['source_commit'] == args.expected_commit and actual['expected_source_tree'] == args.expected_tree
             and actual['base_commit'] == BASE and actual['source_inventory_sha256'] == args.expected_inventory_sha256
             and actual['failure'] is None and actual['final_guard_error'] is None,
             'actual committed input A receipt differs')
        for key in ('current_provider_gate_passed', 'metadata_executed', 'production_authority'):
            need(actual[key] is False, 'input A was not an unpublished input-only observation')
        source_rows = {relative(r['path']): r for r in inventory['files']}
        need(inventory['schema'] == 'trnm-serde-input-a-materialized-source-inventory-v1'
             and inventory['source_commit'] == args.expected_commit and inventory['source_tree'] == args.expected_tree
             and len(source_rows) == len(inventory['files']) == inventory['source_paths'] == before['materialized_sources']
             and inventory['absent_tracked_paths'] == before['absent_tracked_paths']
             and inventory['tracked_entries'] == before['tracked_entries']
             and len(source_rows) + before['absent_tracked_paths'] == before['tracked_entries']
             and inventory['full_tracked_worktree_materialized'] is False and inventory['production_authority'] is False,
             'actual dynamic materialized inventory correspondence differs')
        for key in ('materialized_identity_sha256', 'index_sha256', 'normal_flags_sha256', 'stored_flags_sha256', 'refs_sha256'):
            need(before[key] == actual['after'][key], 'input A to metadata guard differs: ' + key)
        need(before['source_commit'] == args.expected_commit and before['source_tree'] == args.expected_tree
             and before['parent'] == BASE and before['full_tracked_worktree_materialized'] is False,
             'original source identity differs')
        root = absolute(before['source_root']); need(root == result['source_root'], 'original source root differs')
        need(not args.out.is_relative_to(Path(root)), 'cannot write evidence inside actual Git source')
        for name, field in (('index-before.bin', 'index_sha256'), ('normal-flags-before.bin', 'normal_flags_sha256'),
                            ('stored-flags-before.bin', 'stored_flags_sha256'), ('refs-before.raw', 'refs_sha256')):
            need(sha(originals[name]) == before[field], 'original raw index/flag/ref record differs')
        native = {r['path']: r for r in plan['native_input_paths28']}
        need(len(native) == 28 and set(before['input_sha256']) == set(native), 'complete original native28 domain required')
        for name, row in native.items():
            need(before['input_sha256'][name] == source_rows[name]['sha256'] == row['candidate_sha256']
                 and source_rows[name]['bytes'] == row['candidate_bytes'], 'actual native28 input differs: ' + name)
        need(source_rows['tests/fuzz/Cargo.lock']['sha256'] == FUZZ_LOCK_SHA, 'actual independent fuzz lock differs')
        meta_receipt = strict_json(originals['native-default-filtered-metadata.receipt.json'])
        preflight = strict_json(originals['original-preflight.receipt.json'])
        need(result['commands'] == [preflight, meta_receipt], 'exact two original command records required')
        for row, label, argv, cap in ((preflight, 'original-preflight', ['bash', 'scripts/project-preflight.sh', '--dev'], 120),
                                     (meta_receipt, 'native-default-filtered-metadata', ARGV, 180)):
            need(row['label'] == label and row['argv'] == argv and row['cwd'] == root and row['status'] == 'SUCCESS'
                 and type(row['exit_code']) is int and row['exit_code'] == 0 and row['timeout'] is False
                 and row['timeout_seconds'] == cap and row['elapsed_seconds'] >= 0, 'original command identity/result differs')
            need(datetime.datetime.fromisoformat(row['started_at_utc']) <= datetime.datetime.fromisoformat(row['finished_at_utc']),
                 'original command time order differs')
            for stream in ('stdout', 'stderr'):
                raw = originals[label + '.' + stream]
                need(row[stream] == {'path': label + '.' + stream, 'bytes': len(raw), 'sha256': sha(raw)}, 'original command raw stream differs')
        need(result['cache_prepared'] is True and env['network_requested'] is False
             and env['platform']['system'] == 'Darwin' and env['platform']['machine'] == 'arm64', 'actual platform/network differs')
        for name, (size, digest) in TOOLS.items():
            need(env['tools'][name]['bytes'] == size and env['tools'][name]['sha256'] == digest, 'original tool identity differs')
        for key in ('original_cache', 'fresh_cache_immutable_inputs'):
            need(result['cache_after'][key] == {'files': 319, 'manifest_sha256': CACHE_SHA, 'immutable_inputs_equal': True},
                 'private immutable cache correspondence differs')
        cache = strict_json(originals['CACHE_PREPARATION.json'])
        need(cache['input_manifest_sha256'] == CACHE_SHA and cache['files_copied'] == 319
             and cache['bytes_copied'] == 49917141 and cache['credentials_copied'] is False
             and cache['unpacked_sources_copied'] is False and cache['manual_cargo_ok_created'] is False
             and cache['global_cache_written'] is False
             and cache['fresh_private_cargo_home'] == env['cargo_environment']['CARGO_HOME'],
             'original cache preparation disagrees with execution environment')
        runtime = {}
        for name in ('launch', 'terminal', 'read'):
            raw = observe(getattr(args, 'h_' + name), getattr(args, 'approved_h_' + name + '_sha256'), 256 * 1024)
            value, payload_raw = original_payload(raw); runtime[name] = value
            staged[PREFIX + '/runtime/h-' + name + '.original-tool.json'] = raw
            staged[PREFIX + '/runtime/h-' + name + '.original-payload.json'] = payload_raw
        launch, terminal, logged = (runtime[k] for k in ('launch', 'terminal', 'read'))
        job = launch['job']
        need(launch['audit_recorded'] is True and launch['reused'] is False and launch['local_record_pending'] is False
             and launch['launch']['ok'] is True and job['launch_state'] == 'launched' and job['launch_error'] is None
             and job['host'] == 'mac' and job['id'] == terminal['job_id'] == logged['job_id'] == args.expected_job_id
             and job['idempotency_key'] == args.expected_request_key and job['executable'] == '/bin/sh'
             and len(job['args']) == 2 and job['args'][0] == '-c', 'one original successful h launch/job identity required')
        hex_id(job['request_digest'], 64)
        options = launch_arguments(job['args'][1], args.expected_runner_path)
        expected = {'--repo': root, '--out': args.expected_observation_root, '--expected-head': args.expected_commit,
                    '--expected-tree': args.expected_tree, '--input-a-result-sha256': args.expected_input_a_result_sha256,
                    '--inventory-sha256': args.expected_inventory_sha256}
        need(all(options[k] == value for k, value in expected.items()), 'original launch differs from actual observed source/control inputs')
        need(env['cargo_environment']['CARGO_HOME'] == args.expected_observation_root + '/cargo-home'
             and env['cargo_environment']['CARGO_TARGET_DIR'] == args.expected_observation_root + '/unused-metadata-target',
             'metadata output/cache belongs to a different launch')
        need(terminal['audit_recorded'] is True and terminal['automatic_retry'] is False and terminal['cancelled'] is False
             and type(terminal['exit_code']) is int and terminal['exit_code'] == 0 and terminal['timed_out'] is False
             and terminal['state'] == 'succeeded' and terminal['output_complete'] is True and terminal['output_durable'] is True
             and terminal['terminal_publication_confirmed'] is True and terminal['terminal_publication_protocol'] == 1
             and terminal['at_unix_ms'] >= job['created_unix_ms'] and logged['audit_recorded'] is True,
             'actual successful durable job terminal observation required')
        for stream in ('stdout', 'stderr'):
            raw = complete_stream(logged[stream])
            need(terminal['log_bytes'][stream] == {'seen': len(raw), 'stored': len(raw)}
                 and terminal['log_synced'][stream] is True and terminal['log_truncated'][stream] is False
                 and terminal['log_errors'][stream] is None, 'original h job stream is incomplete')
        summary = strict_json(complete_stream(logged['stdout']))
        need(summary == {k: result[k] for k in ('result', 'metadata_attempts', 'source_commit', 'failure', 'final_guard_error')}
             | {'artifact_manifest_written': True} and complete_stream(logged['stderr']) == b'',
             'actual job output does not match the retained runner result')
        raw_metadata = originals['native-default-filtered-metadata.stdout']; packed = originals['metadata.json.gz']
        need(len(packed) <= 4 * 1024 * 1024, 'original V4 gzip blob cap')
        with gzip.GzipFile(fileobj=io.BytesIO(packed)) as stream:
            unpacked = stream.read(32 * 1024 * 1024 + 1)
        need(unpacked == raw_metadata and len(raw_metadata) <= 32 * 1024 * 1024
             and packed[:4] == b'\x1f\x8b\x08\x00' and packed[4:8] == b'\0\0\0\0', 'retained original deterministic gzip differs')
        original = ModuleType('_serde_actual_original_v4_pure_functions'); original.__file__ = str(args.checker)
        exec(compile(checker_raw, original.__file__, 'exec'), original.__dict__)
        packages, graph = original.lock_graph(lock_raw); observed = original.check_metadata(raw_metadata, packages, graph)
        metadata = strict_json(raw_metadata)
        need(metadata['workspace_root'] == root + '/trillionnium'
             and metadata['target_directory'] == env['cargo_environment']['CARGO_TARGET_DIR'], 'actual metadata source/target root differs')
        observed.update(metadata_sha256=sha(raw_metadata), complete_locked_packages=len(packages),
                        node_dependency_records=sum(len(n['deps']) for n in metadata['resolve']['nodes']),
                        expanded_kind_target_records=sum(len(d['dep_kinds']) for n in metadata['resolve']['nodes'] for d in n['deps']),
                        original_checker_sha256=CHECKER_SHA, full_provider_inspect_executed=False, qualification_granted=False)
        need(observed == strict_json(originals['METADATA_GRAPH_OBSERVATION.json']) == result['graph'], 'pure graph derivation differs from original observation')
        for name, raw in originals.items():
            if name not in EXTERNAL_ONLY:
                staged[PREFIX + '/original/' + name] = raw
        staged[PREFIX + '/original/ARTIFACT_MANIFEST.json'] = manifest_raw
        command_path = PREFIX + '/original/native-default-filtered-metadata.receipt.json'
        source_path = PREFIX + '/original/SOURCE_BEFORE.json'
        mapping = {'argv': (command_path, '/argv'), 'cwd': (command_path, '/cwd'), 'exit_code': (command_path, '/exit_code'),
                   'source_root': (source_path, '/source_root'), 'source_commit': (source_path, '/source_commit'),
                   'source_tree': (source_path, '/source_tree'),
                   'platform': (PREFIX + '/runtime/h-launch.original-payload.json', '/job/host'),
                   'job_id': (PREFIX + '/runtime/h-terminal.original-payload.json', '/job_id'),
                   'metadata_sha256': (command_path, '/stdout/sha256')}
        receipt = {'schema': 'trnm-pq-source-provider-metadata-receipt-v3',
                   'adapter_kind': 'Field-for-field original JSON-pointer correspondence; actual input-A execution only.',
                   'input_sha256': dict(before['input_sha256']), 'original_bindings': {}}
        for key, (path, point) in mapping.items():
            receipt[key] = pointer(strict_json(staged[path]), point)
            receipt['original_bindings'][key] = {'path': path, 'sha256': sha(staged[path]), 'json_pointer': point}
        need(receipt['metadata_sha256'] == sha(raw_metadata), 'derived receipt metadata identity differs')
        receipt_path = PREFIX + '/metadata-correspondence.receipt.json'; staged[receipt_path] = encoded(receipt)
        fields = {'schema': 'trnm-serde-provider-v4-observed-config-field-updates-v1',
                  'scope': 'Only these semantic fields; actual reviewed_changes/content map/inventory remain a separate real Git stage.',
                  'source_commit_A': args.expected_commit, 'source_tree_A': args.expected_tree,
                  'replace_fields': {
                    'metadata': {'gzip_path': PREFIX + '/original/metadata.json.gz', 'gzip_sha256': sha(packed),
                                 'raw_bytes': len(raw_metadata), 'raw_sha256': sha(raw_metadata), 'platform': receipt['platform'],
                                 'receipt_path': receipt_path, 'receipt_sha256': sha(staged[receipt_path]), 'target': 'aarch64-apple-darwin'},
                    'lock': {'sha256': sha(lock_raw), 'packages': len(packages), 'graph_sha256': sha(original.canonical(graph))},
                    'reviewed_source_basis': {'commit': args.expected_commit, 'tree': args.expected_tree,
                        'native_execution_not_inferred': True, 'native_metadata_source_commit': args.expected_commit,
                        'native_metadata_source_tree': args.expected_tree},
                    'independent_fuzz_lock': {'sha256': source_rows['tests/fuzz/Cargo.lock']['sha256'],
                        'source_commit': args.expected_commit, 'original_result_path': PREFIX + '/original/input-a-commit-result.json',
                        'fuzz_code_executed': False, 'v4_checks_fuzz_lock_content_identity_only': True}},
                  'old_metadata_five_paths_must_remain_unchanged': list(OLD_FIVE),
                  'historical_seven_paths_must_remain_unchanged': list(PRESERVED),
                  'qualification_fields_must_remain_unchanged': True, 'candidate_content_map_generated': False,
                  'actual_provider_inspect_executed': False, 'production_authority': False}
        provenance = {'schema': 'trnm-serde-current-metadata-evidence-derivation-v1',
            'result': 'DERIVED_FOR_REVIEW', 'actual_input_commit': args.expected_commit, 'actual_input_tree': args.expected_tree,
            'original_job_id': args.expected_job_id, 'original_request_key': args.expected_request_key,
            'original_h_launch_request_digest': job['request_digest'], 'original_observation_root': args.expected_observation_root,
            'derivation_tool_sha256': sha(self_raw), 'executed_metadata_runner_sha256': RUNNER_SHA,
            'input_A_result_sha256': args.expected_input_a_result_sha256, 'input_A_inventory_sha256': args.expected_inventory_sha256,
            'original_result_sha256': args.approved_result_sha256, 'original_artifact_manifest_sha256': sha(manifest_raw),
            'all_original_artifacts_checked': len(originals), 'retained_selected_original_artifacts': len(originals) - len(EXTERNAL_ONLY),
            'raw_index_flags_refs_retained_only_at_original_execution_root': sorted(EXTERNAL_ONLY),
            'native_manifest_and_lock_inputs': 28, 'actual_materialized_source_count': inventory['source_paths'],
            'actual_absent_tracked_count': inventory['absent_tracked_paths'], 'actual_tracked_count': inventory['tracked_entries'],
            'protected_old_five_and_historical_seven_not_written': list((*OLD_FIVE, *PRESERVED)),
            'protected_files_sparsity_not_treated_as_missing_Git_objects': True,
            'full_tracked_worktree_materialized': False, 'current_provider_gate_passed': False, 'evidence_committed': False,
            'previous_four_unfiltered_assembly_graphs_used': False, 'native_or_fuzz_build_or_test_inferred': False,
            'independent_binary_or_remote_attestation': False, 'qualification_granted': False, 'production_authority': False}
        staged[PREFIX + '/DERIVATION.json'] = encoded(provenance)
        staged[PREFIX + '/derive_actual_metadata_evidence_v1.py'] = self_raw
        need(all(name.startswith(PREFIX + '/') for name in staged) and not set(staged) & set((*OLD_FIVE, *PRESERVED)),
             'only new evidence namespace may be emitted')
        need(sum(map(len, staged.values())) <= 128 * 1024 * 1024, 'derived evidence total byte cap')
        for path, (raw, identity) in external.items():
            need(read(path) == (raw, identity), 'original input changed before evidence emission')
        for name, raw in sorted(staged.items()):
            put('candidate/' + name, raw)
        put('CONFIG_FIELD_UPDATES.json', encoded(fields))
        put('EVIDENCE_MANIFEST.json', encoded({'schema': 'trnm-serde-current-metadata-candidate-files-v1',
            'files': [{'path': name, 'bytes': len(raw), 'sha256': sha(raw),
                       'git_blob': hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()}
                      for name, raw in sorted(staged.items())], 'all_mode': '100644',
            'current_provider_gate_passed': False, 'source_map_generated': False, 'production_authority': False}))
        for path, (raw, identity) in external.items():
            need(read(path) == (raw, identity), 'original input changed after evidence emission')
    except BaseException as error:
        failure = type(error).__name__ + ': ' + str(error)
    result = {'schema': 'trnm-serde-current-metadata-external-derivation-result-v1',
              'result': 'CANDIDATE_READY_FOR_REVIEW' if failure is None else 'REFUSE',
              'failure': failure, 'produced_files': produced, 'source_commit_expected': args.expected_commit,
              'source_tree_expected': args.expected_tree, 'job_id_expected': args.expected_job_id,
              'source_or_index_or_refs_written': False, 'Cargo_or_project_commands_executed': False,
              'source_map_generated': False, 'qualification_granted': False, 'production_authority': False}
    put('DERIVATION_RESULT.json', encoded(result))
    print(json.dumps({k: result[k] for k in ('result', 'failure', 'source_commit_expected', 'job_id_expected')}, sort_keys=True))
    return int(failure is not None)


if __name__ == '__main__':
    raise SystemExit(main())
