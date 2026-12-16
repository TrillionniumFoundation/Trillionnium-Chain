"""Compare actual physical checkpoint reads with a separate original Rust oracle."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import traceback

from hia.platform.generation_owned_mutation_v22.checkpoint_build import ROOT, HERE, bind_sources, build, identity, need
from hia.platform.generation_owned_mutation_v22.checkpoint_fixtures import fixtures, gcn, write_history

ORIGINAL_HEAD = '44741f8fbd3315f1a2abdc567d715149cbdac898'
RUST_TREE = '590c080d68b458b7cfc574ed368bb7bfc271a63c'
REFERENCE = ROOT / 'hia/tests/rust_generation_checkpoint_v22_reference.rs'
CASE_NAMES = ('empty', 'prepared', 'two_records', 'cancelled', 'head_mismatch', 'payload_root_mismatch')


def original_snapshot(root):
    def git(*args):
        return subprocess.check_output(['/usr/bin/git', '--no-replace-objects', '-C', str(root), *args],
                                       stderr=subprocess.PIPE, timeout=60)
    need(git('rev-parse', 'HEAD').decode().strip() == ORIGINAL_HEAD
         and git('rev-parse', 'HEAD:trillionnium').decode().strip() == RUST_TREE,
         'Separate genuine original Node source required')
    need(not git('status', '--porcelain=v1', '--untracked-files=all'), 'Original source must remain entirely clean')
    sources = {}
    rows = git('ls-tree', '-r', '-z', 'HEAD', '--', 'trillionnium', 'rust-toolchain.toml', '.cargo').split(b'\0')
    for row in rows:
        if not row:
            continue
        metadata, name = row.split(b'\t', 1)
        mode, kind, blob = metadata.decode().split()
        path = root / name.decode()
        need(kind == 'blob' and mode in ('100644', '100755') and path.resolve(strict=True) == path,
             'Original Rust input must be an ordinary tracked file')
        raw = path.read_bytes()
        actual = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw, usedforsecurity=False).hexdigest()
        need(actual == blob and bool(path.stat().st_mode & 0o111) == (mode == '100755'), 'Original Rust Git bytes/mode changed')
        sources[name.decode()] = identity(path)
    need(sources, 'Missing original Rust source tree')
    return {'head': ORIGINAL_HEAD, 'rust_tree': RUST_TREE, 'sources': sources}


def qualification_sources():
    sources = bind_sources()
    paths = [REFERENCE, ROOT / 'hia/tests/test_generation_checkpoint_v22.py', HERE / 'checkpoint_qualify.py',
             HERE / 'checkpoint_probe.py', HERE / 'checkpoint_fixtures.py']
    paths += list((HERE / 'fixtures').glob('checkpoint-*'))
    for path in paths:
        need(not path.is_symlink(), 'Linked checkpoint qualification input')
        sources[path] = path.read_bytes()
    return sources


def original_reference(original_root, output, execute):
    rustc = Path(shutil.which(os.environ.get('TRNM_HIA_RUSTC', 'rustc'))).resolve(strict=True)
    cargo = Path(shutil.which(os.environ.get('TRNM_HIA_CARGO', 'cargo'))).resolve(strict=True)
    need(execute([rustc, '--version']).stdout.decode().split()[1] == '1.95.0'
         and execute([cargo, '--version']).stdout.decode().split()[1] == '1.95.0', 'Pinned Rust/Cargo1.95.0 required')
    env = {**os.environ, 'RUSTC': str(rustc), 'CARGO_BUILD_JOBS': '1',
           'CARGO_INCREMENTAL': '0', 'CARGO_PROFILE_DEV_DEBUG': '0'}
    target = output / 'original-cargo-target'
    target.mkdir()
    result = execute([cargo, 'build', '--locked', '--offline', '--manifest-path',
        original_root / 'trillionnium/Cargo.toml', '--target-dir', target,
        '--lib', '-p', 'trnm-service-settlement', '--message-format=json'], env=env, timeout=900)
    events = [json.loads(line) for line in result.stdout.splitlines()]
    need(events[-1].get('reason') == 'build-finished' and events[-1].get('success') is True,
         'Fresh original settlement build failed')
    libraries = {}
    for name in ('trnm_service_settlement', 'borsh', 'serde_json'):
        found = [row for row in events if row.get('reason') == 'compiler-artifact'
                 and row['target']['name'] == name and row['target']['kind'] == ['lib'] and not row['profile']['test']]
        need(len(found) == 1 and found[0]['fresh'] is False, 'Actual fresh original library required: ' + name)
        candidates = [Path(value).resolve(strict=True) for value in found[0]['filenames'] if value.endswith('.rlib')]
        need(len(candidates) == 1 and candidates[0].is_relative_to(target), 'Original library outside private target')
        libraries[name] = candidates[0]
        if name == 'trnm_service_settlement':
            need(Path(found[0]['target']['src_path']) == original_root / 'trillionnium/crates/trnm-service-settlement/src/lib.rs',
                 'Wrong original settlement source')
    native = []
    for row in events:
        if row.get('reason') == 'build-script-executed':
            for directory in row['linked_paths']:
                need(directory.startswith('native=') and Path(directory[7:]).resolve(strict=True).is_relative_to(target),
                     'Original native search path outside fresh target')
                native.append(directory)
    oracle = output / 'original-checkpoint-reference'
    command = [rustc, '--edition=2024', '-Dwarnings', '-C', 'debuginfo=0',
               '-L', 'dependency=' + str(target / 'debug/deps')]
    for name, path in libraries.items():
        command += ['--extern', name + '=' + str(path)]
    for directory in sorted(set(native)):
        command += ['-L', directory]
    execute([*command, REFERENCE, '-o', oracle], env=env, timeout=180)
    return oracle, {'fresh_locked_offline_original_build': True, 'rustc': identity(rustc), 'cargo': identity(cargo),
                    'libraries': {name: identity(path) for name, path in libraries.items()}, 'oracle': identity(oracle)}


def qualify(original_root, output):
    original_root, output = Path(original_root).resolve(strict=True), Path(output)
    need(output.is_absolute() and output.resolve() == output and not output.exists()
         and not output.is_relative_to(ROOT) and not output.is_relative_to(original_root), 'Fresh external evidence required')
    output.mkdir(parents=True, mode=0o700)
    result = {'schema': 'trnm.generation-checkpoint-qualification.v22', 'status': 'FAIL', 'commands': [],
              'native': {}, 'original': {}, 'builds': {}, 'old_native_images_reused': False,
              'oracle_result_supplied_to_native': False, 'witness_callback_used': False,
              'fixture_mutation_is_production_mutation': False, 'mutation_coordinator_qualified': False,
              'whole_chain_native': False, 'production_activation': False, 'all_error_domains_qualified': False}

    def execute(argv, raw=None, *, env=None, timeout=60):
        argv = list(map(str, argv))
        label = 'command-' + str(len(result['commands'])).zfill(3)
        row = {'argv': argv, 'cwd': str(ROOT), 'timeout_seconds': timeout}
        started = time.monotonic()
        stdout = stderr = b''
        (output / (label + '.stdin.raw')).write_bytes(raw or b'')
        try:
            done = subprocess.run(argv, input=raw, capture_output=True, cwd=ROOT, env=env, timeout=timeout)
            stdout, stderr = done.stdout, done.stderr
            row.update(returncode=done.returncode, timed_out=False)
        except subprocess.TimeoutExpired as error:
            stdout, stderr = error.stdout or b'', error.stderr or b''
            row.update(returncode=None, timed_out=True)
            raise
        finally:
            for stream, data in (('stdout', stdout), ('stderr', stderr)):
                path = output / (label + '.' + stream + '.raw')
                path.write_bytes(data)
                row[stream] = {'path': path.name, **identity(path)}
            row['seconds'] = time.monotonic() - started
            result['commands'].append(row)
        done.check_returncode()
        return done

    before = original_before = None
    try:
        execute(['bash', ROOT / 'scripts/project-preflight.sh'])
        before, original_before = qualification_sources(), original_snapshot(original_root)
        original, reference_receipt = original_reference(original_root, output, execute)
        result['original_build'] = reference_receipt
        corpus = fixtures()
        bad_head = bytearray(corpus['cancelled']); bad_head[140] ^= 1
        bad_payload = bytearray(corpus['cancelled']); bad_payload[220] ^= 1
        corpus.update(head_mismatch=bytes(bad_head), payload_root_mismatch=bytes(bad_payload))
        for backend in ('selfhost', 'direct'):
            image, receipt = build(backend, output / (backend + '-build'))
            result['builds'][backend] = {'receipt': identity(output / (backend + '-build/build.json')),
                                         'image': receipt['image_identity']}
            directory = output / backend
            directory.mkdir()
            database = directory / 'live-generation.sqlite'
            cfg = directory / 'configuration.borsh'
            cfg.write_bytes(corpus['empty'][32:132])
            calls = []
            for label in CASE_NAMES:
                history = corpus[label]
                write_history(database, history)
                constructor = directory / (label + '.gcn.raw')
                constructor.write_bytes(gcn(history, database))
                database_before = identity(database)
                observed = json.loads(execute([sys.executable, '-I', '-S', '-B', HERE / 'checkpoint_probe.py'],
                    json.dumps({'image': str(image), 'sha256': receipt['image_identity']['sha256'],
                                'gcn': str(constructor), 'output': str(directory / label)}).encode()).stdout)
                need(identity(database) == database_before, 'Read-only native checkpoint changed the physical database')
                need(observed['schema'] == 'trnm.generation-checkpoint-native-observation.v22'
                     and observed['status'] == 'OBSERVED' and observed['caller_buffers_unchanged'] is True
                     and observed['oracle_result_supplied_to_native'] is False
                     and observed['witness_callback_used'] is False, 'Actual native observation scope differs')
                if label not in ('head_mismatch', 'payload_root_mismatch'):
                    need(observed['code'] == 0, 'Real valid history checkpoint failed: ' + label)
                    snapshot = (directory / label / 'audit-00.raw').read_bytes()
                    need(snapshot[4096:4096 + len(history)] == history, 'Actual snapshot is not the physical input history')
                else:
                    need(observed['code'] != 0 and observed['checkpoint'] is None, 'Invalid physical history was accepted')
                calls.append({'case': label, 'physical_database': database_before, 'observation': observed})
            need(len({row['observation']['checkpoint'] for row in calls[:4]}) == 4, 'Actual later journal changes were not observed')
            result['native'][backend] = calls
        # Every candidate observation finishes before the first oracle call.
        for label in CASE_NAMES:
            directory = output / ('original-' + label)
            directory.mkdir()
            database, cfg = directory / 'generation.sqlite', directory / 'configuration.borsh'
            write_history(database, corpus[label]); cfg.write_bytes(corpus[label][32:132])
            result['original'][label] = json.loads(execute([original, database, cfg]).stdout)
        for backend, calls in result['native'].items():
            for row in calls:
                actual, oracle = row['observation'], result['original'][row['case']]
                need(oracle['schema'] == 'trnm.generation-checkpoint-original.v22', 'Wrong original checkpoint schema')
                if actual['code'] == 0:
                    need(oracle['status'] == 'PASS' and actual['checkpoint'] == oracle['checkpoint'],
                         'Actual complete recovery checkpoint differs from original Rust')
                else:
                    need(oracle['status'] == 'REFUSED', 'Original/native invalid-history refusal differs')
        need(qualification_sources() == before and original_snapshot(original_root) == original_before,
             'Actual checkpoint/original source interval changed')
        result.update(status='CHECKPOINT_DOMAIN_PASS', source_interval_unchanged=True,
            original_source_interval_unchanged=True, all_native_calls_before_original=True,
            actual_native_checkpoint_reads=12, actual_valid_checkpoints=8, actual_invalid_history_refusals=4,
            actual_same_path_history_changes_observed=6, actual_original_checkpoint_calls=6,
            sources={str(path): identity(path) for path in before}, original_source=original_before)
    except BaseException as error:
        result['error'] = repr(error)
        (output / 'failure.txt').write_text(traceback.format_exc())
        raise
    finally:
        (output / 'result.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original-root', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    result = qualify(args.original_root, args.output)
    print(json.dumps({key: result[key] for key in ('status', 'actual_native_checkpoint_reads',
                                                 'actual_original_checkpoint_calls')}, sort_keys=True))
