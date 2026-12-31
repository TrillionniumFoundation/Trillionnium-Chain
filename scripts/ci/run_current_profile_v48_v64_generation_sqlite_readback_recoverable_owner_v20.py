#!/usr/bin/env python3
'Execute retained generation-sqlite-readback-recoverable-owner-v20 native observations under genuine current V48/V64 admission.\n\nThe separately versioned source route preserves the historical driver. Native\ncommands, deadlines, observers, comparison counts and refusal gates are retained.\nHistorical execution is not current qualification.'
import argparse
import json
from pathlib import Path
import stat
import sys
import traceback

import hia_exact_ci_inputs as inputs
import hia_current_profiles_current_v48_v64 as current_profile
import run_generation_witness_request_v16 as original_lineage

ROOT = Path(__file__).resolve().parents[2]
PROFILE = ROOT / 'hia/platform/generation_sqlite_readback_recoverable_owner_v20'
CI_FILES = (
    'scripts/ci/run_generation_sqlite_readback_recoverable_owner_v20.py',
    '.github/workflows/generation-sqlite-readback-recoverable-owner-v20.yml',
)
CI_FILES = (*CI_FILES, *current_profile.source_files('generation-sqlite-readback-recoverable-owner-v20'))
COUNTS = {'actual_native_constructor_cases': 12, 'actual_native_retained_close_cases': 8,
          'actual_retained_handles_recovered': 6, 'actual_physical_contexts_released': 20}
NATIVE_OBJECTS = (
    'pq-owned.o', 'pq-auth-private.o', 'pq-verify-private.o', 'pq-profile-private.o',
    'v16-carrier.o', 'v16-step-private.o', 'binding-private.o', 'admission-private.o',
    'v17-carrier.o', 'v11-carrier.o', 'v11-step-private.o', 'v11-snapshot-private.o',
    'frame-private.o', 'cleanup-private.o', 'callback-private.o', 'carrier.o',
)
PROVIDER_OBJECTS = ('provider-sqlite.o', 'provider-witness.o', 'provider-provider.o')
LINK_FLAGS = '-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none,--no-relax,-Bsymbolic-functions'
TEST_EXPORTS = {'trnm_test_v20_control', 'trnm_test_v20_close_calls'}
TRUE_FLAGS = ('source_interval_unchanged', 'unchanged_predecessor_sources',
              'production_images_exclude_fault_wrapper', 'constructor_error_priority_preserved',
              'retained_constructor_handle_recovered')
FALSE_FLAGS = ('all_error_domains_qualified', 'request_or_readback_service_qualified',
               'whole_chain_native', 'production_activation')


def exact(actual, expected, message):
    # JSON comparison also distinguishes true from 1 and 0 from 0.0.
    inputs.require(json.dumps(actual, sort_keys=True, allow_nan=False) ==
                   json.dumps(expected, sort_keys=True, allow_nan=False), message)


def file_identity(path):
    path = Path(path)
    info = path.lstat()
    inputs.require(path.is_absolute() and path.resolve(strict=True) == path
                   and stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
                   'Ordinary canonical evidence file required: ' + str(path))
    return inputs.identity(path)


def check_commands(directory, commands):
    inputs.require(type(commands) is list and commands, 'Missing actual command observations')
    streams = []
    for index, row in enumerate(commands):
        exact({key: row[key] for key in ('cwd', 'returncode', 'timed_out', 'timeout_seconds')},
              {'cwd': str(ROOT), 'returncode': 0, 'timed_out': False, 'timeout_seconds': 60},
              'Actual native command failed or changed its execution domain')
        inputs.require(type(row['argv']) is list and row['argv']
                       and all(type(arg) is str for arg in row['argv']), 'Invalid native command argv')
        prefix = 'command-' + str(index).zfill(3)
        record = {'stdin': file_identity(directory / (prefix + '.stdin.raw'))}
        for stream in ('stdout', 'stderr'):
            name = prefix + '.' + stream + '.raw'
            record[stream] = file_identity(directory / name)
            exact(row[stream], {'path': name, **record[stream]}, 'Actual retained command stream changed')
        streams.append(record)
    return streams


