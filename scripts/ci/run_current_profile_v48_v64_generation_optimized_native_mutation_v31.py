#!/usr/bin/env python3
'Execute retained generation-optimized-native-mutation-v31 native observations under genuine current V48/V64 admission.\n\nThe separately versioned source route preserves the historical driver. Native\ncommands, deadlines, observers, comparison counts and refusal gates are retained.\nHistorical execution is not current qualification.'
import argparse
from contextlib import contextmanager
import copy
import importlib
import json
import os
from pathlib import Path
import sys
import traceback

ROOT = Path(__file__).resolve().parents[2]
CI_ROOT = ROOT / 'scripts/ci'
for entry in (ROOT, CI_ROOT):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

if __name__ == '__main__':
    import hia_exact_ci_python as python_entry
    if Path(python_entry.__file__).resolve(strict=True) != CI_ROOT / 'hia_exact_ci_python.py':
        raise RuntimeError('The canonical Python entry came from another producer')
    python_entry.reexec_canonical_python()

import hia_exact_ci_inputs as inputs
import hia_current_profiles_current_v48_v64 as current_profile
import run_generation_witness_request_v16 as original_lineage

inputs.require(Path(inputs.__file__).resolve(strict=True) == CI_ROOT / 'hia_exact_ci_inputs.py'
               and Path(original_lineage.__file__).resolve(strict=True) ==
               CI_ROOT / 'run_generation_witness_request_v16.py',
               'The actual CI admission modules came from another producer')
CI_FILES = ('scripts/ci/run_generation_optimized_native_mutation_v31.py',
            '.github/workflows/generation-optimized-native-mutation-v31.yml',
            'scripts/ci/hia_exact_ci_python.py',
            'scripts/ci/test_hia_exact_ci_python.py')
CI_FILES = (*CI_FILES, *current_profile.source_files('generation-optimized-native-mutation-v31'))


def exact(actual, expected, reason):
    inputs.require(json.dumps(actual, sort_keys=True, allow_nan=False) ==
                   json.dumps(expected, sort_keys=True, allow_nan=False), reason)


@contextmanager
def prepared_reader_environment(prepared, env):
    """Admit the same pinned tools in the parent reader and restore its scope."""
    names = ('HIA_TOOLCHAIN_ROOT', 'HIA_NATIVE_COMPILER', 'HIA_NATIVE_COMPILER_SHA256')
    selected = {name: env[name] for name in names}
    inputs.require(all(type(value) is str and value and prepared['env'][name] == value
                       for name, value in selected.items()),
                   'The independent reader toolchain differs from the admitted build environment')
    previous = {name: os.environ.get(name) for name in names}
    try:
        os.environ.update(selected)
        yield selected
    finally:
        for name, value in previous.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def validate_observation(gate, observed, original_root):
    module = importlib.import_module('hia.platform.generation_optimized_native_mutation_v31.readback')
    inputs.require(module.ROOT == ROOT, 'The native composition reader was imported from another producer')
    inputs.require(Path(module.__file__).resolve(strict=True) ==
                   ROOT / 'hia/platform/generation_optimized_native_mutation_v31/readback.py',
                   'The actual native reader module came from another producer')
    return module.validate(gate, observed, original_root)


