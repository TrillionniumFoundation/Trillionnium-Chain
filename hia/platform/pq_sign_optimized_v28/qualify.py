"""Fresh explicit V28 optimized authority against the genuine original Rust methods.

This is a bounded signing and lifecycle qualification. It never substitutes
for the complete PQ profile, an end-to-end Witness deadline or Chain release.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SHARED = ROOT / 'hia/platform/pq_sign_matrix_cache_v24'
sys.path.insert(0, str(ROOT))
from hia.platform.pq_auth.qualification.contract import check_platform_environment
from hia.platform.pq_sign_matrix_cache_v24.contract import (
    CORPUS_CASES, compare, identity, json_lines, need, regular, requests)
from hia.platform.pq_sign_matrix_cache_v24.owned_build import COMPILER_SHA
from hia.tools import ml_dsa_original, toolchain

ORIGINAL_RUST_TREE = '590c080d68b458b7cfc574ed368bb7bfc271a63c'
RUST_VERSION = '59807616e1fa2540724bfbac14d7976d7e4a3860'
LIBRARIES = ('hex', 'serde_json', 'zeroize', 'trnm_crypto_primitives', 'trnm_protocol')


def save(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n')


def git(root, *arguments):
    return subprocess.check_output(['/usr/bin/git', '-C', str(root), *arguments], timeout=30)


def original_sources(root):
    """Bind unchanged genuine Rust source, including its Cargo/profile graph."""
    need(git(root, 'rev-parse', 'HEAD:trillionnium').decode().strip() == ORIGINAL_RUST_TREE,
         'The genuine original Rust source tree differs')
    names = ('trillionnium', 'rust-toolchain.toml', 'scripts/project-preflight.sh',
             'scripts/ci/project_boundary.py', 'PROJECT_BOUNDARY.json', 'PROJECT_ID',
             'config/portability-inventory-v1.json', 'formal/pon-nakamoto-v1/vectors')
    result = {}
    for entry in git(root, 'ls-tree', '-rz', 'HEAD', '--', *names).split(b'\0'):
        if not entry:
            continue
        header, raw_name = entry.split(b'\t', 1)
        mode, kind, blob = header.decode().split()
        name = raw_name.decode()
        need(kind == 'blob' and mode in ('100644', '100755'), 'Nonordinary original source')
        raw = regular(root / name)
        import hashlib
        actual_blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw,
                                  usedforsecurity=False).hexdigest()
        need(actual_blob == blob, 'Original source differs from its Git blob: ' + name)
        result[name] = {'mode': mode, 'blob': blob, **identity(raw)}
    need(result and any(name.endswith('/pq_auth.rs') for name in result),
         'Original owned signing implementation was not captured')
    return result


def qualify(output, original_root, rust_bin):
    output, original_root, rust_bin = map(Path, (output, original_root, rust_bin))
    need(output.is_absolute() and output.resolve() == output and not output.exists()
         and not output.is_relative_to(ROOT), 'Fresh external qualification output required')
    need(original_root.is_absolute() and original_root.resolve(strict=True) == original_root
         and original_root != ROOT, 'A separate genuine original checkout is required')
    guard = ml_dsa_original.check_environment(ROOT, os.environ)
    original_guard = ml_dsa_original.check_environment(original_root, os.environ)
    platform_guard = check_platform_environment(os.environ)
    compiler = Path(os.environ['HIA_NATIVE_COMPILER'])
    need(identity(regular(compiler))['sha256'] == COMPILER_SHA
         and os.environ.get('HIA_NATIVE_COMPILER_SHA256') == COMPILER_SHA,
         'Exact pinned native compiler required')
    toolchain_root, pin = toolchain.pinned_toolchain()
    output.mkdir(parents=True, mode=0o700)
    captured = {}
    result = {'schema': 'trnm.pq-sign-optimized-owned-gate.v28', 'status': 'FAIL',
              'commands': [], 'backends': {}, 'source_interval_unchanged': False,
              'original_source_interval_unchanged': False, 'fresh_original_target': True,
              'all_native_calls_before_original': False, 'old_images_reused': False,
              'host_crypto_callbacks': False, 'original_results_supplied_to_native': False,
              'owned_signing_corpus_qualified': False, 'full_authentication_qualified': False,
              'witness_deadline_qualified': False, 'whole_chain_native': False,
              'production_activation': False, 'environment_guard': guard,
              'original_environment_guard': original_guard, 'platform_environment_guard': platform_guard,
              'original_root': str(original_root), 'producer_root': str(ROOT),
              'evidence_root': str(output),
              'compiler': identity(regular(compiler)), 'toolchain_revision': pin['revision']}

    def capture(path):
        raw = regular(path)
        need(path not in captured or captured[path] == raw, 'Actual source changed during capture')
        captured[path] = raw
        relative = path.relative_to(ROOT)
        target = output / 'inputs' / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)

    def execute(name, argv, *, cwd=ROOT, incoming=b'', timeout=240, environment=None):
        argv = list(map(str, argv))
        (output / (name + '.stdin.raw')).write_bytes(incoming)
        row = {'name': name, 'argv': argv, 'cwd': str(cwd), 'timeout_seconds': timeout,
               'input': identity(incoming)}
        stdout = stderr = b''
        began = time.monotonic()
        try:
            done = subprocess.run(argv, cwd=cwd, input=incoming, capture_output=True,
                                  timeout=timeout, env=environment)
            stdout, stderr = done.stdout, done.stderr
            row.update(returncode=done.returncode, timed_out=False)
        except subprocess.TimeoutExpired as error:
            stdout, stderr = error.stdout or b'', error.stderr or b''
            row.update(returncode=None, timed_out=True)
            raise
        finally:
            for label, raw in (('stdout', stdout), ('stderr', stderr)):
                path = output / (name + '.' + label + '.raw')
                path.write_bytes(raw)
                row[label] = {'path': path.name, **identity(raw)}
            row['seconds'] = time.monotonic() - began
            result['commands'].append(row)
            save(output / 'result.json', result)
            print(json.dumps({'stage': name, 'returncode': row.get('returncode'),
                              'seconds': row['seconds']}, sort_keys=True), flush=True)
        need(done.returncode == 0, 'Actual qualification command failed: ' + name)
        return stdout

    try:
        for directory in (HERE, SHARED):
            for path in sorted(directory.rglob('*')):
                if path.is_file() and '__pycache__' not in path.parts:
                    capture(path)
        for provider in ('pq_sign_scalar_inline_v28', 'pq_sign_twiddle_v28'):
            capture(ROOT / 'hia/platform' / provider / 'authoring/derive.py')
        for name in ('hia/components.json', 'config/hia-migration-additions-v2.json',
                     'hia/tests/test_pq_sign_optimized_v28.py',
                     'hia/toolchain.lock.json', 'hia/tools/toolchain.py',
                     'hia/tools/ml_dsa_original.py', 'hia/platform/pq_auth/qualification/api.py',
                     'hia/platform/pq_auth/qualification/contract.py',
                     'hia/platform/task_kernel/readback_provider.py'):
            capture(ROOT / name)
        corpus_raw = captured[SHARED / 'requests.jsonl']
        requests(corpus_raw)
        (output / 'requests.jsonl').write_bytes(corpus_raw)
        result['requests'] = identity(corpus_raw)
        result['producer_head_observed'] = git(ROOT, 'rev-parse', 'HEAD').decode().strip()
        result['producer_dirty_observed'] = git(ROOT, 'status', '--porcelain=v1').decode()
        original_before = original_sources(original_root)
        save(output / 'original-before.json', original_before)
        for name, expected in original_before.items():
            raw = regular(original_root / name)
            need(identity(raw) == {key: expected[key] for key in ('bytes', 'sha256')},
                 'Original source changed during retention')
            target = output / 'original-inputs' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        execute('preflight', ['/usr/bin/bash', ROOT / 'scripts/project-preflight.sh'])
        execute('original-preflight', ['/usr/bin/bash', original_root / 'scripts/project-preflight.sh', '--audit'],
                cwd=original_root)
        execute('cache-source-derivation', [sys.executable, '-B', SHARED / 'authoring/derive_cache.py', '--check'])
        execute('owned-source-derivation', [sys.executable, '-B', SHARED / 'authoring/derive_owned.py', '--check'])
        execute('optimized-source-derivation', [sys.executable, '-B', HERE / 'authoring/derive.py', '--check'])
        for name in ('rustc', 'cargo', 'rustfmt'):
            result.setdefault('rust_tools', {})[name] = {'path': str(rust_bin / name),
                                                       **identity(regular(rust_bin / name))}
        version = execute('rust-version', [rust_bin / 'rustc', '-Vv']).decode()
        need('commit-hash: ' + RUST_VERSION in version and 'release: 1.95.0' in version,
             'Original Rust compiler revision changed')
        rust_env = dict(os.environ, PATH=str(rust_bin) + ':' + os.environ['PATH'],
                        CARGO_INCREMENTAL='0', CARGO_BUILD_JOBS='1')
        target = output / 'original-target'
        need(not target.exists(), 'Original Cargo target is not fresh')
        cargo_stdout = execute('original-crypto-tests',
            [rust_bin / 'cargo', 'test', '--manifest-path', original_root / 'trillionnium/Cargo.toml',
             '--locked', '--offline', '-p', 'trnm-crypto-primitives', '--lib', '--message-format=json',
             '--target-dir', target], cwd=original_root, timeout=900, environment=rust_env)
        text = cargo_stdout.decode()
        test_counts = re.findall(r'test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;', text)
        need(len(test_counts) == 1 and int(test_counts[0][0]) == 231
             and test_counts[0][1] == test_counts[0][4] == '0',
             'The complete original library test roster did not pass')
        result['original_crypto_tests'] = dict(zip(('passed', 'failed', 'ignored', 'measured', 'filtered_out'),
                                                 map(int, test_counts[0])))
        # A library test executable is not the production library needed by the
        # independent adapter. Build that actual library explicitly in the same
        # fresh target with the unchanged original Cargo test profile.
        library_stdout = execute('original-crypto-library',
            [rust_bin / 'cargo', 'build', '--manifest-path', original_root / 'trillionnium/Cargo.toml',
             '--locked', '--offline', '--profile', 'test', '-p', 'trnm-crypto-primitives',
             '--lib', '--message-format=json', '--target-dir', target],
            cwd=original_root, timeout=900, environment=rust_env)
        artifacts = []
        for line in library_stdout.splitlines():
            if line.startswith(b'{'):
                artifacts.append(json.loads(line))
        libraries = {}
        for name in LIBRARIES:
            matches = [Path(filename) for row in artifacts if row.get('reason') == 'compiler-artifact'
                       and row['target']['name'] == name for filename in row['filenames']
                       if filename.endswith('.rlib')]
            need(len(matches) == 1 and matches[0].is_relative_to(target),
                 'Fresh original rlib is missing or ambiguous: ' + name)
            libraries[name] = matches[0]
        library_before = {name: identity(regular(path)) for name, path in libraries.items()}
        result['original_libraries'] = {name: {'path': str(path), **library_before[name]}
                                        for name, path in libraries.items()}
        searches = sorted({entry for row in artifacts if row.get('reason') == 'build-script-executed'
                           for entry in row['linked_paths']})
        need(all(entry.startswith('native=') and Path(entry[7:]).resolve().is_relative_to(target)
                 for entry in searches), 'Original native library search escaped the fresh Cargo target')
        oracle = output / 'original-reference'
        execute('original-adapter-format', [rust_bin / 'rustfmt', '--edition', '2021', '--check',
                                           SHARED / 'original_reference.rs'], environment=rust_env)
        execute('original-adapter-build', [rust_bin / 'rustc', '--edition=2021', '-D', 'warnings',
            '-C', 'debuginfo=0', '-L', 'dependency=' + str(target / 'debug/deps'),
            *[item for name, path in libraries.items() for item in ('--extern', name + '=' + str(path))],
            *[item for entry in searches for item in ('-L', entry)],
            SHARED / 'original_reference.rs', '-o', oracle], environment=rust_env)
        result['original_adapter'] = identity(regular(oracle))
        for backend in ('selfhost', 'direct'):
            directory = output / backend
            execute(backend + '-native-build-and-lifecycle', [sys.executable, '-B', HERE / 'owned_qualify.py',
                '--backend', backend, '--output', directory], timeout=300)
            build = json.loads((directory / 'result.json').read_bytes())
            need(build['status'] == 'OWNED_CAPACITY_LIFECYCLE_PASS'
                 and build['schema'] == 'trnm.pq-sign-optimized-owned-qualification.v28',
                 'Actual optimized V28 owner lifecycle failed')
            for name in build['source_before']:
                capture(ROOT / name)
            image = directory / 'pq-owned.so'
            need(identity(regular(image)) == build['plain_image'], 'Actual native image changed')
            observed = output / (backend + '-corpus')
            execute(backend + '-owned-signing-corpus', [sys.executable, '-I', '-S', '-B', SHARED / 'owned_corpus.py',
                '--image', image, '--image-sha256', build['plain_image']['sha256'],
                '--requests', SHARED / 'requests.jsonl', '--output', observed], timeout=180)
            receipt = json.loads((observed / 'result.json').read_bytes())
            need(receipt['status'] == 'OWNED_SIGNING_CORPUS_OBSERVED' and receipt['original_outputs_read'] is False
                 and receipt['native_calls'] == 1175 and receipt['cases'] == CORPUS_CASES
                 and receipt['actual_signatures'] == receipt['negative_signature_checks'] == 100
                 and receipt['key_owners'] == 5 and receipt['all_values_released'] is True
                 and receipt['unreleased_values'] == 0,
                 'Complete independent native owned corpus did not run')
            result['backends'][backend] = {'image': build['plain_image'],
                'build_receipt': identity(regular(directory / 'result.json')),
                'observations_receipt': identity(regular(observed / 'result.json')),
                'native_observations': identity(regular(observed / 'observations.jsonl'))}
        original_raw = execute('original-signing-corpus', [oracle], incoming=corpus_raw,
                               timeout=180, environment=rust_env)
        originals = json_lines(original_raw)
        result['original_observations'] = identity(original_raw)
        result['all_native_calls_before_original'] = True
        for backend in ('selfhost', 'direct'):
            native = json_lines(regular(output / (backend + '-corpus/observations.jsonl')))
            result['backends'][backend]['comparison'] = compare(native, originals)
        need({name: identity(regular(path)) for name, path in libraries.items()} == library_before,
             'Actual original libraries changed during differential execution')
        need(identity(regular(oracle)) == result['original_adapter'], 'Original adapter changed during execution')
        need(original_sources(original_root) == original_before, 'Original Rust source changed during qualification')
        save(output / 'original-after.json', original_sources(original_root))
        result['original_source_interval_unchanged'] = True
        need({path: regular(path) for path in captured} == captured, 'Actual native/qualification source changed')
        need(identity(regular(compiler)) == result['compiler']
             and toolchain.pinned_toolchain()[0] == toolchain_root,
             'Pinned compiler or toolchain changed during qualification')
        need(ml_dsa_original.check_environment(ROOT, os.environ) == guard
             and check_platform_environment(os.environ) == platform_guard,
             'Qualification environment changed')
        result.update(status='OWNED_SIGNING_CORPUS_PASS', source_interval_unchanged=True,
                      owned_signing_corpus_qualified=True, original_cases=CORPUS_CASES,
                      actual_owned_calls=2350, actual_signatures=200,
                      actual_private_lifecycle_calls=32, whole_witness_requests_executed=0)
    except BaseException:
        result['traceback'] = traceback.format_exc()
        raise
    finally:
        result['source_before'] = {path.relative_to(ROOT).as_posix(): identity(raw)
                                   for path, raw in captured.items()}
        result['source_after'] = {path.relative_to(ROOT).as_posix(): identity(regular(path))
                                  for path in captured}
        save(output / 'result.json', result)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--original-root', type=Path, required=True)
    parser.add_argument('--rust-bin', type=Path, required=True)
    args = parser.parse_args()
    report = qualify(args.output, args.original_root, args.rust_bin)
    print(json.dumps({key: report[key] for key in ('status', 'owned_signing_corpus_qualified',
                                                'original_cases', 'actual_signatures')}, sort_keys=True))
