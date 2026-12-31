#!/usr/bin/env python3
'Execute the complete retained V23 physical-result unit under actual V48/V64 admission.\n\nThe prior V42 driver remains unchanged. Both fresh native backends, all 664 calls,\nthe complete byte-observation readback and the original 300-second budget remain.\nHistorical execution and source-only controls do not qualify this current profile.'
import argparse
import base64
import importlib
import json
from pathlib import Path
import stat
import struct
import sys
import traceback

import hia_exact_ci_inputs as inputs
import hia_current_profile_v48_v64 as current_profile

ROOT = Path(__file__).resolve().parents[2]
PROFILE = Path('hia/platform/generation_witness_physical_result_v23')
CI_FILES = ('scripts/ci/run_generation_physical_result_v23.py',
            '.github/workflows/generation-physical-result-v23.yml')
CI_FILES = (*CI_FILES, *current_profile.source_files('generation-physical-result-v23'))
CORPUS_SHA = '3099a65b6d5b3c64662cf3ed00c519352f42de238906f191773a32dfae7a33a0'
OBSERVATIONS = {'bytes': 4149230,
                'sha256': 'de0cb1ffd5b5e67d270f196dbefcc36bc569024100ec85f5a0cec3086dffb774'}
COUNTS = {'actual_native_calls': 664, 'cases_per_backend': 332, 'tests_run': 6,
          'test_failures': 0, 'test_errors': 0, 'test_skips': 0, 'host_crypto_callbacks': 0}
TRUE_FLAGS = ('fresh_native_builds', 'same_inputs_and_results_across_backends', 'source_unchanged')
FALSE_FLAGS = ('previous_images_or_results_reused', 'owned_adapter_integrated',
               'actual_socket_outcomes_qualified', 'original_rust_differential_executed',
               'all_error_domains_qualified', 'deadline_performance_closed',
               'full_original_constructor_retired', 'production_activation',
               'whole_chain_native', 'host_business_decision_proxy')


def exact(actual, expected, reason):
    if type(actual) is set or type(expected) is set:
        inputs.require(type(actual) is type(expected) is set and actual == expected, reason)
        return
    inputs.require(json.dumps(actual, sort_keys=True, allow_nan=False) ==
                   json.dumps(expected, sort_keys=True, allow_nan=False), reason)


def file_identity(path):
    path = Path(path)
    info = path.lstat()
    inputs.require(path.is_absolute() and path.resolve(strict=True) == path
                   and stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
                   'Canonical ordinary evidence file required: ' + str(path))
    return inputs.identity(path)


def recorded_bytes(value, identity):
    exact(set(value), {'base64', 'bytes', 'sha256'}, 'Borrowed-byte record schema changed')
    raw = base64.b64decode(value['base64'], validate=True)
    exact(identity(raw), {key: value[key] for key in ('bytes', 'sha256')},
          'Actual borrowed-byte record changed')
    return raw


