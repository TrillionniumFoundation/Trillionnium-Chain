#!/usr/bin/env python3
'Execute retained generation-witness-optimized-native-stack-v30 native observations under genuine current V48/V64 admission.\n\nThe separately versioned source route preserves the historical driver. Native\ncommands, deadlines, observers, comparison counts and refusal gates are retained.\nHistorical execution is not current qualification.'
import argparse
from contextlib import contextmanager
import copy
import importlib
import json
import os
from pathlib import Path
import stat
import sys
import traceback

CI_ROOT = Path(__file__).resolve().parent
if str(CI_ROOT) not in sys.path:
    sys.path.insert(0, str(CI_ROOT))
if __name__ == '__main__':
    import hia_exact_ci_python as python_entry
    if Path(python_entry.__file__).resolve(strict=True) != CI_ROOT / 'hia_exact_ci_python.py':
        raise RuntimeError('The canonical Python entry came from another producer')
    python_entry.reexec_canonical_python()

import hia_exact_ci_inputs_v32 as inputs
import hia_current_profiles_current_v48_v64 as current_profile
import hia_current_graph_compat_v37 as compat
if Path(compat.__file__).resolve(strict=True) != CI_ROOT / 'hia_current_graph_compat_v37.py':
    raise RuntimeError('Current graph pair reader belongs to another producer')
inputs.require(Path(inputs.__file__).resolve(strict=True) == CI_ROOT / 'hia_exact_ci_inputs_v32.py',
               'Current input admission belongs to another producer')
import run_generation_witness_request_v16 as original_lineage

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
SCHEMA = 'trnm.hia-current-profile.generation-witness-optimized-native-stack-v30.v48-v64'
INPUT_SCHEMA = 'trnm.hia-public-exact-ci-inputs.current-v48-v64'
GRAPH_SCHEMA = 'trnm.generation-current-producer-graph.v48-v64'
RETAINED_DRIVER = 'scripts/ci/run_generation_witness_optimized_native_stack_v30.py'
RETAINED_DRIVER_IDENTITY = {'bytes': 14802,
    'sha256': '85a483414409477369c8293dd93cd57176f9f385bebb1ab29fb02da91f38ab42'}
CI_FILES = (
    'scripts/ci/run_generation_witness_optimized_native_stack_current_v1.py',
    RETAINED_DRIVER,
    '.github/workflows/generation-witness-optimized-native-stack-v30.yml',
    'scripts/ci/test_generation_witness_optimized_native_stack_current_v1.py',
    'scripts/ci/run_generation_witness_request_v16.py',
    'scripts/ci/hia_exact_ci_inputs.py',
    'scripts/ci/hia_exact_ci_inputs_v32.py',
    'scripts/ci/hia_exact_ci_graph_v32.py',
    'scripts/ci/hia_exact_ci_graph_v33.py',
    'scripts/ci/test_hia_exact_ci_graph_v33.py',
    'scripts/ci/hia_exact_ci_python.py',
    'scripts/ci/test_hia_exact_ci_python.py',
    'scripts/ci/hia_current_graph_compat_v37.py',
    'scripts/ci/test_hia_current_graph_compat_v37.py',
    'scripts/ci/hia_exact_ci_graph_v37.py',
    'scripts/ci/test_hia_exact_ci_graph_v37.py',
    'scripts/ci/test_hia_exact_ci_inputs_v37.py',
)
CI_FILES = (*CI_FILES, *current_profile.source_files('generation-witness-optimized-native-stack-v30'))


def retained_driver_identity():
    path = ROOT / RETAINED_DRIVER
    info = path.lstat()
    inputs.require(path.resolve(strict=True) == path and stat.S_ISREG(info.st_mode)
                   and info.st_nlink == 1 and inputs.identity(path) == RETAINED_DRIVER_IDENTITY,
                   'The complete retained V30 driver source changed')
    return inputs.identity(path)


def load_current_inputs(path, expected_head):
    """Admit the actual V42 source and matching inputs.v8 without projection."""
    retained_driver_identity()
    return current_profile.load_inputs('generation-witness-optimized-native-stack-v30', path, ROOT, expected_head)


