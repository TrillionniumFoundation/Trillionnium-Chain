"""Build the retained HIA recovery digest entries for a current Rust carrier.

These are the existing HIA context and checkpoint programs. The producer gives
each byte entry a distinct native symbol, preserving every original function.
It performs no hash calculation and supplies no successful digest result.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
AUTHORITY_SCHEMA = 'trnm.hia.recovery-digests-native-authority.v47'
ROLE_NAMES = ('context', 'checkpoint')
ROLE_SOURCE = {
    'context': 'hia/src/service_settlement/generation_recovery_context_v3.hepta',
    'checkpoint': 'hia/src/service_settlement/generation_recovery_checkpoint_v3.hepta',
}
FROZEN_INPUTS = frozenset((*ROLE_SOURCE.values(), 'hia/src/crypto/sha512_arena.hepta',
    'hia/tools/toolchain.py', 'hia/toolchain.lock.json',
    'hia/platform/generation_streaming_prepare_v32/build_static.py'))


def ordinary(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.resolve(strict=True) != path:
        raise ValueError('Expected a canonical regular recovery input: ' + str(path))
    return path.read_bytes()


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}



# Complete immutable V47 pair contract; independent of the JSON being admitted.
EXPECTED_AUTHORITY = {'complete_actual_registry_captured_per_build_interval': True,
 'component_fragment': {'src/service_settlement/generation_recovery_checkpoint_v3.hepta': [{'functions': ['sha512_arena',
                                                                                                          'sha512_padding_byte',
                                                                                                          'sha512_rotr64',
                                                                                                          'sha512_work_load64',
                                                                                                          'sha512_work_store64',
                                                                                                          'sha512_state_init',
                                                                                                          'sha512_compress',
                                                                                                          'sha512_load64',
                                                                                                          'sha512_store64'],
                                                                                            'source': 'src/crypto/sha512_arena.hepta'}],
                        'src/service_settlement/generation_recovery_context_v3.hepta': [{'functions': ['sha512_arena',
                                                                                                       'sha512_padding_byte',
                                                                                                       'sha512_rotr64',
                                                                                                       'sha512_work_load64',
                                                                                                       'sha512_work_store64',
                                                                                                       'sha512_state_init',
                                                                                                       'sha512_compress',
                                                                                                       'sha512_load64',
                                                                                                       'sha512_store64'],
                                                                                         'source': 'src/crypto/sha512_arena.hepta'}]},
 'full_current_consumer_qualified': False,
 'new_hia_algorithm_or_schema_added': False,
 'production_activation': False,
 'roles': {'checkpoint': {'archive': 'libtrnm_generation_recovery_checkpoint_v47.a',
                          'composed_identity': {'bytes': 37205,
                                                'sha256': 'b54b174e7900e5ad014e68fb6d0b0fca6d1102ef888859fc71919c2b51a2f8b1'},
                          'core_sha256': '647d82f08aec2688b5ca1ef60f4ed5c310a656875bf5a79c410c1e8faf8b802a',
                          'entry': 'f0',
                          'functions': 11,
                          'input_bytes': 104,
                          'internal_error_code': 103,
                          'malformed_request_code': 101,
                          'minimum_output_bytes': 72,
                          'minimum_work_bytes': 133120,
                          'public': 'trnm_g47_recovery_checkpoint',
                          'sequence_overflow_code': 1,
                          'short_buffers_code': 102,
                          'source': 'hia/src/service_settlement/generation_recovery_checkpoint_v3.hepta',
                          'source_identity': {'bytes': 6257,
                                              'sha256': 'e6a0abde3d13699feae44e1595340aea6aa84f31f45ece5c81dd33f642d63412'},
                          'success_code': 0},
           'context': {'archive': 'libtrnm_generation_recovery_context_v47.a',
                       'composed_identity': {'bytes': 34251,
                                             'sha256': '24a58028ce0eaf7a653f27a7fb4ad7c8d3c7252ae0c0688b381c52beb3f4f081'},
                       'core_sha256': '6639e64544708d8a3ed8c510c22c1dd761db3431b087e881c397cb6fa526651f',
                       'entry': 'f0',
                       'functions': 11,
                       'input_bytes': 132,
                       'internal_error_code': 103,
                       'malformed_request_code': 101,
                       'minimum_output_bytes': 64,
                       'minimum_work_bytes': 133120,
                       'public': 'trnm_g47_recovery_context',
                       'sequence_overflow_code': None,
                       'short_buffers_code': 102,
                       'source': 'hia/src/service_settlement/generation_recovery_context_v3.hepta',
                       'source_identity': {'bytes': 3303,
                                           'sha256': '58da77d865ccce74199214e9a5336a4c078801327a0c7f64617bf77d6069bc18'},
                       'success_code': 0}},
 'schema': 'trnm.hia.recovery-digests-native-authority.v47',
 'source_inputs': {'hia/platform/generation_streaming_prepare_v32/build_static.py': {'bytes': 4519,
                                                                                     'sha256': '2e30a521e2696da87b18e2c3cdaf1f4021ad020092619ab79acc58d461a08a16'},
                   'hia/src/crypto/sha512_arena.hepta': {'bytes': 33204,
                                                         'sha256': 'ca215a8059b0c3d459f852e8c9e5e86924a7a051b2d27595580097be51677e02'},
                   'hia/src/service_settlement/generation_recovery_checkpoint_v3.hepta': {'bytes': 6257,
                                                                                          'sha256': 'e6a0abde3d13699feae44e1595340aea6aa84f31f45ece5c81dd33f642d63412'},
                   'hia/src/service_settlement/generation_recovery_context_v3.hepta': {'bytes': 3303,
                                                                                       'sha256': '58da77d865ccce74199214e9a5336a4c078801327a0c7f64617bf77d6069bc18'},
                   'hia/toolchain.lock.json': {'bytes': 221,
                                               'sha256': '8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71'},
                   'hia/tools/toolchain.py': {'bytes': 14370,
                                              'sha256': 'c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63'}},
 'stored_domains_and_schemas_changed': False,
 'toolchain_revision': 'f33d8da316de8fdf27b504371f1a5310997ff548',
 'unrelated_component_registration_frozen': False}

def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('Duplicate recovery authority or registry field')
    return result


def same_typed(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return set(actual) == set(expected) and all(
            same_typed(actual[key], value) for key, value in expected.items())
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(
            same_typed(left, right) for left, right in zip(actual, expected))
    return actual == expected


def bind(root, role):
    root = Path(root).resolve(strict=True)
    if HERE != root / 'hia/platform/generation_recovery_digests_v47':
        raise ValueError('Recovery producer belongs to another source root')
    if role not in ROLE_NAMES:
        raise ValueError('Choose the explicit context or checkpoint role')
    authority_bytes = ordinary(HERE / 'native-abi.json')
    authority = json.loads(authority_bytes, object_pairs_hook=unique_object)
    if not same_typed(authority, EXPECTED_AUTHORITY):
        raise ValueError('Recovery complete typed authority contract differs')
    declaration = authority['roles'][role]
    if set(authority['source_inputs']) != FROZEN_INPUTS:
        raise ValueError('Recovery authority omitted or changed a frozen input role')
    captured = {HERE / 'native-abi.json': authority_bytes,
                HERE / 'build_static.py': ordinary(HERE / 'build_static.py')}
    for relative, expected in authority['source_inputs'].items():
        path = root / relative
        raw = ordinary(path)
        if identity(raw) != expected:
            raise ValueError('Frozen recovery input changed: ' + relative)
        captured[path] = raw
    registry_path = root / 'hia/components.json'
    registry_raw = ordinary(registry_path)
    registry = json.loads(registry_raw, object_pairs_hook=unique_object)['includes']
    wanted_profiles = {path.removeprefix('hia/') for path in ROLE_SOURCE.values()}
    if set(authority['component_fragment']) != wanted_profiles:
        raise ValueError('Recovery authority omitted an exact component profile')
    for profile, rows in authority['component_fragment'].items():
        if not same_typed(registry.get(profile), rows):
            raise ValueError('Recovery selected component composition differs')
    # Unrelated component registration is not frozen into this pair of programs.
    # The complete actual registry is still captured across every build interval.
    captured[registry_path] = registry_raw
    source = root / declaration['source']
    if identity(ordinary(source)) != declaration['source_identity']:
        raise ValueError('Recovery HIA source differs from its admitted role')
    return declaration, captured


def emit(root, output, backend, role, compiler=None, compiler_sha256=None):
    root = Path(root).resolve(strict=True)
    output = Path(output).resolve(strict=True)
    if not output.is_dir() or any(output.iterdir()) or output.is_relative_to(root):
        raise ValueError('Use a fresh empty recovery output outside the source tree')
    declaration, captured = bind(root, role)
    sys.path.insert(0, str(root))
    from hia.tools import toolchain
    from hia.platform.generation_streaming_prepare_v32 import build_static as retained
    for module, relative in (
        (toolchain, 'hia/tools/toolchain.py'),
        (retained, 'hia/platform/generation_streaming_prepare_v32/build_static.py'),
    ):
        if Path(module.__file__).resolve(strict=True) != root / relative:
            raise ValueError('Recovery helper belongs to another producer')
        captured[root / relative] = ordinary(root / relative)
    checked, composed, _, _, inputs = toolchain.checked_source(root / declaration['source'])
    if (identity(composed) != declaration['composed_identity']
            or checked.sha256 != declaration['core_sha256']
            or len(checked.as_dict()['functions']) != declaration['functions']):
        raise ValueError('Recovery composition or checked Core differs')
    for path, raw in inputs:
        if path in captured and captured[path] != raw:
            raise ValueError('Recovery input changed between authority and composition')
        captured[path] = raw
    options = {}
    if backend == 'selfhost':
        if compiler is None or compiler_sha256 is None:
            raise ValueError('Selfhost recovery emission requires the actual compiler pin')
        options = {'compiler': str(Path(compiler).resolve(strict=True)),
                   'compiler_sha256': compiler_sha256}
    elif backend != 'direct' or compiler is not None or compiler_sha256 is not None:
        raise ValueError('Choose an explicit backend without a compiler fallback')
    raw_path = output / (role + '-raw.o')
    object_path = output / (role + '.o')
    receipt, emitted = toolchain.build_native(root / declaration['source'], raw_path,
        byte_exports=('f0',), kind='object', backend=backend, **options)
    migration = receipt.get('chain_migration', {})
    if (migration.get('core_sha256') != declaration['core_sha256']
            or migration.get('composed_source_sha256') != declaration['composed_identity']['sha256']
            or len(emitted['functions']) != declaration['functions']):
        raise ValueError('Actual emitted recovery program differs from its Core authority')
    exports = retained.public_symbols(raw_path)
    if 'f0' not in exports or len(exports) != len(set(exports)):
        raise ValueError('Actual recovery object omitted or duplicated its byte entry')
    public = declaration['public']
    normalize = ['objcopy', '--redefine-sym=f0=' + public]
    normalize += ['--localize-symbol=' + name for name in exports if name != 'f0']
    normalize += [str(raw_path), str(object_path)]
    retained.run(normalize)
    if retained.public_symbols(object_path) != [public]:
        raise ValueError('Recovery object exposes another entry')
    archive = output / declaration['archive']
    archive_argv = ['ar', 'rcsD', str(archive), str(object_path)]
    retained.run(archive_argv)
    for path, raw in captured.items():
        if ordinary(path) != raw:
            raise ValueError('Recovery source changed during actual emission: ' + str(path))
    result = {
        'schema': 'trnm.hia.recovery-digest-static.v47',
        'status': 'NATIVE_STATIC_ARCHIVE_EMITTED_NOT_EXECUTED',
        'role': role, 'backend': backend, 'public': public,
        'source': declaration['source'], 'compiler_receipt': receipt,
        'raw_identity': identity(ordinary(raw_path)),
        'object_identity': identity(ordinary(object_path)),
        'archive_identity': identity(ordinary(archive)),
        'normalization_argv': normalize, 'archive_argv': archive_argv,
        'source_sha256': {path.relative_to(root).as_posix(): identity(raw) for path, raw in captured.items()},
        'native_calls_executed': 0, 'rust_hash_implementation_in_archive': False,
        'native_consumer_integrated': False, 'original_rust_compared': False,
        'whole_chain_native': False, 'production_activation': False,
    }
    (output / 'v47-native-build.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--backend', choices=('direct', 'selfhost'), required=True)
    parser.add_argument('--role', choices=ROLE_NAMES, required=True)
    parser.add_argument('--compiler', type=Path)
    parser.add_argument('--compiler-sha256')
    args = parser.parse_args()
    report = emit(args.repository_root, args.output, args.backend, args.role,
                  args.compiler, args.compiler_sha256)
    print(json.dumps({key: report[key] for key in ('schema', 'status', 'role', 'backend', 'public')}))


if __name__ == '__main__':
    main()