def validate_observation(gate, observed, *, producer_root=ROOT):
    """Recheck actual call bytes and both images without adding native calls."""
    gate, root = Path(gate), Path(producer_root)
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    module = importlib.import_module('hia.platform.generation_witness_physical_result_v23.qualify')
    exact(set(observed), {'schema', 'status', 'scope', 'corpus_sha256', 'native_images',
                         'seconds', 'evidence', *COUNTS, *TRUE_FLAGS, *FALSE_FLAGS},
          'Typed-result receipt fields differ')
    for key, expected in {'schema': module.SCHEMA, 'status': 'TYPED_PHYSICAL_DECISION_UNIT_PASS',
                          'scope': 'independent-typed-physical-decision-unit',
                          'corpus_sha256': CORPUS_SHA, **COUNTS}.items():
        exact(observed[key], expected, 'Actual unit result differs: ' + key)
    for flags, expected in ((TRUE_FLAGS, True), (FALSE_FLAGS, False)):
        for flag in flags:
            inputs.require(observed[flag] is expected, 'Unit observation/scope changed: ' + flag)
    roster = {'source-before.json', 'source-after.json', 'tests.log',
              *(backend + '/' + name for backend in ('selfhost', 'direct')
                for name in ('build.json', 'decision.so', 'observations.json'))}
    exact(set(observed['evidence']), roster, 'Actual execution file roster differs')
    for name, expected in observed['evidence'].items():
        exact(file_identity(gate / name), expected, 'Execution file changed: ' + name)
    before = json.loads((gate / 'source-before.json').read_bytes())
    exact(before, json.loads((gate / 'source-after.json').read_bytes()), 'Unit source interval changed')
    exact(before, module.capture_sources(module.source_paths()), 'Unit producer source changed')
    for name, expected in before.items():
        exact(file_identity(gate / 'source' / name), expected, 'Retained source bytes changed')
        exact(file_identity(root / name), expected, 'Live producer bytes changed')
    exact(set(observed['native_images']), {'selfhost', 'direct'}, 'Backend roster differs')
    common, builds = None, {}
    for backend in ('selfhost', 'direct'):
        directory = gate / backend
        image = file_identity(directory / 'decision.so')
        raw = (directory / 'decision.so').read_bytes()
        inputs.require(raw[:7] == b'\x7fELF\x02\x01\x01'
                       and struct.unpack_from('<HH', raw, 16) == (3, 62),
                       'Actual image is not a Linux x86-64 shared ELF')
        exact(image, observed['native_images'][backend], 'Native image identity differs')
        build = json.loads((directory / 'build.json').read_bytes())
        exact(build['image'], image, 'Native build/image receipt differs')
        receipt = build['build']
        exact(receipt['artifact_bytes'], image['bytes'], 'Native image size differs')
        exact(receipt['artifact_sha256'], image['sha256'], 'Executed image differs from actual build')
        exact(receipt['exports'], ['f0'], 'Unexpected unit export')
        inputs.require(receipt['ok'] is True and receipt['claims']['direct_machine_code'] is True
                       and receipt['claims']['fallback_used'] is False,
                       'Native build fallback or emission failure')
        migration = receipt['chain_migration']
        exact(migration['backend'], backend, 'Wrong native backend')
        exact(migration['toolchain_revision'], inputs.HEPTA, 'Wrong pinned toolchain')
        inputs.require(migration['whole_chain_native'] is False, 'Build scope inflated')
        for row in migration['inputs']:
            exact(file_identity(root / 'hia' / row['path'])['sha256'], row['sha256'],
                  'Native compiler input changed')
        exact(migration['source_sha256'], before[(PROFILE / 'decision.hepta').as_posix()]['sha256'],
              'Native HIA source differs')
        if backend == 'selfhost':
            exact(receipt['compiler_sha256'], inputs.COMPILER, 'Wrong native compiler')
            inputs.require(receipt['claims']['self_hosted'] is True
                           and receipt['claims']['python_emitter_used'] is False,
                           'Selfhost machine emission was substituted')
        else:
            for key in ('c_codegen_used', 'rust_codegen_used', 'llvm_codegen_used', 'llvm_ir_used'):
                inputs.require(receipt['claims'][key] is False, 'Direct backend was substituted')
        # Time is an explicit unit input. The complete golden result binds real
        # returned bytes, not a claim that descriptor fixtures came from sockets.
        exact(file_identity(directory / 'observations.json'), OBSERVATIONS,
              'Actual complete decision/guard observations changed')
        calls = json.loads((directory / 'observations.json').read_bytes())
        exact(len(calls), COUNTS['cases_per_backend'], 'A real native call is missing')
        for index, call in enumerate(calls):
            for key, expected in {'index': index, 'function': 'f0', 'status': 'returned',
                                  'process_returncode': 0, 'abi_status': 0, 'stderr': ''}.items():
                exact(call[key], expected, 'Native process/ABI observation differs')
            exact(len(call['inputs']), 3, 'Native input extent differs')
            exact(len(call['outputs']), 3, 'Native output extent differs')
            left = [recorded_bytes(value, module.identity) for value in call['inputs']]
            right = [recorded_bytes(value, module.identity) for value in call['outputs']]
            inputs.require(left[0] == right[0] and left[2] == right[2]
                           and len(left[1]) == len(right[1]), 'Borrowed spans were not preserved')
        corpus = [{key: call[key] for key in ('function', 'inputs')} for call in calls]
        exact(module.identity(json.dumps(corpus, sort_keys=True).encode())['sha256'], CORPUS_SHA,
              'Actual test input roster changed')
        if common is None:
            common = calls
        else:
            exact(calls, common, 'Actual backend decisions differ')
        builds[backend] = {'image': image, 'compiler_source': migration}
    return {'actual_native_calls': 664, 'sources': before, 'builds': builds,
            'complete_actual_byte_observations_checked': True, 'new_native_calls_in_this_readback': 0}