def exact(actual, expected, reason):
    inputs.require(json.dumps(actual, sort_keys=True, allow_nan=False) ==
                   json.dumps(expected, sort_keys=True, allow_nan=False), reason)


@contextmanager
def reader_environment(prepared, env):
    names = ('HIA_TOOLCHAIN_ROOT', 'HIA_NATIVE_COMPILER', 'HIA_NATIVE_COMPILER_SHA256')
    scoped = {name: env[name] for name in names}
    inputs.require(Path(scoped['HIA_TOOLCHAIN_ROOT']).resolve(strict=True) ==
                   Path(prepared['hepta']).resolve(strict=True),
                   'The parent reader toolchain differs from the prepared input')
    inputs.require(Path(scoped['HIA_NATIVE_COMPILER']).resolve(strict=True) ==
                   Path(prepared['compiler']['executable']).resolve(strict=True)
                   and scoped['HIA_NATIVE_COMPILER_SHA256'] == inputs.COMPILER,
                   'The parent reader compiler differs from the prepared input')
    previous = {name: os.environ.get(name) for name in names}
    try:
        for name, value in scoped.items():
            os.environ[name] = value
        yield
    finally:
        for name, value in previous.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def validate_observation(gate, observed, original_root):
    module = importlib.import_module('hia.platform.generation_witness_optimized_native_stack_v30.readback')
    inputs.require(module.ROOT == ROOT, 'The native composition reader was imported from another producer')
    return module.validate(gate, observed, original_root)


def validate_receipt_rejections(gate, observed, original_root):
    mutations = (
        ('scope', lambda x: x.update(whole_chain_native=True)),
        ('reuse', lambda x: x.update(old_original_libraries_reused=True)),
        ('source', lambda x: x['sources'].pop(next(iter(x['sources'])))),
        ('image', lambda x: x['builds']['selfhost']['image'].update(sha256='00' * 32)),
        ('original_fresh', lambda x: x['original_build'].update(fresh_locked_offline_original_build=False)),
        ('process_order', lambda x: x['commands'][-1]['argv'].__setitem__(1, '--native')),
        ('native_checkpoint', lambda x: x['native']['selfhost']['cases'][0].update(checkpoint='00' * 72)),
        ('census', lambda x: x['census'].update(actual_service_exchanges=31)),
        ('all_error_overclaim', lambda x: x.update(all_error_domains_qualified=True)),
        ('host_physical_proxy', lambda x: x.update(host_physical_callback_used=True)),
        ('missing_cache_carrier', lambda x: x.update(v24_owned_cache_carrier_integrated=False)),
        ('missing_optimized_authority', lambda x: x.update(v28_optimized_auth_integrated=False)),
        ('old_authority_source', lambda x: x['authority_profile'].update(source='hia/platform/pq_sign_matrix_cache_v24/auth.hepta')),
        ('old_authority_core', lambda x: x['authority_profile']['core_counts'].update(operations=7435)),
        ('missing_linux_io', lambda x: x.update(direct_linux_physical_integrated=False)),
        ('object_census', lambda x: x['builds']['direct'].update(native_object_count=12)),
        ('original_observer', lambda x: x['original_build']['observer'].update(sha256='00' * 32)),
        ('missing_error_case', lambda x: x['errors']['selfhost']['cases'].pop()),
        ('changed_errno', lambda x: x['errors']['selfhost']['cases'][2].update(typed_errno=0)),
        ('cleared_followup_cas', lambda x: x['errors']['direct']['cases'][7].update(followup_cas_flag=0)),
        ('fake_native_clock', lambda x: x['errors']['selfhost'].update(real_clock='fake')),
        ('error_close_census', lambda x: x['error_census'].update(actual_native_owner_closes=27)),
        ('host_error_proxy', lambda x: x['errors']['selfhost'].update(host_physical_callback_functions=1)),
        ('partial_prefix_promoted', lambda x: x['errors']['selfhost']['cases'][1]['physical'][0].update(v16_effect_response='51' * 7)),
    )
    rejected = []
    for name, mutate in mutations:
        candidate = copy.deepcopy(observed)
        mutate(candidate)
        try:
            validate_observation(gate, candidate, original_root)
        except (ValueError, KeyError, AssertionError):
            rejected.append(name)
        else:
            raise ValueError('The independent reader accepted an altered actual receipt: ' + name)
    module = importlib.import_module('hia.platform.generation_witness_optimized_native_stack_v30.readback')
    for backend, kind, artifact, source, receipt_key in (
        ('selfhost', 'object', 'optimized-auth.o', 'hia/platform/pq_sign_optimized_v28/auth.hepta', 'cache'),
        ('direct', 'shared', 'native-v24-owner/owned-emitter.so',
         'hia/platform/pq_sign_matrix_cache_v24/owned_emitter.hepta', 'owner')):
        directory = gate / (backend + '-build')
        built = json.loads((directory / 'build.json').read_bytes())
        receipt = (built['pq_units']['auth']['receipt'] if receipt_key == 'cache' else
                   json.loads((directory / 'native-v24-owner/build.json').read_bytes())['emitter_build'])
        changes = (
            ('core', lambda x: x['chain_migration'].update(core_sha256='00' * 32)),
            ('artifact', lambda x: x.update(artifact_sha256='00' * 32)),
            ('fallback', lambda x: x['claims'].update(fallback_used=True)),
            ('entry', lambda x: x.update(exports=['fake_entry'])),
        )
        if backend == 'selfhost':
            changes += (('compiler_wire', lambda x: x.update(compiler_wire_sha256='00' * 32)),)
        for label, mutate in changes:
            candidate = copy.deepcopy(receipt)
            mutate(candidate)
            try:
                module.native_receipt(ROOT / source, directory / artifact, candidate, backend, kind)
            except (ValueError, KeyError, AssertionError):
                rejected.append(backend + '_' + receipt_key + '_' + label)
            else:
                raise ValueError('Altered actual compiler provenance was accepted: ' + label)
    return {'rejected': rejected, 'checks': len(rejected), 'new_native_calls': 0,
            'original_evidence_modified': False}


