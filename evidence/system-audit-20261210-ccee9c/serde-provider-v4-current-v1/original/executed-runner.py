#!/usr/bin/env python3
"""Observe one original filtered metadata command on a real committed Serde input A.

No source/index/ref writes, build, test, update, generated lock, push or retry.
All outputs and the fresh private Cargo cache are external. This is a source
observation, not the final provider gate or a security/native qualification.
"""
from __future__ import annotations
import argparse
from collections import Counter
import datetime
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import signal
import stat
import subprocess
import sys
import time
import tomllib
from types import ModuleType

BASE = '16238e5c278b7b011e140877d6c76998d520186c'
BASE_TREE = 'dea813970dd438fa7dc7294ab042dd1029f5e6f2'
BRANCH = 'fix/chain-current-provider-native-20261210-ccee9c'
COMMON_SHA = 'fd1162f0c873146063c20ed359a5e5bc1b6fb4a8842f6aca1dca01a747b35f2f'
MANIFEST_SHA = '4723c52fc7723e3f7afb5b99fc185e96e94dceedf136a4fc88a7f3e5f496044b'
PLAN_SHA = 'c0c796fbad206f4ccd5c36d7ea0479e79148f3b90e2d78d006487c78d6670901'
APPEND_SHA = 'ba3d28f11bf7018caff7a7500506e6a79e6861718e7e088606096ccf4b13224b'
PLAN_PATH = 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md'
V4 = 'scripts/ci/check_pq_source_provider_candidate_v4.py'
V4_SHA = '57c13d38906aa3913ea2eb9d37d46af92ea8a56fba3b3df95bf8c929eba47776'
READER_SHA = 'b3eb3f23b42c012dc1a5a07daa479db5e2982b2a20006f047552c9f13e1a65cb'
CACHE_SOURCE = Path('/Users/qianqi/chain-ccee9c-serde-metadata-continuation-v1/cargo-home')
CACHE_MANIFEST_SHA = 'b01a2b3bde851931427269bdb97e1f8cea7e945d328eebd116580416d56e8402'
CARGO = '/Users/qianqi/.rustup/toolchains/1.95.0-aarch64-apple-darwin/bin/cargo'
RUSTC = '/Users/qianqi/.rustup/toolchains/1.95.0-aarch64-apple-darwin/bin/rustc'
TOOLS = {CARGO: (31232696, 'c512bff73c86143b557463f021d0c3d5b0490d97d65040ba59ea2b3427784758'),
         RUSTC: (412504, 'b829b733131d4e1673eeebd1f34d06ae1e9ff4977b051313cf42e2a9e79ecf1c')}
METADATA_ARGS = ['metadata', '--locked', '--offline', '--manifest-path', 'trillionnium/Cargo.toml',
                 '--format-version', '1', '--filter-platform', 'aarch64-apple-darwin']