def qualify(input_receipt, expected_head, output):
    output = Path(output).absolute()
    inputs.require(not output.exists() and output.parent.resolve(strict=True) == output.parent
                   and not output.is_relative_to(ROOT), 'Fresh external CI evidence required')
    output.mkdir()
    result = {'schema': 'trnm.hia-current-profile.generation-physical-result-v23.v48-v64', 'status': 'FAIL',
              'expected_head': expected_head, 'unit_domain_qualified': False,
              'source_unchanged': False, **{flag: False for flag in FALSE_FLAGS}}
    before = None
    try:
        prepared, env = current_profile.load_inputs('generation-physical-result-v23', input_receipt, ROOT, expected_head)
        scoped = {'RUSTC': prepared['tools']['rustc']['path'], 'CARGO_PROFILE_DEV_DEBUG': '0'}
        inputs.require(all(prepared['env'][key] == env[key] == value for key, value in scoped.items()),
                       'Prepared build environment changed')
        for key in scoped:
            del env[key]
        result['prepared_build_only_environment'] = scoped
        before = inputs.source_snapshot(ROOT, expected_head)
        inputs.save(output / 'producer-before.json', before)
        result['ci_sources'] = {name: before['sources'][name] for name in CI_FILES}
        gate = output / 'qualification'
        process = inputs.run(output, 'native-physical-result-unit',
            [sys.executable, '-B', '-m', 'hia.platform.generation_witness_physical_result_v23.qualify',
             '--output', gate], cwd=ROOT, env=env, timeout=300, check=False)
        result['gate_exit_code'] = process.returncode
        inputs.require(process.returncode == 0 and (gate / 'result.json').is_file(),
                       'Fresh native unit execution failed')
        result['qualification_receipt'] = file_identity(gate / 'result.json')
        observed = json.loads((gate / 'result.json').read_bytes())
        evidence = validate_observation(gate, observed)
        for name, value in evidence['sources'].items():
            exact(before['sources'][name], value, 'Native input differs from exact triggering source')
        result['validated_evidence'] = evidence
        current_profile.load_inputs('generation-physical-result-v23', input_receipt, ROOT, expected_head)
        result.update(status='PENDING_SOURCE_INTERVAL', actual_counts=COUNTS)
    except Exception as error:
        result.update(status='FAIL', failure=repr(error))
        (output / 'failure.txt').write_text(traceback.format_exc())
    finally:
        if before is not None:
            try:
                after = inputs.source_snapshot(ROOT, expected_head)
                inputs.save(output / 'producer-after.json', after)
                exact(before, after, 'Actual producer source interval changed')
                result['source_unchanged'] = True
            except Exception as error:
                result.update(status='FAIL', source_interval_failure=repr(error))
        if result['status'] == 'PENDING_SOURCE_INTERVAL' and result['source_unchanged']:
            result.update(status='PASS', unit_domain_qualified=True)
        inputs.save(output / 'result.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--expected-head', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = qualify(args.inputs, args.expected_head, args.output)
    print(json.dumps({key: result[key] for key in ('status', 'expected_head', 'unit_domain_qualified')}))
    return 0 if result['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