def symbols(raw):
    names = [line.split()[-1] for line in raw.decode().splitlines() if line.strip()]
    inputs.require(len(names) == len(set(names)), 'Duplicate defined public symbol')
    return set(names)


def expected_cases(injected):
    if not injected:
        return [
            {'case': 'normal', 'status': 0, 'physical_releases': 1, 'destructor_reentry': [107] * 6},
            *({'case': name, 'status': code, 'physical_releases': 1} for name, code in (
                ('readback_rejected', 117), ('binding_before_readback', 114),
                ('context_before_binding', 123), ('wrong_live_key_kind', 110))),
            {'case': 'descriptor_retains', 'status': 199,
             'physical_releases_before_caller_close': 0, 'physical_releases_after_caller_close': 1},
        ]
    cases = []
    for name, closes, calls in (
            ('repeated_busy_then_release', [107, 0], 3),
            ('unexpected_retained_status', [0], 2),
            ('consuming_close_error', [118], 2)):
        cases.append({'case': name, 'constructor_status': 119, 'constructor_error': 117,
                      'ordinary_api_statuses': [119] * 4, 'close_statuses': closes,
                      'nested_close_calls': calls, 'physical_releases': 1,
                      'destructor_reentry': [107] * 6, 'caller_buffers_unchanged': True})
    cases.append({'case': 'constructor_consumed_close_error', 'status': 117,
                  'nested_close_calls': 1, 'physical_releases': 1, 'retained_owner': False})
    return cases


def check_probe(observed, image, injected):
    exact(observed, {'schema': 'trnm.generation-recoverable-owner-probe.v20', 'status': 'PASS',
          'fault_injection': injected, 'image_sha256': file_identity(image)['sha256'],
          'actual_native_pq_and_nested_owners': True, 'sealed_native_image': True,
          'cases': expected_cases(injected), 'all_error_domains_qualified': False,
          'request_or_readback_service_qualified': False, 'whole_chain_native': False},
          'Actual constructor/retained-close case census or result schema differs')


def check_build(directory, backend, row, exports):
    receipt = directory / 'build.json'
    exact(file_identity(receipt), row['build'], 'Native build receipt changed')
    build = json.loads(receipt.read_bytes())
    required = {
        'schema': 'trnm.generation-recoverable-owner-native-build.v20',
        'status': 'NATIVE_COMPOSITION_EMITTED_NOT_EXECUTED', 'backend': backend,
        'source_layout': 'repository', 'native_object_count': 16, 'provider_object_count': 3,
        'cleanup_only_status': 119, 'fresh_native_dependencies': True,
        'recoverable_constructor_ownership': True, 'original_constructor_check_order_preserved': True,
        'same_image_native_pq': True, 'current_and_cas_share_one_private_owner': True,
        'shared_generation_context_checked_in_hia': True, 'source_interval_unchanged': True,
        'test_fault_wrapper_linked': False, 'runtime_c_carrier': False,
        'host_crypto_callback_used': False, 'constructor_cases_executed': False,
        'constructor_composition_executed': False, 'normal_protocol_qualified': False,
        'provider_boundaries_retired': False, 'external_authenticated_current_provider': False,
        'whole_chain_native': False, 'production_activation': False,
    }
    exact({key: build[key] for key in required}, required, 'Native production build scope differs')
    image = directory / 'generation-recoverable-owner-v20.so'
    exact(build['image'], str(image), 'Production image path differs')
    exact(file_identity(image), row['production_image'], 'Production image changed')
    exact(build['image_identity'], row['production_image'], 'Production image receipt differs')
    exact(build['public_exports'], sorted(exports), 'Production public exports differ')
    inputs.require(set(build['dependency_objects']) == set(NATIVE_OBJECTS)
                   and set(build['provider_objects']) == set(PROVIDER_OBJECTS)
                   and set(build['linked_machine_readback']) == set(NATIVE_OBJECTS),
                   'Production native/provider object roster differs')
    for group in ('dependency_objects', 'provider_objects'):
        for name, expected in build[group].items():
            exact(file_identity(directory / name), expected, 'Actual linked object changed: ' + name)
    for observation in build['linked_machine_readback'].values():
        inputs.require(observation['actual_native_targets_bound_inside_image'] is True
                       and observation['complete_text_equal_after_exact_relocations'] is True,
                       'Actual linked HIA instruction/relocation verification is missing')
    inputs.require(build['carrier']['actual_native_carrier_linked'] is True
                   and build['carrier']['assembler_reference_linked'] is False
                   and build['carrier']['native_execution']['actual_native_emission'] is True
                   and build['carrier']['native_execution']['status'] == 'PASS',
                   'Actual native carrier was not emitted and linked')
    streams = check_commands(directory, build['commands'])
    links = [command['argv'] for command in build['commands'] if '-shared' in command['argv']]
    expected_link = ['/usr/bin/cc', '-shared', LINK_FLAGS,
                     '-Wl,--version-script=' + str(PROFILE / 'exports.map'),
                     *(str(directory / name) for name in NATIVE_OBJECTS + PROVIDER_OBJECTS),
                     '-lm', '-ldl', '-lpthread', '-o', str(image)]
    exact(links, [expected_link], 'Production image did not use the exact unwrapped native object link')
    for command in build['commands']:
        inputs.require(not any('__wrap' in arg or '--wrap=' in arg or 'test-close-wrapper' in arg
                               or 'test-retained-close' in arg for arg in command['argv']),
                       'Fault injection appeared in a production build command')
    indexes = [i for i, command in enumerate(build['commands'])
               if command['argv'] == ['/usr/bin/nm', '-D', '--defined-only', str(image)]]
    inputs.require(len(indexes) == 1, 'Missing actual production export observation')
    raw = (directory / ('command-' + str(indexes[0]).zfill(3) + '.stdout.raw')).read_bytes()
    inputs.require(symbols(raw) == exports and not (symbols(raw) & TEST_EXPORTS),
                   'Production image exports include fault injection or omit native entries')
    return streams