def qualify(input_receipt, expected_head, output, original_root):
    output, original_root = Path(output).resolve(), Path(original_root).resolve(strict=True)
    inputs.require(not output.exists() and not output.is_relative_to(ROOT)
                   and not output.is_relative_to(original_root), 'Fresh external CI evidence is required')
    output.mkdir(parents=True)
    module = importlib.import_module('hia.platform.generation_witness_optimized_native_stack_v30.qualify')
    result = {'schema': SCHEMA, 'status': 'FAIL',
              'expected_head': expected_head, 'ordinary_owned_transport_qualified': False,
              'native_signing_and_linux_io_qualified': False, 'fixed_native_unix_error_paths_qualified': False,
              'old_results_reused': False, 'source_unchanged': False,
              'native_profile': 'hia.platform.generation_witness_optimized_native_stack_v30.qualify',
              'original_v25_failure_superseded': False,
              **{flag: False for flag in module.FALSE_FLAGS}}
    before = lineage_before = original_before = None
    try:
        prepared, env = load_current_inputs(input_receipt, expected_head)
        result['current_input_receipt'] = {'schema': prepared['schema'],
            'producer_graph_schema': prepared['producer_graph']['schema'],
            **inputs.identity(input_receipt)}
        result['retained_driver_source'] = retained_driver_identity()
        scoped = {'RUSTC': prepared['tools']['rustc']['path'], 'CARGO_PROFILE_DEV_DEBUG': '0'}
        inputs.require(all(prepared['env'][key] == value and env[key] == value for key, value in scoped.items()),
                       'The prepared original Rust build environment changed')
        for key in scoped:
            del env[key]
        result['prepared_build_only_environment'] = scoped
        before = inputs.source_snapshot(ROOT, expected_head)
        inputs.save(output / 'producer-before.json', before)
        result['ci_sources'] = {name: before['sources'][name] for name in CI_FILES}
        lineage_before = original_lineage.lineage_snapshot()
        inputs.save(output / 'original-lineage-before.json', lineage_before)
        original_before = module.original_snapshot(original_root)
        inputs.save(output / 'original-before.json', original_before)
        gate = output / 'qualification'
        process = inputs.run(output, 'actual-native-signing-and-linux-io',
            [sys.executable, '-B', '-m', 'hia.platform.generation_witness_optimized_native_stack_v30.qualify',
             '--original-root', original_root, '--output', gate], cwd=ROOT, env=env, timeout=2400, check=False)
        result['gate_exit_code'] = process.returncode
        observed = None
        if (gate / 'result.json').is_file():
            result['qualification_receipt'] = inputs.identity(gate / 'result.json')
            observed = json.loads((gate / 'result.json').read_bytes())
            result['gate_status'] = observed.get('status')
        inputs.require(process.returncode == 0 and observed is not None,
                       'Fresh cached signing and direct Linux typed transport failed: ' +
                       str(observed.get('error') if observed else 'no terminal qualification receipt'))
        with reader_environment(prepared, env):
            evidence = validate_observation(gate, observed, original_root)
        source_map = dict(before['sources'])
        source_map.update({name: {key: value[key] for key in ('bytes', 'sha256')}
                           for name, value in lineage_before['formal_inputs'].items()})
        maps = [observed['sources'], *(value['sources'] for value in evidence['builds'].values())]
        for sources in maps:
            inputs.require(type(sources) is dict and sources, 'Missing an actual native source roster')
            for name, expected in sources.items():
                path = Path(name)
                inputs.require(path.is_absolute() and path.resolve(strict=True) == path and path.is_relative_to(ROOT),
                               'An actual producer input escaped its admitted root')
                exact(expected, source_map[path.relative_to(ROOT).as_posix()],
                      'A native input differs from the exact triggering commit')
                exact(inputs.identity(path), expected, 'A native input changed after actual execution')
        result['validated_evidence'] = {'census': evidence['census'], 'error_census': evidence['error_census'],
            'all_actual_native_objects_rechecked': evidence['all_actual_native_objects_rechecked'],
            'actual_native_and_original_process_order_verified': True,
            'new_native_calls_in_readback': 0}
        with reader_environment(prepared, env):
            result['reader_rejections'] = validate_receipt_rejections(gate, observed, original_root)
        exact(observed['original_source'], original_before, 'The actual original source domain differs')
        load_current_inputs(input_receipt, expected_head)
        result.update(status='PENDING_SOURCE_INTERVAL', actual_counts=observed['census'],
                      actual_error_counts=observed['error_census'],
                      native_images={name: value['image'] for name, value in observed['builds'].items()})
    except Exception as error:
        result.update(status='FAIL', failure=repr(error))
        (output / 'failure.txt').write_text(traceback.format_exc())
    finally:
        if before is not None and lineage_before is not None and original_before is not None:
            try:
                after = inputs.source_snapshot(ROOT, expected_head)
                lineage_after = original_lineage.lineage_snapshot()
                original_after = module.original_snapshot(original_root)
                inputs.save(output / 'producer-after.json', after)
                inputs.save(output / 'original-lineage-after.json', lineage_after)
                inputs.save(output / 'original-after.json', original_after)
                inputs.require(before == after and lineage_before == lineage_after and original_before == original_after,
                               'The actual producer/original source interval changed')
                result['source_unchanged'] = True
            except Exception as error:
                result.update(status='FAIL', source_interval_failure=repr(error))
                (output / 'source-interval-failure.txt').write_text(traceback.format_exc())
        if result['status'] == 'PENDING_SOURCE_INTERVAL' and result['source_unchanged']:
            result.update(status='PASS', ordinary_owned_transport_qualified=True, native_signing_and_linux_io_qualified=True,
                          fixed_native_unix_error_paths_qualified=True)
        inputs.save(output / 'result.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--expected-head', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--original-root', type=Path, required=True)
    args = parser.parse_args()
    result = qualify(args.inputs, args.expected_head, args.output, args.original_root)
    summary = {key: result[key] for key in ('status', 'expected_head', 'ordinary_owned_transport_qualified',
                                         'native_signing_and_linux_io_qualified', 'fixed_native_unix_error_paths_qualified')}
    if result['status'] != 'PASS':
        summary['failure'] = result.get('failure', result.get('source_interval_failure'))
    print(json.dumps(summary))
    raise SystemExit(0 if result['status'] == 'PASS' else 1)


if __name__ == '__main__':
    main()