def need(value, reason):
    if not value:
        raise RuntimeError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bootstrap(path):
    need(path.is_absolute() and path.resolve(strict=True) == path, 'canonical helper input required')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        first = os.fstat(fd)
        ident = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        need(stat.S_ISREG(first.st_mode) and first.st_nlink == 1 and first.st_size <= 128 * 1024,
             'helper type/size differs')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            raw = stream.read(128 * 1024 + 1)
        need(len(raw) == first.st_size and ident(first) == ident(os.fstat(fd)) == ident(path.lstat()),
             'helper changed during read')
        return raw
    finally:
        os.close(fd)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('repo', 'input-a-result', 'inventory', 'package', 'apply-primitives',
                 'cache-manifest', 'out', 'tmpdir'):
        parser.add_argument('--' + name, type=Path, required=True)
    for name in ('expected-head', 'expected-tree', 'input-a-result-sha256', 'inventory-sha256'):
        parser.add_argument('--' + name, required=True)
    args = parser.parse_args()
    need(__debug__ and all(re.fullmatch(r'[0-9a-f]{40}', v) and set(v) != {'0'}
                          for v in (args.expected_head, args.expected_tree))
         and args.expected_head != BASE, 'actual input A commit/tree required')
    need(all(re.fullmatch(r'[0-9a-f]{64}', v) and set(v) != {'0'}
             for v in (args.input_a_result_sha256, args.inventory_sha256)),
         'independently approved actual result/inventory digests required')
    root = args.repo.absolute(); script = Path(__file__).absolute()
    need(root.resolve(strict=True) == root and args.out.is_absolute()
         and args.out.parent.resolve(strict=True) == args.out.parent, 'canonical source/output roots')
    for p in (script, args.input_a_result, args.inventory, args.package, args.apply_primitives,
              args.cache_manifest, args.out, args.tmpdir, CACHE_SOURCE):
        need(p.is_absolute() and not p.resolve(strict=False).is_relative_to(root), 'external control/output/cache/temp required')
    need(args.tmpdir.resolve(strict=True) == args.tmpdir and args.tmpdir.is_dir(), 'canonical existing TMPDIR')
    common_raw = bootstrap(args.apply_primitives)
    need(sha(common_raw) == COMMON_SHA, 'reviewed read primitives differ')
    common = ModuleType('_serde_metadata_fixed_read_primitives'); common.__file__ = str(args.apply_primitives)
    exec(compile(common_raw, common.__file__, 'exec'), common.__dict__)
    read, relative, blob = common.read, common.relative, common.blob
    parse, create = common.strict_json, common.create_external
    args.out.mkdir(mode=0o700, exist_ok=False)
    journal = (args.out / 'events.jsonl').open('x')
    started = time.monotonic(); work_deadline = started + 420; final_deadline = started + 480
    active = None; external = {}; helper = b''; source_meta = {}; guard = None
    before = after = graph = None; failure = final_guard_error = None; metadata_attempts = 0
    cache_rows = []; cache_ready = False; cache_after = None; tool_facts = {}
    requested = [CARGO, *METADATA_ARGS]
    command_rows = [{'label': 'original-preflight', 'argv': ['bash', 'scripts/project-preflight.sh', '--dev'],
                     'cwd': str(root), 'status': 'NOT_STARTED', 'exit_code': None, 'timeout': False},
                    {'label': 'native-default-filtered-metadata', 'argv': requested, 'cwd': str(root),
                     'status': 'NOT_STARTED', 'exit_code': None, 'timeout': False}]
    env = {k: os.environ[k] for k in ('HOME', 'USER', 'LOGNAME', 'LANG', 'LC_ALL', 'SHELL') if k in os.environ}
    env.update(PATH='/opt/homebrew/bin:/opt/homebrew/opt/rustup/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin',
               GIT_NO_LAZY_FETCH='1', GIT_OPTIONAL_LOCKS='0', GIT_TERMINAL_PROMPT='0',
               PYTHONDONTWRITEBYTECODE='1', TMPDIR=str(args.tmpdir))
    sys.dont_write_bytecode = True
    gitbase = ['git', '--no-replace-objects', '--literal-pathspecs', '-c', 'core.fsmonitor=false']

    def event(value):
        journal.write(json.dumps(value, sort_keys=True) + '\n'); journal.flush(); os.fsync(journal.fileno())

    def save(name, value):
        create(args.out / name, (json.dumps(value, sort_keys=True, indent=2) + '\n').encode())

    def stop(number, _):
        if active is not None and active.poll() is None:
            try: os.killpg(active.pid, signal.SIGTERM)
            except ProcessLookupError: pass
        raise SystemExit(128 + number)
    signal.signal(signal.SIGTERM, stop); signal.signal(signal.SIGINT, stop)

    def git(*argv):
        allowance = min(30, final_deadline - time.monotonic())
        need(allowance > 0, 'source observation retention deadline')
        p = subprocess.run([*gitbase, *argv], cwd=root, env=env, capture_output=True, timeout=allowance)
        need(len(p.stdout) <= 16 * 1024 * 1024 and len(p.stderr) <= 1024 * 1024, 'bounded Git output exceeded')
        event({'git_read': list(argv), 'exit_code': p.returncode,
               'stdout_sha256': sha(p.stdout), 'stderr': p.stderr.decode('utf8', 'replace')})
        need(p.returncode == 0, 'actual Git read refused: ' + repr(argv)); return p.stdout

    def flag_map(raw):
        result = {}
        for item in raw.split(b'\0'):
            if item:
                need(item[:2] in (b'H ', b'S '), 'unsupported or assume-unchanged flags')
                name = relative(item[2:].decode()); need(name not in result, 'duplicate flag path')
                result[name] = item[:1].decode()
        return result

    def command(row, limit, child_env, stdout_limit):
        nonlocal active, metadata_attempts
        need(work_deadline - time.monotonic() >= limit + 6, 'insufficient budget for entire original command allowance')
        row.update(status='RUNNING', timeout_seconds=limit,
                   started_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
        event({'command_started': dict(row)})
        out, err = args.out / (row['label'] + '.stdout'), args.out / (row['label'] + '.stderr')
        began = time.monotonic(); reason = None
        try:
            with out.open('xb') as stdout, err.open('xb') as stderr:
                if row['label'] == 'native-default-filtered-metadata':
                    need(metadata_attempts == 0, 'metadata invocation may not repeat'); metadata_attempts += 1
                active = subprocess.Popen(row['argv'], cwd=root, env=child_env, stdin=subprocess.DEVNULL,
                                          stdout=stdout, stderr=stderr, start_new_session=True)
                row['pid'] = active.pid
                while active.poll() is None:
                    if time.monotonic() - began >= limit:
                        row['timeout'] = True; reason = 'original command deadline'; break
                    if out.stat().st_size > stdout_limit or err.stat().st_size > 8 * 1024 * 1024:
                        reason = 'declared output byte budget'; break
                    time.sleep(0.1)
                if reason is not None:
                    try: os.killpg(active.pid, signal.SIGTERM)
                    except ProcessLookupError: pass
                    try: active.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        try: os.killpg(active.pid, signal.SIGKILL)
                        except ProcessLookupError: pass
                        active.wait(timeout=3)
                else:
                    active.wait()
                row['exit_code'] = active.returncode
                if reason is None and (out.stat().st_size > stdout_limit or err.stat().st_size > 8 * 1024 * 1024):
                    reason = 'declared output byte budget'
            row['status'] = 'SUCCESS' if row['exit_code'] == 0 and reason is None else 'FAILED'
            if reason is not None: row['reason'] = reason
        except BaseException as error:
            row.update(status='FAILED', error=type(error).__name__ + ': ' + str(error))
            raise
        finally:
            if active is not None and active.poll() is None:
                try: os.killpg(active.pid, signal.SIGTERM)
                except ProcessLookupError: pass
                try: active.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    try: os.killpg(active.pid, signal.SIGKILL)
                    except ProcessLookupError: pass
                    active.wait(timeout=3)
            if active is not None: row['exit_code'] = active.returncode
            active = None
            row.update(elapsed_seconds=time.monotonic() - began,
                       finished_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                       cache_wait_seconds=None, cache_wait_scope='not separately observed; included in command wall time')
            for label, path in (('stdout', out), ('stderr', err)):
                if path.exists():
                    raw = read(path, 64 * 1024 * 1024)[0]
                    row[label] = {'path': path.name, 'bytes': len(raw), 'sha256': sha(raw)}
            save(row['label'] + '.receipt.json', row); event({'command_finished': dict(row)})
        need(row['status'] == 'SUCCESS', 'original command failed: ' + row['label'])

    def cache_check(cache):
        for row in cache_rows:
            raw, ident = read(cache / row['path'], 64 * 1024 * 1024)
            need(len(raw) == row['bytes'] and sha(raw) == row['sha256']
                 and stat.S_IMODE(ident[2]) == row['mode'], 'private immutable cache input changed: ' + row['path'])
        for name in ('config', 'config.toml', 'credentials', 'credentials.toml'):
            need(not os.path.lexists(cache / name), 'unexpected private cache configuration/credential path')
        return {'files': len(cache_rows), 'manifest_sha256': CACHE_MANIFEST_SHA, 'immutable_inputs_equal': True}

    try:
        helper = read(script, 128 * 1024)[0]
        for path, digest in ((args.apply_primitives, COMMON_SHA), (args.input_a_result, args.input_a_result_sha256),
                             (args.inventory, args.inventory_sha256), (args.package / 'CANDIDATE_MANIFEST.json', MANIFEST_SHA),
                             (args.package / 'METADATA_AND_ACCEPTANCE_PLAN.json', PLAN_SHA),
                             (args.package / 'SOLE_PLAN_APPEND.md', APPEND_SHA), (args.cache_manifest, CACHE_MANIFEST_SHA)):
            raw = read(path, 8 * 1024 * 1024)[0]; need(sha(raw) == digest, 'approved external input differs')
            external[path] = raw
        actual = parse(external[args.input_a_result]); inventory = parse(external[args.inventory])
        create(args.out / 'input-a-commit-result.json', external[args.input_a_result])
        create(args.out / 'source-inventory.json', external[args.inventory])
        create(args.out / 'executed-runner.py', helper)
        need(actual['schema'] == 'trnm-serde-source-input-actual-commit-v1' and actual['status'] == 'COMMITTED_INPUT_ONLY'
             and actual['source_commit'] == args.expected_head and actual['expected_source_tree'] == args.expected_tree
             and actual['base_commit'] == BASE and actual['source_inventory_sha256'] == args.inventory_sha256
             and actual['failure'] is None and actual['final_guard_error'] is None
             and actual['current_provider_gate_passed'] is False and actual['metadata_executed'] is False
             and actual['production_authority'] is False, 'actual input A receipt required')
        need(inventory['schema'] == 'trnm-serde-input-a-materialized-source-inventory-v1'
             and inventory['source_commit'] == args.expected_head and inventory['source_tree'] == args.expected_tree
             and inventory['full_tracked_worktree_materialized'] is False and inventory['production_authority'] is False,
             'actual complete input A materialized-source inventory required')
        rows = {relative(r['path']): r for r in inventory['files']}
        need(len(rows) == len(inventory['files']) == inventory['source_paths'], 'source inventory duplicate/count')
        entries = {}
        for item in git('ls-tree', '-r', '-z', args.expected_head).split(b'\0'):
            if item:
                left, name = item.split(b'\t', 1); mode, kind, oid = left.decode().split(); path = relative(name.decode())
                need(kind == 'blob' and mode in ('100644', '100755') and path not in entries, 'actual Git tree type/duplicate')
                entries[path] = (mode, oid)
        absent = set(entries) - set(rows)
        need(len(entries) == inventory['tracked_entries'] and len(absent) == inventory['absent_tracked_paths']
             and set(rows) <= set(entries) and all(row['git_blob'] == entries[name][1] for name, row in rows.items()),
             'full source inventory differs from actual Git tree')
        need(git('rev-parse', '--show-toplevel').decode().strip() == str(root)
             and git('rev-parse', BASE + '^{tree}').decode().strip() == BASE_TREE, 'actual source/base tree differs')
        manifest = parse(external[args.package / 'CANDIDATE_MANIFEST.json'])
        candidate = {r['path']: r for r in manifest['files']}; need(len(candidate) == 24, 'reviewed source domain differs')
        changed = {relative(x.decode()) for x in git('diff-tree', '--no-commit-id', '--name-only', '-r', '-z',
                   '--no-renames', BASE, args.expected_head, '--').split(b'\0') if x}
        need(changed == set(candidate) | {PLAN_PATH}, 'actual input A is not exact24 plus sole plan')
        for name, row in candidate.items():
            raw = read(root / name, 4 * 1024 * 1024)[0]
            need(len(raw) == row['after']['bytes'] and sha(raw) == row['after']['sha256']
                 and blob(raw) == row['after']['git_blob'] == entries[name][1]
                 and entries[name][0] == row['mode'] == '100644', 'actual candidate bytes differ: ' + name)
        need(read(root / PLAN_PATH, 4 * 1024 * 1024)[0] == git('show', BASE + ':' + PLAN_PATH)
             + external[args.package / 'SOLE_PLAN_APPEND.md'], 'actual input A sole-plan append differs')
        index_path = Path(git('rev-parse', '--path-format=absolute', '--git-path', 'index').decode().strip())
        index_raw = read(index_path, 32 * 1024 * 1024)[0]
        normal = git('ls-files', '-v', '-z'); stored = git('-c', 'core.sparseCheckout=false', 'ls-files', '-v', '-z')
        refs = git('show-ref')
        need(sha(index_raw) == actual['after']['index_sha256']
             and sha(normal) == actual['after']['normal_flags_sha256']
             and sha(stored) == actual['after']['stored_flags_sha256']
             and sha(refs) == actual['after']['refs_sha256'], 'commit-to-execution index/flags/refs continuity differs')
        normal_flags, stored_flags = flag_map(normal), flag_map(stored)
        need(set(normal_flags) == set(stored_flags) == set(entries)
             and all(stored_flags[path] == 'S' for path in absent), 'complete sparse flag domain differs')
        create(args.out / 'index-before.bin', index_raw); create(args.out / 'normal-flags-before.bin', normal)
        create(args.out / 'stored-flags-before.bin', stored); create(args.out / 'refs-before.raw', refs)
        plan = parse(external[args.package / 'METADATA_AND_ACCEPTANCE_PLAN.json'])
        native_inputs = {r['path']: r for r in plan['native_input_paths28']}
        workspace = tomllib.loads(read(root / 'trillionnium/Cargo.toml', 4 * 1024 * 1024)[0].decode())
        domain = {'trillionnium/Cargo.toml', 'trillionnium/Cargo.lock'} | {
            'trillionnium/' + relative(member) + '/Cargo.toml' for member in workspace['workspace']['members']}
        need(set(native_inputs) == domain and len(domain) == 28, 'actual native28 manifest/lock domain differs')

        def guard(label, capture=False):
            need(read(script, 128 * 1024)[0] == helper
                 and all(read(path, 8 * 1024 * 1024)[0] == raw for path, raw in external.items()), 'helper/control input changed')
            need(git('rev-parse', 'HEAD').decode().strip() == args.expected_head
                 and git('rev-parse', 'HEAD^{tree}').decode().strip() == args.expected_tree
                 and git('show', '-s', '--format=%P', 'HEAD').decode().strip() == BASE
                 and git('branch', '--show-current').decode().strip() == BRANCH, 'actual source head/tree/parent/branch changed')
            need(git('show-ref') == refs and read(index_path, 32 * 1024 * 1024)[0] == index_raw, 'source refs/raw index changed')
            index_entries = {}
            for item in git('ls-files', '--stage', '-z').split(b'\0'):
                if item:
                    left, name = item.split(b'\t', 1); mode, oid, stage = left.decode().split(); path = relative(name.decode())
                    need(stage == '0' and path not in index_entries, 'index conflict/duplicate')
                    index_entries[path] = (mode, oid)
            need(index_entries == entries and git('ls-files', '-v', '-z') == normal
                 and git('-c', 'core.sparseCheckout=false', 'ls-files', '-v', '-z') == stored,
                 'full index or sparse flags differ')
            git('diff', '--cached', '--quiet', args.expected_head, '--')
            git('-c', 'core.sparseCheckout=false', 'diff-files', '--quiet', '--no-ext-diff', '--')
            need(not git('ls-files', '--others', '--exclude-standard', '-z'), 'untracked source appeared')
            observed = []
            for name, row in sorted(rows.items()):
                need(time.monotonic() < final_deadline, 'source guard retention deadline')
                raw, ident = read(root / name)
                need(len(raw) == row['bytes'] and sha(raw) == row['sha256'] and blob(raw) == row['git_blob']
                     and bool(ident[2] & 0o111) == (entries[name][0] == '100755'), 'materialized source changed: ' + name)
                if capture: source_meta[name] = ident
                else: need(ident == source_meta[name], 'materialized source metadata changed: ' + name)
                observed.append([name, ident, row['sha256']])
            for name in absent:
                p = root / name
                need(p.resolve(strict=False) == p and not os.path.lexists(p), 'absent tracked path appeared: ' + name)
            digest = sha(json.dumps(observed, sort_keys=True).encode())
            need(digest == actual['after']['materialized_identity_sha256'], 'input-commit/source metadata continuity differs')
            input_sha = {}
            for name, pin in native_inputs.items():
                need(rows[name]['bytes'] == pin['candidate_bytes'] and rows[name]['sha256'] == pin['candidate_sha256'],
                     'actual native input differs from reviewed resolved input: ' + name)
                input_sha[name] = rows[name]['sha256']
            need(read(index_path, 32 * 1024 * 1024)[0] == index_raw, 'index changed during source guard')
            result = {'source_root': str(root), 'source_commit': args.expected_head, 'source_tree': args.expected_tree,
                      'parent': BASE, 'branch': BRANCH, 'materialized_sources': len(rows), 'absent_tracked_paths': len(absent),
                      'tracked_entries': len(entries), 'materialized_identity_sha256': digest,
                      'index_sha256': sha(index_raw), 'normal_flags_sha256': sha(normal), 'stored_flags_sha256': sha(stored),
                      'refs_sha256': sha(refs), 'input_sha256': dict(sorted(input_sha.items())),
                      'full_tracked_worktree_materialized': False}
            event({'source_guard': label, 'result': result}); return result

        before = guard('before-original-preflight', capture=True); save('SOURCE_BEFORE.json', before)
        command(command_rows[0], 120, env, 8 * 1024 * 1024)
        need(guard('after-original-preflight') == before, 'preflight changed source')
        cache_manifest = parse(external[args.cache_manifest]); cache_rows = cache_manifest['files']
        need(len(cache_rows) == len({r['path'] for r in cache_rows}) == 319
             and Counter(r['kind'] for r in cache_rows) == {'registry-archive': 165, 'sparse-index-entry': 153, 'sparse-config': 1}
             and sum(r['bytes'] for r in cache_rows) == 49917141, 'fixed private319 cache domain differs')
        cache_check(CACHE_SOURCE)
        private = args.out / 'cargo-home'; private.mkdir(mode=0o700)
        cache_began = time.monotonic()
        for row in cache_rows:
            need(time.monotonic() < work_deadline, 'cache copy work deadline')
            rel = relative(row['path']); need(rel.startswith(('registry/cache/', 'registry/index/')), 'unreviewed cache path')
            raw = read(CACHE_SOURCE / rel, 64 * 1024 * 1024)[0]
            need(len(raw) == row['bytes'] and sha(raw) == row['sha256'], 'cache source changed')
            target = private / rel; target.parent.mkdir(parents=True, exist_ok=True); create(target, raw)
        cache_check(private); cache_ready = True
        save('CACHE_PREPARATION.json', {'input_manifest_sha256': CACHE_MANIFEST_SHA, 'source': str(CACHE_SOURCE),
             'fresh_private_cargo_home': str(private), 'files_copied': 319, 'bytes_copied': 49917141,
             'elapsed_seconds': time.monotonic() - cache_began, 'credentials_copied': False,
             'unpacked_sources_copied': False, 'manual_cargo_ok_created': False, 'global_cache_written': False})
        config_absences = []
        for directory in (root, *root.parents):
            for name in ('config', 'config.toml'):
                path = directory / '.cargo' / name
                need(not os.path.lexists(path), 'unreviewed ancestor Cargo configuration present: ' + str(path))
                config_absences.append(str(path))
        for path, (size, digest) in TOOLS.items():
            raw, ident = read(Path(path), 64 * 1024 * 1024)
            need(len(raw) == size and sha(raw) == digest, 'pinned Cargo/rustc changed')
            tool_facts[path] = {'bytes': size, 'sha256': digest, 'identity': ident}
        child_env = dict(env, CARGO_HOME=str(private), CARGO_TARGET_DIR=str(args.out / 'unused-metadata-target'),
                         CARGO_BUILD_JOBS='2', CARGO_HTTP_TIMEOUT='30', CARGO_NET_OFFLINE='true', CARGO_NET_RETRY='0',
                         CARGO_TERM_COLOR='never', RUSTC=RUSTC)
        save('ENVIRONMENT.json', {'platform': {'system': platform.system(), 'release': platform.release(),
             'machine': platform.machine(), 'python': sys.version}, 'tools': tool_facts,
             'cargo_environment': {k: child_env[k] for k in child_env if k.startswith(('CARGO_', 'RUSTC', 'GIT_'))},
             'ancestor_cargo_config_absence_observed': config_absences, 'network_requested': False})
        need(guard('immediately-before-metadata') == before, 'source changed during private cache preparation')
        command(command_rows[1], 180, child_env, 32 * 1024 * 1024)
        need(guard('immediately-after-metadata') == before, 'metadata changed source/index/refs')
        raw = read(args.out / 'native-default-filtered-metadata.stdout', 32 * 1024 * 1024)[0]
        reader_path = root / 'scripts/ci/pq_source_reader.py'
        need(sha(read(reader_path, 4 * 1024 * 1024)[0]) == READER_SHA, 'original source reader changed')
        v4_raw = read(root / V4, 4 * 1024 * 1024)[0]; need(sha(v4_raw) == V4_SHA, 'original V4 checker changed')
        original = ModuleType('_serde_original_V4_graph_functions'); original.__file__ = str(root / V4)
        exec(compile(v4_raw, original.__file__, 'exec'), original.__dict__)
        lock = read(root / 'trillionnium/Cargo.lock', 4 * 1024 * 1024)[0]
        packages, lock_graph = original.lock_graph(lock)
        graph = original.check_metadata(raw, packages, lock_graph)
        metadata = parse(raw)
        need(metadata['workspace_root'] == str(root / 'trillionnium')
             and metadata['target_directory'] == child_env['CARGO_TARGET_DIR'], 'actual metadata root/target differs')
        graph.update(metadata_sha256=sha(raw), complete_locked_packages=len(packages),
                     node_dependency_records=sum(len(n['deps']) for n in metadata['resolve']['nodes']),
                     expanded_kind_target_records=sum(len(d['dep_kinds']) for n in metadata['resolve']['nodes'] for d in n['deps']),
                     original_checker_sha256=V4_SHA, full_provider_inspect_executed=False, qualification_granted=False)
        save('METADATA_GRAPH_OBSERVATION.json', graph)
        create(args.out / 'metadata.json.gz', gzip.compress(raw, mtime=0))
        cache_after = {'original_cache': cache_check(CACHE_SOURCE), 'fresh_cache_immutable_inputs': cache_check(private)}
        for path, row in tool_facts.items():
            tool_raw, ident = read(Path(path), 64 * 1024 * 1024)
            need(len(tool_raw) == row['bytes'] and sha(tool_raw) == row['sha256'] and list(ident) == list(row['identity']),
                 'tool changed during metadata observation')
    except BaseException as error:
        failure = type(error).__name__ + ': ' + str(error)
        try: event({'refusal': failure, 'metadata_attempts': metadata_attempts, 'automatic_retry': False})
        except BaseException: pass
    finally:
        if guard is not None:
            try:
                after = guard('final-source-preservation')
                save('SOURCE_AFTER.json', after)
            except BaseException as error:
                final_guard_error = type(error).__name__ + ': ' + str(error); failure = failure or final_guard_error
        for row in command_rows:
            if row['status'] == 'NOT_STARTED':
                row['reason'] = failure or 'not admitted'
                try: save(row['label'] + '.receipt.json', row)
                except BaseException: pass
        success = failure is None and before == after and graph is not None and metadata_attempts == 1
        result = {'schema': 'trnm-serde-actual-input-A-filtered-metadata-result-v1',
                  'result': 'RECORDED_METADATA_SOURCE_OBSERVATION' if success else 'REFUSE',
                  'source_root': str(root), 'source_commit': before['source_commit'] if before else None,
                  'source_tree': before['source_tree'] if before else None,
                  'expected_source_commit': args.expected_head, 'expected_source_tree': args.expected_tree,
                  'input_commit_parent': BASE, 'actual_input_commit_receipt_sha256': args.input_a_result_sha256,
                  'source_inventory_sha256': args.inventory_sha256, 'helper_sha256': sha(helper),
                  'metadata_attempts': metadata_attempts, 'requested_metadata_commands': 1, 'commands': command_rows,
                  'before': before, 'after': after, 'source_index_flags_refs_unchanged': before is not None and before == after,
                  'failure': failure, 'final_guard_error': final_guard_error, 'cache_prepared': cache_ready,
                  'cache_after': cache_after, 'graph': graph, 'elapsed_seconds': time.monotonic() - started,
                  'actual_provider_receipt_adapter_created': False, 'current_provider_gate_passed': False,
                  'native_build_or_test_executed': False, 'lock_update_or_generation_executed': False,
                  'global_cargo_cache_written': False, 'automatic_retry': False, 'production_authority': False}
        try: save('RESULT.json', result)
        finally: journal.close()
    artifact_rows = []
    for path in sorted(args.out.iterdir()):
        if path.name in ('cargo-home', 'unused-metadata-target'):
            continue
        raw = read(path, 64 * 1024 * 1024)[0]
        artifact_rows.append({'path': path.name, 'bytes': len(raw), 'sha256': sha(raw)})
    need(sum(row['bytes'] for row in artifact_rows) <= 128 * 1024 * 1024, 'declared top-level retention cap exceeded')
    save('ARTIFACT_MANIFEST.json', {'schema': 'trnm-serde-actual-metadata-original-artifacts-v1',
         'files': artifact_rows, 'excluded_directories': ['cargo-home', 'unused-metadata-target'],
         'exclusion_scope': 'Fresh private public package cache and unused target; not original command/source logs.',
         'qualification_granted': False})
    print(json.dumps({k: result[k] for k in ('result', 'metadata_attempts', 'source_commit', 'failure', 'final_guard_error')}
                     | {'artifact_manifest_written': True}), flush=True)
    return 0 if success else 1


if __name__ == '__main__':
    raise SystemExit(main())