def validate_observation(gate, observed):
    """Validate retained evidence; the CI caller separately binds the exact source interval."""
    gate = Path(gate)
    expected_keys = {'schema', 'status', 'sources', 'commands', 'backends', *COUNTS,
                     *TRUE_FLAGS, *FALSE_FLAGS}
    inputs.require(set(observed) == expected_keys, 'Ownership qualification schema keys differ')
    exact(observed['schema'], 'trnm.generation-recoverable-owner-qualification.v20', 'Wrong gate schema')
    exact(observed['status'], 'OWNERSHIP_DOMAIN_PASS', 'Actual ownership gate did not pass')
    exact({key: observed[key] for key in COUNTS}, COUNTS, 'Actual native ownership census differs')
    for flag in TRUE_FLAGS:
        inputs.require(observed[flag] is True, 'Missing ownership observation: ' + flag)
    for flag in FALSE_FLAGS:
        inputs.require(observed[flag] is False, 'Ownership qualification scope changed: ' + flag)
    inputs.require(set(observed['backends']) == {'selfhost', 'direct'}, 'Both fresh backends required')
    export_groups = json.loads((PROFILE / 'exports.json').read_bytes())
    inputs.require(set(export_groups) == {'pq_auth', 'composition'}, 'Production export groups differ')
    exports = set(export_groups['pq_auth'] + export_groups['composition'])
    inputs.require(len(export_groups['pq_auth']) == 55 and len(export_groups['composition']) == 7
                   and len(exports) == 62 and not (exports & TEST_EXPORTS), 'Production export census differs')
    commands = observed['commands']
    inputs.require(len(commands) == 11, 'Actual ownership command roster differs')
    evidence = {'qualification_streams': check_commands(gate, commands), 'build_streams': {}}
    exact(commands[0]['argv'], ['bash', str(ROOT / 'scripts/project-preflight.sh')], 'Preflight differs')
    probe_python = Path(commands[1]['argv'][0])
    # inputs.run resolves the CI interpreter before launching the gate; local
    # qualification may retain its ordinary python3 symlink spelling.
    inputs.require(probe_python.is_absolute()
                   and probe_python.resolve(strict=True) == Path(sys.executable).resolve(strict=True),
                   'The isolated probe used another Python interpreter')
    expected_argv = [commands[0]['argv']]
    for backend, start in (('selfhost', 1), ('direct', 6)):
        row = observed['backends'][backend]
        inputs.require(set(row) == {'production_image', 'fault_image', 'production', 'injected',
                                    'build', 'test_wrapper'}, 'Backend observation shape differs')
        directory = gate / backend
        evidence['build_streams'][backend] = check_build(directory, backend, row, exports)
        production_image = directory / 'generation-recoverable-owner-v20.so'
        fault_image = directory / 'test-retained-close-v20.so'
        wrapper = directory / 'test-close-wrapper.o'
        exact(file_identity(fault_image), row['fault_image'], 'Test-only fault image changed')
        exact(file_identity(wrapper), row['test_wrapper'], 'Test-only close wrapper changed')
        inputs.require(row['fault_image']['sha256'] != row['production_image']['sha256'],
                       'Fault injection and production must be separate native images')
        probe_argv = [str(probe_python), '-I', '-S', '-B', str(PROFILE / 'probe.py')]
        expected_argv.extend([
            probe_argv,
            ['/usr/bin/cc', '-std=c11', '-O2', '-fPIC', '-Wall', '-Wextra', '-Werror', '-c',
             str(ROOT / 'hia/tests/c_generation_recoverable_owner_v20_fault.c'), '-o', str(wrapper)],
            ['/usr/bin/cc', '-shared', LINK_FLAGS, '-Wl,--wrap=trnm_witness_constructor_v17_close',
             '-Wl,--version-script=' + str(directory / 'test-exports.map'),
             *(str(directory / name) for name in NATIVE_OBJECTS + PROVIDER_OBJECTS),
             str(wrapper), '-lm', '-ldl', '-lpthread', '-o', str(fault_image)],
            ['/usr/bin/nm', '-D', '--defined-only', str(fault_image)], probe_argv,
        ])
        actual_exports = (directory / 'test-exports.map').read_text()
        exact(actual_exports, (PROFILE / 'exports.map').read_text().replace('  local: *;',
              '    trnm_test_v20_control;\n    trnm_test_v20_close_calls;\n  local: *;'),
              'Test-only export map differs')
        nm_output = (gate / ('command-' + str(start + 3).zfill(3) + '.stdout.raw')).read_bytes()
        inputs.require(symbols(nm_output) == exports | TEST_EXPORTS, 'Test-only image exports differ')
        for key, name, image, injected, index in (
                ('production', 'production-observation.json', production_image, False, start),
                ('injected', 'retained-close-observation.json', fault_image, True, start + 4)):
            check_probe(row[key], image, injected)
            file_identity(directory / name)
            exact(json.loads((directory / name).read_bytes()), row[key], 'Probe sidecar differs')
            prefix = 'command-' + str(index).zfill(3)
            exact(json.loads((gate / (prefix + '.stdout.raw')).read_bytes()), row[key],
                  'Actual isolated probe output differs from the qualification receipt')
            exact(json.loads((gate / (prefix + '.stdin.raw')).read_bytes()),
                  {'image': str(image), 'sha256': file_identity(image)['sha256'], 'fault_injection': injected},
                  'Actual isolated probe selected a different image or injection mode')
    exact([command['argv'] for command in commands], expected_argv, 'Actual ownership command sequence differs')
    for index in (0, 2, 3, 4, 7, 8, 9):
        inputs.require((gate / ('command-' + str(index).zfill(3) + '.stdin.raw')).read_bytes() == b'',
                       'Unexpected input to a native compilation/inspection command')
    return evidence


