"""Reject altered real V26 evidence without making candidate native calls."""
import argparse
import json
from pathlib import Path
import shutil
import sys
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from hia.platform.generation_witness_linux_io_v26.readback import (
    digest, exact, load_json, need, ordinary_bytes, readback)

CASE_NAMES = (
    'empty-sources', 'omitted-source', 'altered-emitter-image', 'altered-emitter-receipt',
    'empty-compiler-inputs', 'wrong-compiler-backend', 'wrong-selfhost-compiler',
    'python-selfhost-substitution', 'direct-c-codegen', 'direct-linker-flags',
    'wrong-emission-image-path', 'wrong-emission-image-hash', 'unbound-emission-observation',
    'missing-build-command', 'wrong-worker-image-path', 'missing-native-case',
    'linked-emitter-file',
)


def save(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + '\n')


def edit_json(path, change):
    value = load_json(ordinary_bytes(path))
    change(value)
    save(path, value)


def mutate(root, name, original):
    qualification = root / 'qualification.json'
    selfhost = root / 'selfhost/build.json'
    direct = root / 'direct/build.json'
    def emitter(path, change):
        edit_json(path, lambda value: change(value['emitter_build']))
    if name == 'empty-sources':
        edit_json(qualification, lambda value: value.update(sources={}))
        return 'Complete source interval is required'
    if name == 'omitted-source':
        edit_json(qualification, lambda value: value['sources'].pop(
            'hia/platform/generation_witness_linux_io_v26/worker.py'))
        return 'Complete source interval differs'
    if name == 'altered-emitter-image':
        path = root / 'selfhost/io-emitter.so'
        raw = bytearray(ordinary_bytes(path))
        raw[-1] ^= 1
        path.write_bytes(raw)
        return 'Actual emitter image/build identity differs'
    if name == 'altered-emitter-receipt':
        emitter(selfhost, lambda value: value.update(artifact_sha256='0' * 64))
        return 'Actual emitter image/build identity differs'
    if name == 'empty-compiler-inputs':
        emitter(selfhost, lambda value: value['chain_migration'].update(inputs=[]))
        return 'Actual emitter chain_migration differs'
    if name == 'wrong-compiler-backend':
        emitter(selfhost, lambda value: value['chain_migration'].update(backend='direct'))
        return 'Actual emitter chain_migration differs'
    if name == 'wrong-selfhost-compiler':
        emitter(selfhost, lambda value: value.update(compiler_sha256='0' * 64))
        return 'Selfhost compiler pin differs'
    if name == 'python-selfhost-substitution':
        emitter(selfhost, lambda value: value['claims'].update(python_emitter_used=True))
        return 'Selfhost compiler flag differs: python_emitter_used'
    if name == 'direct-c-codegen':
        emitter(direct, lambda value: value['claims'].update(c_codegen_used=True))
        return 'Direct compiler flag differs: c_codegen_used'
    if name == 'direct-linker-flags':
        emitter(direct, lambda value: value.update(flags=[]))
        return 'Direct linker flags differ'
    if name in ('wrong-emission-image-path', 'wrong-emission-image-hash'):
        path = root / 'selfhost/command-002.stdin.raw'
        edit_json(path, lambda value: value.update(
            {'image': '/different/io-emitter.so'} if name.endswith('path')
            else {'sha256': '0' * 64}))
        return 'Actual native emission stdin differs'
    if name == 'unbound-emission-observation':
        edit_json(selfhost, lambda value: value['native_emission'].update(input_and_output_guards=False))
        return 'Native emission raw receipt differs'
    if name == 'missing-build-command':
        edit_json(selfhost, lambda value: value['commands'].pop())
        return 'Complete build command roster differs'
    if name == 'wrong-worker-image-path':
        value = load_json(ordinary_bytes(qualification))
        entry = value['executions'][0]['input']
        path = root / entry['path']
        edit_json(path, lambda row: row.update(image='/different/witness-linux-io-v26.so'))
        entry.update(digest(ordinary_bytes(path)))
        save(qualification, value)
        return 'Actual worker image input differs'
    if name == 'missing-native-case':
        edit_json(qualification, lambda value: value['executions'].pop())
        return 'Native execution roster count differs'
    if name == 'linked-emitter-file':
        path = root / 'selfhost/io-emitter.so'
        path.unlink()
        path.symlink_to(original / 'selfhost/io-emitter.so')
        return 'Canonical single-link ordinary file required'
    raise ValueError('Unknown reader negative control: ' + name)


def run_controls(gate, output):
    gate, output = Path(gate).absolute(), Path(output).absolute()
    need(gate.resolve(strict=True) == gate and output.resolve() == output
         and not output.exists() and not output.is_relative_to(gate)
         and not gate.is_relative_to(output) and not output.is_relative_to(ROOT),
         'Fresh independent negative-control directory required')
    output.mkdir(parents=True, mode=0o700)
    result = {'schema': 'trnm.witness-linux-io-reader-negative-controls.v26',
              'status': 'FAIL', 'baseline_pass': False, 'copied_baseline_pass': False,
              'negative_controls_expected': len(CASE_NAMES), 'negative_controls_rejected': 0,
              'new_native_calls': 0, 'cases': []}
    try:
        baseline = readback(gate)
        exact(baseline['new_native_calls_in_readback'], 0, 'Readback added native calls')
        result['baseline_pass'] = True
        clean = output / 'unchanged-copy'
        shutil.copytree(gate, clean, symlinks=True)
        exact(readback(clean), baseline, 'Unmodified copied evidence was rejected')
        result['copied_baseline_pass'] = True
        for name in CASE_NAMES:
            candidate = output / name
            shutil.copytree(gate, candidate, symlinks=True)
            reason = mutate(candidate, name, gate)
            try:
                readback(candidate)
            except (ValueError, KeyError, TypeError, OSError) as error:
                need(reason in str(error), 'Negative control failed for an unrelated reason: ' + name)
                result['cases'].append({'name': name, 'status': 'REJECTED',
                                        'expected_reason': reason, 'observed_error': repr(error)})
            else:
                raise ValueError('Altered evidence was accepted: ' + name)
        exact([row['name'] for row in result['cases']], list(CASE_NAMES), 'Negative roster differs')
        result.update(status='PASS', negative_controls_rejected=len(result['cases']))
    except BaseException as error:
        result['failure'] = repr(error)
        (output / 'failure.txt').write_text(traceback.format_exc())
        raise
    finally:
        save(output / 'result.json', result)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gate', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = run_controls(args.gate, args.output)
    print(json.dumps({key: result[key] for key in (
        'status', 'baseline_pass', 'copied_baseline_pass',
        'negative_controls_expected', 'negative_controls_rejected', 'new_native_calls')},
        sort_keys=True))
