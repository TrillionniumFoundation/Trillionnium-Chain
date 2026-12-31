#!/usr/bin/env python3
'Execute retained generation-witness-linux-io-v26 native observations under genuine current V48/V64 admission.\n\nThe separately versioned source route preserves the historical driver. Native\ncommands, deadlines, observers, comparison counts and refusal gates are retained.\nHistorical execution is not current qualification.'
import argparse
import json
from pathlib import Path
import stat
import sys
import traceback

import hia_exact_ci_inputs as inputs
import hia_current_profiles_current_v48_v64 as current_profile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from hia.platform.generation_witness_linux_io_v26.qualify import qualify
from hia.platform.generation_witness_linux_io_v26.readback import readback, exact, load_json
from hia.platform.generation_witness_linux_io_v26.reader_negative_controls import CASE_NAMES

PROFILE = ROOT / 'hia/platform/generation_witness_linux_io_v26'
CI_FILES = (
    'scripts/ci/run_generation_witness_linux_io_v26.py',
    '.github/workflows/generation-witness-linux-io-v26.yml',
    'scripts/ci/hia_exact_ci_inputs.py', 'scripts/ci/hia_exact_ci_compiler.py',
    'hia/platform/generation_witness_linux_io_v26/build.py',
    'hia/platform/generation_witness_linux_io_v26/readback.py',
    'hia/platform/generation_witness_linux_io_v26/reader_negative_controls.py',
)
CI_FILES = (*CI_FILES, *current_profile.source_files('generation-witness-linux-io-v26'))
FALSE_FLAGS = (
    'owned_authentication_qualified', 'all_error_domains_qualified',
    'deadline_performance_closed', 'full_original_constructor_retired',
    'original_rust_differential_executed', 'whole_chain_native', 'production_activation',
)


def file_identity(path):
    path = Path(path)
    info = path.lstat()
    inputs.require(path.is_absolute() and path.resolve(strict=True) == path
                   and stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
                   'Canonical ordinary evidence file required: ' + str(path))
    return inputs.identity(path)


def local_qualification(output):
    qualify(output)
    report = readback(output)
    inputs.save(Path(output) / 'independent-readback.json', report)
    return report


def exact_ci_qualification(input_receipt, expected_head, output):
    output = Path(output).absolute()
    inputs.require(not output.exists() and output.parent.resolve(strict=True) == output.parent
                   and not output.is_relative_to(ROOT), 'Fresh external CI evidence required')
    output.mkdir(mode=0o700)
    result = {
        'schema': 'trnm.hia-current-profile.generation-witness-linux-io-v26.v48-v64', 'status': 'FAIL',
        'expected_head': expected_head, 'source_unchanged': False,
        'physical_ordinary_domain_qualified': False,
        **{flag: False for flag in FALSE_FLAGS},
    }
    before = None
    try:
        prepared, env = current_profile.load_inputs('generation-witness-linux-io-v26', input_receipt, ROOT, expected_head)
        scoped = {'RUSTC': prepared['tools']['rustc']['path'], 'CARGO_PROFILE_DEV_DEBUG': '0'}
        inputs.require(all(prepared['env'][key] == env[key] == value
                           for key, value in scoped.items()), 'Prepared build environment changed')
        for key in scoped:
            del env[key]
        result['prepared_build_only_environment'] = scoped
        before = inputs.source_snapshot(ROOT, expected_head)
        inputs.save(output / 'producer-before.json', before)
        result['ci_sources'] = {name: before['sources'][name] for name in CI_FILES}
        gate = output / 'qualification'
        process = inputs.run(
            output, 'fresh-native-linux-io',
            [sys.executable, '-B', Path(__file__).resolve(), '--output', gate],
            cwd=ROOT, env=env, timeout=300, check=False)
        result['gate_exit_code'] = process.returncode
        inputs.require(process.returncode == 0 and not process.stderr,
                       'Fresh native Linux I/O qualification failed')
        qualified_path = gate / 'qualification.json'
        result['qualification_receipt'] = file_identity(qualified_path)
        observed = load_json(qualified_path.read_bytes())
        exact(observed['ordinary_exchanges'], 12, 'Actual native exchange count differs')
        exact(observed['status'], 'PASS', 'Actual physical qualification failed')
        for name, value in observed['sources'].items():
            exact(before['sources'][name], value, 'Native input differs from triggering source: ' + name)
        reread = inputs.run(
            output, 'independent-evidence-readback',
            [sys.executable, '-I', '-S', '-B', PROFILE / 'readback.py', gate],
            cwd=ROOT, env=env, timeout=120, check=False)
        inputs.require(reread.returncode == 0 and not reread.stderr,
                       'Independent exact-source evidence readback failed')
        checked = load_json(reread.stdout)
        exact(checked, load_json((gate / 'independent-readback.json').read_bytes()),
              'Independent readback disagrees with retained result')
        exact(checked['native_exchanges'], 12, 'Independent exchange roster differs')
        exact(checked['new_native_calls_in_readback'], 0, 'Readback added native calls')
        for field in ('sources_complete', 'actual_emitter_images_checked',
                      'compiler_provenance_checked', 'emission_inputs_checked'):
            inputs.require(checked[field] is True, 'Required evidence boundary absent: ' + field)
        negatives = output / 'reader-negative-controls'
        controlled = inputs.run(
            output, 'reader-negative-controls',
            [sys.executable, '-I', '-S', '-B', PROFILE / 'reader_negative_controls.py',
             '--gate', gate, '--output', negatives],
            cwd=ROOT, env=env, timeout=180, check=False)
        inputs.require(controlled.returncode == 0 and not controlled.stderr,
                       'Actual reader negative controls failed')
        rejected = load_json((negatives / 'result.json').read_bytes())
        inputs.require(rejected['status'] == 'PASS' and rejected['baseline_pass'] is True
                       and rejected['copied_baseline_pass'] is True,
                       'Reader controls lack an actual passing baseline')
        exact(rejected['negative_controls_expected'], len(CASE_NAMES), 'Expected reader control count differs')
        exact(rejected['negative_controls_rejected'], len(CASE_NAMES), 'Reader accepted altered evidence')
        exact([row['name'] for row in rejected['cases']], list(CASE_NAMES), 'Reader control roster differs')
        exact(rejected['new_native_calls'], 0, 'Reader negative controls added native calls')
        inputs.require(all(row['status'] == 'REJECTED' for row in rejected['cases']),
                       'An actual reader control was skipped')
        result['validated_evidence'] = checked
        result['negative_controls_receipt'] = file_identity(negatives / 'result.json')
        current_profile.load_inputs('generation-witness-linux-io-v26', input_receipt, ROOT, expected_head)
        result.update(status='PENDING_SOURCE_INTERVAL', actual_native_exchanges=12,
                      reader_negative_controls=len(CASE_NAMES))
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
            result.update(status='PASS', physical_ordinary_domain_qualified=True)
        inputs.save(output / 'result.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path)
    parser.add_argument('--expected-head')
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    if (args.inputs is None) != (args.expected_head is None):
        parser.error('--inputs and --expected-head must be supplied together')
    if args.inputs is None:
        print(json.dumps(local_qualification(args.output), sort_keys=True))
        return 0
    result = exact_ci_qualification(args.inputs, args.expected_head, args.output)
    print(json.dumps({key: result[key] for key in (
        'status', 'expected_head', 'physical_ordinary_domain_qualified')}, sort_keys=True))
    return 0 if result['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