def qualify(input_receipt, expected_head, output):
    output = Path(output).resolve()
    inputs.require(not output.exists() and not output.is_relative_to(ROOT), 'Fresh external CI evidence required')
    inputs.require(original_lineage.ROOT == ROOT, 'Actual predecessor lineage helper location differs')
    output.mkdir(parents=True)
    result = {'schema': 'trnm.hia-current-profile.generation-sqlite-readback-recoverable-owner-v20.v48-v64', 'status': 'FAIL',
              'expected_head': expected_head, 'ownership_domain_qualified': False,
              'old_results_reused': False, 'source_unchanged': False,
              **{flag: False for flag in FALSE_FLAGS}}
    before = lineage_before = None
    try:
        prepared, env = current_profile.load_inputs('generation-sqlite-readback-recoverable-owner-v20', input_receipt, ROOT, expected_head)
        # These two settings belong to the input preparation's Rust compilation.
        # Retain their values in evidence and use the unchanged PQ runtime guard.
        scoped = {'RUSTC': prepared['tools']['rustc']['path'], 'CARGO_PROFILE_DEV_DEBUG': '0'}
        inputs.require(all(prepared['env'][key] == value and env[key] == value for key, value in scoped.items()),
                       'Prepared Rust compilation environment changed')
        for key in scoped:
            del env[key]
        result['prepared_build_only_environment'] = scoped
        before = inputs.source_snapshot(ROOT, expected_head)
        inputs.save(output / 'producer-before.json', before)
        result['ci_sources'] = {name: before['sources'][name] for name in CI_FILES}
        lineage_before = original_lineage.lineage_snapshot()
        inputs.save(output / 'original-lineage-before.json', lineage_before)
        gate = output / 'qualification'
        process = inputs.run(output, 'native-recoverable-constructor-ownership',
            [sys.executable, '-B', '-m', 'hia.platform.generation_sqlite_readback_recoverable_owner_v20.qualify',
             '--output', gate], cwd=ROOT, env=env, timeout=1800, check=False)
        result['gate_exit_code'] = process.returncode
        inputs.require(process.returncode == 0, 'Fresh native ownership qualification failed')
        observed = json.loads((gate / 'result.json').read_bytes())
        result['qualification_receipt'] = file_identity(gate / 'result.json')
        result['validated_evidence'] = validate_observation(gate, observed)
        inputs.require(type(observed['sources']) is dict and observed['sources'], 'Missing bound native source roster')
        source_map = dict(before['sources'])
        source_map.update({name: {key: value[key] for key in ('bytes', 'sha256')}
                           for name, value in lineage_before['formal_inputs'].items()})
        for name, identity in observed['sources'].items():
            path = Path(name)
            inputs.require(path.is_absolute() and path.resolve(strict=True) == path and path.is_relative_to(ROOT),
                           'Native source is outside the admitted producer')
            exact(identity, source_map[path.relative_to(ROOT).as_posix()], 'Native source differs from exact-head admission')
            exact(file_identity(path), identity, 'Actual native source changed after qualification')
        current_profile.load_inputs('generation-sqlite-readback-recoverable-owner-v20', input_receipt, ROOT, expected_head)
        result.update(status='PENDING_SOURCE_INTERVAL', actual_counts=COUNTS,
                      production_images_exclude_fault_wrapper=True,
                      native_images={name: row['production_image'] for name, row in observed['backends'].items()},
                      separate_test_images={name: row['fault_image'] for name, row in observed['backends'].items()})
    except Exception as error:
        result.update(status='FAIL', failure=repr(error))
        (output / 'failure.txt').write_text(traceback.format_exc())
    finally:
        if before is not None:
            try:
                after = inputs.source_snapshot(ROOT, expected_head)
                inputs.save(output / 'producer-after.json', after)
                lineage_after = original_lineage.lineage_snapshot()
                inputs.save(output / 'original-lineage-after.json', lineage_after)
                inputs.require(before == after and lineage_before == lineage_after,
                               'Actual producer/lineage interval changed')
                result['source_unchanged'] = True
            except Exception as error:
                result.update(status='FAIL', source_interval_failure=repr(error))
                (output / 'source-interval-failure.txt').write_text(traceback.format_exc())
        if result['status'] == 'PENDING_SOURCE_INTERVAL' and result['source_unchanged']:
            result.update(status='PASS', ownership_domain_qualified=True)
        inputs.save(output / 'result.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--expected-head', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = qualify(args.inputs, args.expected_head, args.output)
    print(json.dumps({key: result[key] for key in ('status', 'expected_head', 'ownership_domain_qualified')}))
    raise SystemExit(0 if result['status'] == 'PASS' else 1)


if __name__ == '__main__':
    main()
