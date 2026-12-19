"""Independently recheck explicit optimized V28 images and original byte pairs."""
from __future__ import annotations
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from hia.platform.pq_sign_matrix_cache_v24.contract import (
    CORPUS_BYTES, CORPUS_CASES, CORPUS_SHA256, STREAMING_OPERATIONS,
    compare, identity, json_lines, need, regular, requests)
from hia.platform.generation_witness_constructor_v17.link_readback import check_object
from hia.platform.generation_sqlite_owner_v2.link_readback import Image

AUTH_IDENTITY = {'bytes': 458954, 'sha256': '01f68e2248d7323e7656000e3750ce631ef145f0f985864aaff4a95d0ddacb51'}

COMMANDS = ('preflight', 'original-preflight', 'cache-source-derivation', 'owned-source-derivation',
            'optimized-source-derivation', 'rust-version', 'original-crypto-tests', 'original-crypto-library',
            'original-adapter-format', 'original-adapter-build',
            'selfhost-native-build-and-lifecycle', 'selfhost-owned-signing-corpus',
            'direct-native-build-and-lifecycle', 'direct-owned-signing-corpus', 'original-signing-corpus')
FALSE_FLAGS = ('old_images_reused', 'host_crypto_callbacks', 'original_results_supplied_to_native',
               'full_authentication_qualified', 'witness_deadline_qualified', 'whole_chain_native',
               'production_activation')


def document(path):
    return json.loads(regular(path))


def equal(actual, expected, reason):
    need(json.dumps(actual, sort_keys=True, allow_nan=False) ==
         json.dumps(expected, sort_keys=True, allow_nan=False), reason)


def retained_original_library(directory, recorded_directory, recorded_path):
    """Locate an unchanged original rlib after moving a retained evidence tree."""
    need(isinstance(recorded_directory, str) and isinstance(recorded_path, str),
         'Missing recorded original evidence/library path')
    original, library = Path(recorded_directory), Path(recorded_path)
    need(original.is_absolute() and original.as_posix() == recorded_directory
         and '..' not in original.parts and library.is_absolute()
         and library.as_posix() == recorded_path and '..' not in library.parts
         and library.is_relative_to(original / 'original-target'),
         'Original rlib escaped the recorded fresh target')
    relative = library.relative_to(original / 'original-target')
    dependency = len(relative.parts) == 3 and relative.parts[:2] == ('debug', 'deps')
    production = relative.parts == ('debug', 'libtrnm_crypto_primitives.rlib')
    need((dependency or production) and relative.suffix == '.rlib',
         'Unexpected retained original library location')
    return Path(directory) / 'original-target' / relative


def validate_optimized_auth(build_dir, build):
    """An old V24 artifact or another authority cannot satisfy the V28 gate."""
    need(build.get('schema') == 'trnm.pq-sign-optimized-owned-qualification.v28'
         and set(build['units']) == {'auth', 'verify', 'profile'}, 'The V28 native unit roster differs')
    auth = build['units']['auth']
    equal({key: auth[key] for key in ('functions', 'ops', 'blocks', 'max_function_blocks')},
          {'functions': 127, 'ops': 7596, 'blocks': 1408, 'max_function_blocks': 114},
          'The actual V28 authority census differs')
    source = regular(build_dir / 'inputs/hia/platform/pq_sign_optimized_v28/auth.hepta')
    equal(identity(source), AUTH_IDENTITY, 'The explicit optimized authority source changed')
    need(regular(build_dir / 'auth.composed.hepta') == source, 'Another authority was composed')
    receipt = auth['receipt']
    need(receipt['ok'] is True and receipt['claims']['fallback_used'] is False
         and receipt['chain_migration']['backend'] == build['backend']
         and receipt['chain_migration']['composed_source_sha256'] == AUTH_IDENTITY['sha256'],
         'The native build receipt belongs to another authority or backend')
    raw, private = regular(build_dir / 'auth.o'), regular(build_dir / 'auth-private.o')
    need(identity(raw)['sha256'] == receipt['artifact_sha256'],
         'The actual compiled optimized object differs from its build receipt')
    equal(identity(private), auth['private_object'], 'The private optimized object changed')

    def code(image):
        sections = [row for row in Image(image, 1).sections if row[1] == 1 and row[2] & 4 and row[5]]
        need(len(sections) == 1, 'An optimized authority must have one actual text section')
        row = sections[0]
        return image[row[4]:row[4] + row[5]]

    need(code(raw) == code(private) and auth['private_rename_text_equal'] is True,
         'Renaming the optimized authority changed its actual machine instructions')