def validate_receipt_rejections(gate, observed, original_root):
    mutations = (
        ('scope', lambda x: x.update(whole_chain_native=True)),
        ('reuse', lambda x: x.update(old_original_libraries_reused=True)),
        ('source', lambda x: x['sources'].pop(next(iter(x['sources'])))),
        ('image', lambda x: x['builds']['selfhost']['image'].update(sha256='00' * 32)),
        ('original_fresh', lambda x: x['original_build'].update(fresh_locked_offline_original_build=False)),
        ('process_order', lambda x: x['commands'][-1]['argv'].__setitem__(1, '--native')),
        ('ordinary_result', lambda x: x['native']['selfhost'].update(status='FAKE_PASS')),
        ('census', lambda x: x['census'].update(unobserved_extra_call=1)),
        ('all_error_overclaim', lambda x: x.update(all_error_domains_qualified=True)),
        ('host_physical_proxy', lambda x: x.update(host_physical_callback_used=True)),
        ('missing_cache', lambda x: x.update(v24_signing_cache_integrated=False)),
        ('missing_linux_io', lambda x: x.update(direct_linux_physical_integrated=False)),
        ('object_census', lambda x: x['builds']['direct'].update(native_object_count=32)),
        ('provider_census', lambda x: x['builds']['direct'].update(provider_object_count=2)),
        ('original_observer', lambda x: x['original_build']['observer'].update(sha256='00' * 32)),
        ('factory_result', lambda x: x['factory_ownership']['selfhost'].update(status='FAKE_PASS')),
        ('factory_overclaim', lambda x: x.update(all_constructor_error_domains_qualified=True)),
        ('factory_census', lambda x: x['factory_ownership_census'].update(unobserved_extra_call=1)),
        ('original_modified', lambda x: x['original_build'].update(original_implementation_modified=True)),
        ('inspection', lambda x: x['candidate_inspections']['direct'].update(status='FAKE_PASS')),
        ('error_result', lambda x: x['errors']['selfhost'].update(status='FAKE_PASS')),
        ('original_error_result', lambda x: x['errors']['original'].update(status='FAKE_PASS')),
        ('error_inspection', lambda x: x['error_inspections']['direct'].update(status='FAKE_PASS')),
        ('error_census', lambda x: x['error_census'].update(unobserved_extra_call=1)),
        ('missing_native_errors', lambda x: x.update(native_mutation_error_cases_qualified=False)),
        ('missing_original_error_differential', lambda x: x.update(original_error_differential_qualified=False)),
        ('old_gate_schema', lambda x: x.update(schema='trnm.generation-native-mutation-qualification.v29')),
        ('missing_optimized_authority', lambda x: x.update(v28_optimized_auth_integrated=False)),
        ('inherited_predecessor_run', lambda x: x.update(predecessor_qualification_inherited=True)),
        ('authority_source', lambda x: x['profile']['signing_authority']['source_identity'].update(sha256='00' * 32)),
        ('deadline', lambda x: x['profile'].update(original_exchange_budget_ns=500_000_000)),
        ('observer_abi', lambda x: x['profile'].update(mutation_abi_version='v31')),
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
    module = importlib.import_module('hia.platform.generation_optimized_native_mutation_v31.readback')
    for backend, kind, artifact, source, role in (
        ('selfhost', 'object', 'coordinator.o',
         'hia/platform/generation_native_mutation_v29/coordinator.hepta', 'coordinator'),
        ('direct', 'shared', 'factory-emitter.so',
         'hia/platform/generation_native_mutation_v29/factory_emitter.hepta', 'factory')):
        directory = gate / (backend + '-build') / 'retained-v29' / (backend + '-build')
        built = json.loads((directory / 'build.json').read_bytes())
        receipt = (built['units'][role]['build'] if kind == 'object'
                   else built['carriers'][role]['native_build'])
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
                module.retained_reader.native_receipt(ROOT / source, directory / artifact, candidate, backend, kind)
            except (ValueError, KeyError, AssertionError):
                rejected.append(backend + '_' + role + '_' + label)
            else:
                raise ValueError('Altered actual compiler provenance was accepted: ' + label)
    # Exercise the actual final-link source map using copied metadata only.
    # The complete original bytes and all retained build receipts stay untouched.
    directory = gate / 'selfhost-build'
    built = json.loads((directory / 'build.json').read_bytes())
    retained = json.loads((directory / 'retained-v29/selfhost-build/build.json').read_bytes())
    witness = json.loads((directory / 'optimized-v30/selfhost-build/build.json').read_bytes())
    mapping_changes = (
        ('old_signer_object', lambda x: x['object_origins']['v30-optimized-auth-private.o'].update(
            path=str(directory / 'retained-v29/selfhost-build/v27-cached-auth-private.o'))),
        ('wrong_signer_identity', lambda x: x['object_origins']['v30-optimized-auth-private.o']['identity'].update(
            sha256='00' * 32)),
        ('wrong_signer_domain', lambda x: x['object_origins']['v30-optimized-auth-private.o'].update(
            predecessor='retained_mutation')),
        ('missing_replacement_object', lambda x: x['dependency_objects'].pop('v30-optimized-auth-private.o')),
        ('old_object_reintroduced', lambda x: x['dependency_objects'].update(
            {'v27-cached-auth-private.o': retained['dependency_objects']['v27-cached-auth-private.o']})),
        ('provider_origin', lambda x: x['provider_origins']['provider-sqlite.o'].update(
            path=str(directory / 'optimized-v30/selfhost-build/provider-sqlite.o'))),
    )
    for name, mutate in mapping_changes:
        candidate = copy.deepcopy(built)
        mutate(candidate)
        try:
            module.check_object_origins(directory, 'selfhost', candidate, retained, witness)
        except (ValueError, KeyError, AssertionError):
            rejected.append(name)
        else:
            raise ValueError('The final optimized mutation accepted a substituted origin: ' + name)
    child_changes = (
        ('predecessor_receipt_swap', lambda x: x.update(
            retained_mutation=x['optimized_witness'], optimized_witness=x['retained_mutation'])),
        ('retained_receipt_substitution', lambda x: x['retained_mutation']['receipt'].update(sha256='00' * 32)),
        ('optimized_receipt_substitution', lambda x: x['optimized_witness']['receipt'].update(sha256='00' * 32)),
    )
    for name, mutate in child_changes:
        candidate = copy.deepcopy(built['predecessor_builds'])
        mutate(candidate)
        try:
            module.check_predecessor_builds(directory, 'selfhost', candidate, ROOT)
        except (ValueError, KeyError, AssertionError):
            rejected.append(name)
        else:
            raise ValueError('The V31 reader accepted a substituted child receipt: ' + name)
    return {'rejected': rejected, 'checks': len(rejected), 'new_native_calls': 0,
            'original_evidence_modified': False}


def qualify(input_receipt, expected_head, output, original_root):
    output, original_root = Path(output).resolve(), Path(original_root).resolve(strict=True)
    inputs.require(not output.exists() and not output.is_relative_to(ROOT)
                   and not output.is_relative_to(original_root), 'Fresh external CI evidence is required')
    output.mkdir(parents=True)
    module = importlib.import_module('hia.platform.generation_optimized_native_mutation_v31.qualify')
    inputs.require(Path(module.__file__).resolve(strict=True) ==
                   ROOT / 'hia/platform/generation_optimized_native_mutation_v31/qualify.py',
                   'The actual qualifier module came from another producer')
    result = {'schema': 'trnm.hia-current-profile.generation-optimized-native-mutation-v31.v48-v64', 'status': 'FAIL',
              'expected_head': expected_head, 'native_mutation_domain_qualified': False,
              'native_signing_and_linux_io_qualified': False, 'factory_ownership_qualified': False,
              'native_mutation_error_cases_qualified': False, 'original_error_differential_qualified': False,
              'old_results_reused': False, 'source_unchanged': False,
              'optimized_authority_integrated': False,
              **{flag: False for flag in module.FALSE_FLAGS}}
    before = lineage_before = original_before = None
    try:
        prepared, env = current_profile.load_inputs('generation-optimized-native-mutation-v31', input_receipt, ROOT, expected_head)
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
        process = inputs.run(output, 'actual-optimized-native-generation-mutation',
            [sys.executable, '-B', '-m', 'hia.platform.generation_optimized_native_mutation_v31.qualify',
             '--original-root', original_root, '--output', gate], cwd=ROOT, env=env, timeout=2400, check=False)
        result['gate_exit_code'] = process.returncode
        observed = None
        if (gate / 'result.json').is_file():
            result['qualification_receipt'] = inputs.identity(gate / 'result.json')
            observed = json.loads((gate / 'result.json').read_bytes())
            result['gate_status'] = observed.get('status')
        inputs.require(process.returncode == 0 and observed is not None,
                       'Fresh native generation mutation failed: ' +
                       str(observed.get('error') if observed else 'no terminal qualification receipt'))
        with prepared_reader_environment(prepared, env) as reader_env:
            evidence = validate_observation(gate, observed, original_root)
            result['reader_rejections'] = validate_receipt_rejections(gate, observed, original_root)
            result['prepared_reader_environment'] = reader_env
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
        result['validated_evidence'] = {'census': evidence['census'], 'factory_ownership_census': evidence['factory_ownership_census'],
            'error_census': evidence['error_census'],
            'all_actual_native_objects_rechecked': evidence['all_actual_native_objects_rechecked'],
            'all_actual_provider_objects_rechecked': evidence['all_actual_provider_objects_rechecked'],
            'actual_native_and_original_process_order_verified': True,
            'new_native_calls_in_readback': 0,
            'optimized_authority_and_final_image_bound': evidence['optimized_authority_and_final_image_bound'],
            'predecessor_native_objects_rechecked': evidence['predecessor_native_objects_rechecked'],
            'predecessor_provider_objects_rechecked': evidence['predecessor_provider_objects_rechecked']}
        exact(observed['original_source'], original_before, 'The actual original source domain differs')
        current_profile.load_inputs('generation-optimized-native-mutation-v31', input_receipt, ROOT, expected_head)
        result.update(status='PENDING_SOURCE_INTERVAL', actual_counts=observed['census'],
                      actual_factory_ownership_counts=observed['factory_ownership_census'],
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
            result.update(status='PASS', native_mutation_domain_qualified=True, native_signing_and_linux_io_qualified=True,
                          factory_ownership_qualified=True, native_mutation_error_cases_qualified=True,
                          original_error_differential_qualified=True, optimized_authority_integrated=True)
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
    summary = {key: result[key] for key in ('status', 'expected_head', 'native_mutation_domain_qualified',
                                         'native_signing_and_linux_io_qualified', 'optimized_authority_integrated', 'factory_ownership_qualified',
                                         'native_mutation_error_cases_qualified',
                                         'original_error_differential_qualified')}
    if result['status'] != 'PASS':
        summary['failure'] = result.get('failure', result.get('source_interval_failure'))
    print(json.dumps(summary))
    raise SystemExit(0 if result['status'] == 'PASS' else 1)


if __name__ == '__main__':
    main()