def validate(directory, source_root=None):
    directory = Path(directory)
    report = document(directory / 'result.json')
    need(report['schema'] == 'trnm.pq-sign-optimized-owned-gate.v28'
         and report['status'] == 'OWNED_SIGNING_CORPUS_PASS'
         and set(report['backends']) == {'selfhost', 'direct'}, 'Incomplete owned signing gate')
    need(all(report[key] is False for key in FALSE_FLAGS), 'Signing gate scope was enlarged')
    need(all(report[key] is True for key in ('source_interval_unchanged', 'original_source_interval_unchanged',
                                           'fresh_original_target', 'all_native_calls_before_original',
                                           'owned_signing_corpus_qualified')), 'Missing actual source/build interval')
    equal([row['name'] for row in report['commands']], list(COMMANDS), 'Actual command order changed')
    for row in report['commands']:
        need(row['returncode'] == 0 and row['timed_out'] is False, 'An original command did not pass')
        equal(identity(regular(directory / (row['name'] + '.stdin.raw'))), row['input'], 'Command input changed')
        for stream in ('stdout', 'stderr'):
            name = row['name'] + '.' + stream + '.raw'
            equal({'path': name, **identity(regular(directory / name))}, row[stream], 'Actual command output changed')
    equal(report['source_before'], report['source_after'], 'Actual producer source interval changed')
    for name, expected in report['source_before'].items():
        path = Path(name)
        need(not path.is_absolute() and '..' not in path.parts and path.as_posix() == name,
             'Noncanonical captured source path')
        equal(identity(regular(directory / 'inputs' / path)), expected, 'Captured producer source changed')
        if source_root is not None:
            equal(identity(regular(Path(source_root) / path)), expected, 'Current producer source changed')
    equal(report['original_crypto_tests'],
          {'passed': 231, 'failed': 0, 'ignored': 0, 'measured': 0, 'filtered_out': 0},
          'The full frozen original crypto test roster differs')
    originals_before = document(directory / 'original-before.json')
    equal(originals_before, document(directory / 'original-after.json'), 'Original source interval changed')
    for name, expected in originals_before.items():
        equal(identity(regular(directory / 'original-inputs' / name)),
              {key: expected[key] for key in ('bytes', 'sha256')}, 'Original source capsule changed')
    equal(identity(regular(directory / 'original-reference')), report['original_adapter'],
          'Actually executed original adapter changed')
    for name in ('original-crypto-tests', 'original-crypto-library'):
        argv = next(row['argv'] for row in report['commands'] if row['name'] == name)
        need(argv.count('--target-dir') == 1 and argv.index('--target-dir') + 1 < len(argv)
             and argv[argv.index('--target-dir') + 1] == str(Path(report['evidence_root']) / 'original-target'),
             'Recorded original target differs from the actual compilation command')
    for row in report['original_libraries'].values():
        path = retained_original_library(directory, report['evidence_root'], row['path'])
        equal(identity(regular(path)), {key: row[key] for key in ('bytes', 'sha256')},
              'Actual fresh original rlib changed')
    original_raw = regular(directory / 'original-signing-corpus.stdout.raw')
    equal(identity(original_raw), report['original_observations'], 'Original signing outputs changed')
    originals = json_lines(original_raw)
    raw_requests = regular(directory / 'requests.jsonl')
    requests(raw_requests)
    equal(identity(raw_requests), report['requests'], 'Fixed signing input identity changed')
    need(regular(directory / 'original-signing-corpus.stdin.raw') == raw_requests,
         'Original input roster differs from the native roster')
    exports = document(directory / 'inputs/hia/platform/pq_auth/owned_exports.json')['exports']
    native_names = set(exports) | {'trnm_pq_auth_private', 'trnm_pq_verify_private', 'trnm_pq_profile_private'}
    total_calls = total_signatures = total_private = 0
    for backend, summary in report['backends'].items():
        build_dir = directory / backend
        build = document(build_dir / 'result.json')
        equal(identity(regular(build_dir / 'result.json')), summary['build_receipt'], 'Native build receipt changed')
        need(build['backend'] == backend and build['status'] == 'OWNED_CAPACITY_LIFECYCLE_PASS'
             and build['source_interval_unchanged'] is True
             and build['all_four_native_objects_fully_checked_in_both_images'] is True,
             'Actual native build/lifecycle is incomplete')
        validate_optimized_auth(build_dir, build)
        image = regular(build_dir / 'pq-owned.so')
        equal(identity(image), summary['image'], 'Actually executed plain image changed')
        equal(summary['image'], build['plain_image'], 'Build and execution image identities differ')
        observed_image = regular(build_dir / 'observed/pq-owned-observed.so')
        equal(identity(observed_image), build['observed_image'], 'Actual resource-observer image changed')
        units = ((Path('carrier/owned.o'), 'trnm_pq_seed_copy'),
                 (Path('auth-private.o'), 'trnm_pq_auth_private'),
                 (Path('verify-private.o'), 'trnm_pq_verify_private'),
                 (Path('profile-private.o'), 'trnm_pq_profile_private'))
        wrapped = {'__wrap_calloc', '__wrap_free', '__wrap_trnm_pq_auth_private'}
        for path, anchor in units:
            equal(check_object(image, regular(build_dir / path), anchor, native_names),
                  build['plain_readback'][path.name], 'Actual linked native machine text/relocation changed')
            proof = build_dir / 'observed' / (path.name + '.exact-wrap.o')
            equal(check_object(observed_image, regular(proof), anchor, native_names | wrapped),
                  build['observed_readback'][path.name]['full_text'],
                  'Actual observed native machine text/relocation changed')
        observation = document(build_dir / 'observations/result.json')
        equal(observation, build['observations'], 'Actual lifecycle raw result changed')
        need(observation['status'] == 'OWNED_CAPACITY_LIFECYCLE_PASS'
             and observation['unreleased_handles'] == 0 and observation['all_allocations_released'] is True
             and observation['complete_162056_byte_work_wipe_observed'] is True,
             'Actual owner release/wipe is incomplete')
        equal(observation['streaming_auth_operations'], STREAMING_OPERATIONS,
              'Frozen sign/update/finish then verify/update/finish order changed')
        equal(observation['allocation_failures'], [
            {'entry': entry, 'ordinal': ordinal} for entry in ('sign_exact_message', 'signing_from_owned_seed')
            for ordinal in range(1, 5)], 'Allocation-refusal roster changed')
        rows = observation['extent_rows']
        need(len(rows) == observation['actual_private_auth_calls'] == 16
             and all(row[1:3] == [162056, 98304] and row[3] == row[6] == 0 for row in rows),
             'Actual private work extent or cache wipe differs')
        total_private += len(rows)
        corpus_dir = directory / (backend + '-corpus')
        corpus = document(corpus_dir / 'result.json')
        equal(identity(regular(corpus_dir / 'result.json')), summary['observations_receipt'],
              'Actual public-owner observation receipt changed')
        need(corpus['status'] == 'OWNED_SIGNING_CORPUS_OBSERVED' and corpus['original_outputs_read'] is False
             and corpus['host_crypto_callbacks'] == 0 and corpus['all_values_released'] is True
             and corpus['unreleased_values'] == 0 and corpus['key_owners'] == 5,
             'Incomplete independent public-owner observation')
        equal(corpus['image'], summary['image'], 'Public-owner worker loaded another image')
        equal(corpus['requests'], {'bytes': CORPUS_BYTES, 'sha256': CORPUS_SHA256},
              'Public-owner worker used another corpus')
        calls = json_lines(regular(corpus_dir / 'native-calls.jsonl'))
        equal(dict(Counter(row['entry'] for row in calls)), corpus['call_counts'],
              'Actual native call stream differs from its count receipt')
        need(len(calls) == corpus['native_calls'] == 1175, 'Incomplete actual public-owner call stream')
        observations_raw = regular(corpus_dir / 'observations.jsonl')
        equal(identity(observations_raw), summary['native_observations'], 'Native output bytes changed')
        native = json_lines(observations_raw)
        equal(compare(native, originals), summary['comparison'], 'Original/native byte comparison changed')
        for index, row in enumerate(native):
            signature = bytes.fromhex(row['signature'])
            need(regular(corpus_dir / (f'{index:03d}.signature.raw')) == signature
                 and regular(corpus_dir / (f'{index:03d}.repeat-signature.raw')) == signature,
                 'Actually retained repeated signature changed')
        total_calls += len(calls)
        total_signatures += corpus['actual_signatures']
    need(total_calls == report['actual_owned_calls'] == 2350
         and total_signatures == report['actual_signatures'] == 200
         and total_private == report['actual_private_lifecycle_calls'] == 32
         and report['original_cases'] == CORPUS_CASES and report['whole_witness_requests_executed'] == 0,
         'Actual execution extent differs from the declared bounded domain')
    return {'status': 'OWNED_SIGNING_READBACK_PASS', 'original_cases': CORPUS_CASES,
            'actual_owned_calls': total_calls, 'actual_signatures': total_signatures,
            'actual_private_lifecycle_calls': total_private,
            'witness_deadline_qualified': False, 'whole_chain_native': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--source-root', type=Path)
    args = parser.parse_args()
    print(json.dumps(validate(args.evidence, args.source_root), sort_keys=True))
