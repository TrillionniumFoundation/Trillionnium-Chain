"""Retain and independently reread complete journal read qualification evidence."""
from pathlib import Path
import argparse
import ast
import copy
import json
import os
import shutil
import sys

from hia.platform.build import new_output
from hia.platform.worker_journal_read import contract, verification
from hia.platform.worker_journal_read.build import build
from hia.platform.worker_journal_read.observe import SCENARIOS
from hia.platform.worker_journal_read.original import (
    ROOT, HERE, ORIGINAL, compile_original, digest, execute, identity, require, save,
)
from hia.platform.worker_journal_read.controls import (
    run_protocols, verify_protocols, run_callers, verify_callers,
)
from hia.tools.ml_dsa_original import boundary_inputs, check_environment

FLAGS = ('runtime_host_business_proxy', 'runtime_host_language', 'whole_worker_native',
         'whole_journal_native', 'rust_retired', 'production_activation')
MUTATIONS = ('missing-original-binary', 'missing-original-library', 'changed-original-declaration',
             'wrong-rust-version', 'missing-native-object', 'changed-native-image',
             'missing-native-compiler', 'missing-emitter-call', 'missing-linker-arguments',
             'missing-preflight-input', 'correlated-native-object', 'empty-case-roster',
             'wrong-read-result', 'wrong-utf8-detail', 'wrong-result-bytes', 'wrong-record-count',
             'omitted-result-release', 'writable-result', 'wrong-observer-command',
             'fabricated-syscall-success', 'omitted-controlled-action', 'missing-protocol-stream',
             'missing-c-consumer', 'changed-current-source', 'false-retirement',
             'missing-validator-object', 'changed-validator-core', 'correlated-validator-object',
             'missing-validator-invocation', 'missing-validator-source', 'changed-validator-text')


def source_paths():
    """Bind transitive local Python imports and explicit public/native inputs."""
    names = {'hia/platform/worker_journal_read/' + name for name in contract.OWN_FILES}
    names.update('hia/' + name for name in contract.BUILD_INPUTS)
    names.update(contract.ROOT_INPUTS)
    names.update(boundary_inputs(ROOT))
    names.update(('hia/tests/test_worker_journal_read.py', 'hia/components.json',
                  'trillionnium/Cargo.lock', 'rust-toolchain.toml', ORIGINAL.relative_to(ROOT).as_posix(),
                  'hia/platform/worker_journal_file/rust_reference.rs'))
    inspected = set()
    while True:
        pending = sorted(name for name in names-inspected if name.endswith('.py'))
        if not pending:
            break
        for name in pending:
            inspected.add(name)
            for node in ast.walk(ast.parse((ROOT / name).read_bytes())):
                modules = []
                if isinstance(node, ast.Import):
                    modules = [item.name for item in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                    modules = [node.module, *(node.module+'.'+item.name for item in node.names)]
                for module in modules:
                    if module.startswith('hia.'):
                        for suffix in ('.py', '/__init__.py'):
                            relative = module.replace('.', '/')+suffix
                            if (ROOT / relative).is_file():
                                names.add(relative)
    return tuple(sorted(names))


def sources():
    return {name: identity(ROOT / name) for name in source_paths()}


def retained(directory):
    rows = {}
    for path in sorted(Path(directory).rglob('*')):
        name = path.relative_to(directory).as_posix()
        if name == 'qualification.json' or name.startswith('negative-controls/'):
            continue
        # Live input names include FIFOs, links and renamed inodes. Retain only
        # independent byte captures and reports inside disposable observers.
        parts = Path(name).parts
        if parts[0] == 'cases' and len(parts) >= 4 and parts[2] in ('original', 'native'):
            if len(parts) != 4 or parts[3] not in ('report.json', 'result.data.raw', 'input.before.raw',
                                                  'mutation.before.raw', 'mutation.after.raw'):
                continue
        if path.is_file():
            rows[name] = identity(path)
    return rows


def validate(directory, *, negatives=True, verify_inventory=True):
    directory = Path(directory).absolute()
    proof = json.loads((directory / 'qualification.json').read_text())
    require(proof['schema'] == 'trnm.worker-journal-read-qualification.v1' and proof['status'] == 'PASS'
            and all(proof[name] is False for name in FLAGS), 'Unsupported journal read completion claim')
    current = sources()
    require(proof['source_inputs'] == proof['source_after'] == current,
            'Exact current source closure changed')
    for name, value in current.items():
        require(identity(directory / 'source' / name) == value, 'Retained current source omitted: ' + name)
    executed = Path(proof['executed_directory'])
    native = json.loads((directory / 'native/build.json').read_text())
    original = json.loads((directory / 'original/original-build.json').read_text())
    require(native == proof['native'] and original == proof['original'], 'Retained producer proof differs')
    verification.native(directory / 'native', native, current, executed / 'native')
    verification.original(directory / 'original', original, executed / 'original')
    require(identity(directory / 'python-retained') == {k: proof['python'][k] for k in ('bytes', 'sha256')},
            'Retained observer interpreter omitted')
    artifacts = {'original': str(executed / 'original/journal-read-reference.so'),
                 'native': str(executed / 'native/owner.elf'),
                 'original_sha256': original['artifacts']['cdylib']['sha256']}
    require([row['name'] for row in proof['cases']] == list(SCENARIOS), 'Complete read case roster differs')
    for row in proof['cases']:
        name = row['name']
        require(verification.case(directory / 'cases' / name, name, executed / 'cases' / name,
                                  proof['python']['path'], artifacts) == row,
                'Retained original/native observation differs: ' + name)
    verify_protocols(directory / 'protocols', proof['protocols'], executed / 'protocols',
                     {'original': str(executed / 'original/journal-read-reference'), 'native': artifacts['native']})
    verify_callers(directory / 'callers', proof['callers'], executed / 'callers', artifacts['native'])
    if verify_inventory:
        require(proof['retained_files'] == retained(directory), 'Complete retained artifact inventory differs')
    if negatives:
        rows = json.loads((directory / 'negative-controls/report.json').read_text())
        require(rows == proof['readback_controls'] and rows['status'] == 'PASS'
                and rows['baseline_unchanged'] is True
                and [row['name'] for row in rows['rows']] == list(MUTATIONS)
                and all(row['refused'] is True for row in rows['rows']), 'Readback refusal roster differs')
        for row in rows['rows']:
            replay = _mutation_check(directory, row['name'], replay=True)
            require(replay == row, 'Actual retained evidence mutation was not refused: ' + row['name'])
    return proof


def _replace_bytes(path, raw):
    """Detach mutable negative-control inputs from baseline evidence hardlinks."""
    temporary = path.with_name(path.name + '.replacement')
    with temporary.open('xb') as stream:
        stream.write(raw)
    os.replace(temporary, path)


def _replace_json(path, value):
    _replace_bytes(path, (json.dumps(value, sort_keys=True, indent=2)+'\n').encode())


def _apply_mutation(work, name):
    import struct
    proof = json.loads((work / 'qualification.json').read_text())
    omitted = {
        'missing-original-binary': 'original/journal-read-reference',
        'missing-original-library': 'original/journal-read-reference.so',
        'missing-native-object': 'native/emitter.o',
        'missing-native-compiler': 'native/native-compiler.elf',
        'missing-protocol-stream': 'protocols/ordinary/native.stdout.raw',
        'missing-c-consumer': 'callers/c11/caller',
        'missing-validator-object': 'native/validator/validator.o',
        'missing-validator-invocation': 'native/validator/compiler-invocation.stdout.raw',
        'missing-validator-source': 'native/source/src/worker_agent/journal_stream_validate.hepta',
    }
    if name in omitted:
        (work / omitted[name]).unlink()
    elif name in ('changed-validator-core', 'correlated-validator-object', 'changed-validator-text'):
        native = proof['native']
        validator = native['validator']
        if name == 'changed-validator-core':
            path = work / 'native/validator/validator.core.json'
            value = json.loads(path.read_text()); value['module'] = 'unreviewed'
            _replace_json(path, value)
        elif name == 'changed-validator-text':
            path = work / 'native/validator/validator.text'
            raw = bytearray(path.read_bytes()); raw[0] ^= 1
            _replace_bytes(path, raw)
        else:
            path = work / 'native/validator/validator.o'
            raw = bytearray(path.read_bytes()); raw[-1] ^= 1
            _replace_bytes(path, raw)
            validator['object_sha256'] = digest(raw)
            receipt = validator['object_receipt']
            receipt['object_sha256'] = receipt['artifact_sha256'] = digest(raw)
            _replace_json(work / 'native/validator/validator.receipt.json', receipt)
            _replace_json(work / 'native/validator/build.json', validator)
        _replace_json(work / 'native/build.json', native)
    elif name == 'changed-native-image':
        path = work / 'native/owner.elf'
        raw = bytearray(path.read_bytes()); raw[contract.ENTRY] ^= 1
        _replace_bytes(path, raw)
    elif name in ('changed-original-declaration', 'wrong-rust-version'):
        original = proof['original']
        if name == 'changed-original-declaration':
            original['declarations_sha256']['read_locked'] = '0'*64
        else:
            original['rustc_version'] = 'rustc 1.94.0 (forged)'
        _replace_json(work / 'original/original-build.json', original)
    elif name in ('missing-emitter-call', 'missing-linker-arguments',
                  'missing-preflight-input', 'correlated-native-object'):
        native = proof['native']
        if name == 'missing-emitter-call':
            native['emitter_calls'].pop()
        elif name == 'missing-linker-arguments':
            native['emitter_link_receipt']['argv'] = []
            _replace_json(work / 'native/emitter-link.receipt.json', native['emitter_link_receipt'])
        elif name == 'missing-preflight-input':
            native['repository_source_inputs'] = {}
            native['repository_source_after'] = {}
        else:
            path = work / 'native/emitter.o'
            raw = bytearray(path.read_bytes()); raw[-1] ^= 1
            _replace_bytes(path, raw)
            for key in ('emitter', 'emitter_object_receipt'):
                native[key]['object_sha256'] = digest(raw)
            native['emitter_object_receipt']['artifact_sha256'] = digest(raw)
            _replace_json(work / 'native/emitter-object.receipt.json', native['emitter_object_receipt'])
        _replace_json(work / 'native/build.json', native)
    elif name == 'empty-case-roster':
        proof['cases'] = []
    elif name == 'changed-current-source':
        proof['source_inputs']['hia/platform/worker_journal_read/observe.py']['sha256'] = '0'*64
        proof['source_after'] = copy.deepcopy(proof['source_inputs'])
    elif name == 'false-retirement':
        proof['rust_retired'] = True
    else:
        scenario = ('raw-invalid-utf8' if name == 'wrong-utf8-detail' else
                    'read-eintr' if name in ('fabricated-syscall-success', 'omitted-controlled-action') else 'one-line')
        row = next(row for row in proof['cases'] if row['name'] == scenario)
        report = row['native']
        at = work / 'cases' / scenario
        if name == 'wrong-read-result':
            report['read']['status'] = 1
        elif name == 'wrong-utf8-detail':
            report['read']['utf8_detail'] = [1, 1]
        elif name == 'wrong-result-bytes':
            _replace_bytes(at / 'native/result.data.raw', b'forged\n')
        elif name == 'wrong-record-count':
            words = list(struct.unpack('<16Q', bytes.fromhex(report['result']['snapshot_hex'])))
            words[4] += 1
            report['result']['snapshot_hex'] = struct.pack('<16Q', *words).hex()
        elif name == 'omitted-result-release':
            report['result']['release']['native_mapping_after'] = [0, 0]
        elif name == 'writable-result':
            report['result']['readonly_maps'] = [line.replace('r--p', 'rw-p')
                                                 for line in report['result']['readonly_maps']]
        elif name == 'wrong-observer-command':
            path = at / 'native.command.json'
            command = json.loads(path.read_text()); command['argv'] = []
            _replace_json(path, command)
        elif name == 'fabricated-syscall-success':
            event = next(event for event in report['kernel_control']['events'] if event['errno'] == 0)
            raw = bytearray.fromhex(event['response_hex'])
            struct.pack_into('<I', raw, 20, 0)
            event['response_hex'] = raw.hex()
        elif name == 'omitted-controlled-action':
            report['kernel_control']['events'] = []
            report['kernel_control']['actual_action_count'] = 0
        else:
            raise ValueError('Unknown read evidence control: ' + name)
        _replace_json(at / 'native/report.json', report)
    _replace_json(work / 'qualification.json', proof)


def _mutation_check(directory, name, *, replay=False):
    directory = Path(directory)
    work = directory / 'negative-controls' / name
    if not replay:
        work.mkdir(parents=True, exist_ok=False)
        # Hardlink immutable baseline evidence, then atomically detach each
        # changed file. This retains all byte evidence without 25 full copies.
        for relative in retained(directory):
            target = work / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            os.link(directory / relative, target)
        shutil.copyfile(directory / 'qualification.json', work / 'qualification.json')
        _apply_mutation(work, name)
    try:
        validate(work, negatives=False, verify_inventory=False)
    except (ValueError, OSError, KeyError, TypeError) as error:
        return {'name': name, 'refused': True, 'reason': type(error).__name__ + ': ' + str(error)}
    raise ValueError('Read evidence reader accepted mutation: ' + name)


def qualify(directory):
    directory = new_output(Path(directory))
    check_environment(ROOT, os.environ)
    before = sources()
    for name in before:
        target = directory / 'source' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    python = Path(sys.executable).resolve(strict=True)
    python_row = {'path': str(python), **identity(python)}
    shutil.copyfile(python, directory / 'python-retained')
    native_path, native = build(directory / 'native')
    original_paths, original = compile_original(directory / 'original')
    artifacts = {'original': str(original_paths['cdylib']), 'native': str(native_path),
                 'original_sha256': original['artifacts']['cdylib']['sha256']}
    cases = []
    for name in SCENARIOS:
        at = directory / 'cases' / name
        at.mkdir(parents=True)
        for backend in ('original', 'native'):
            argv = [python, '-B', '-m', 'hia.platform.worker_journal_read.observe',
                    '--backend', backend, '--artifact', artifacts[backend],
                    '--scenario', name, '--output', at / backend]
            receipt, stdout, stderr = execute(argv, at, backend, timeout=30)
            require(receipt['exit_code'] == 0 and not receipt['timed_out'] and not stdout and not stderr,
                    'Actual complete read observation failed: ' + name + ':' + backend)
        cases.append(verification.case(at, name, at, str(python), artifacts))
    protocols = run_protocols(directory / 'protocols',
                              {'original': original_paths['bin'], 'native': native_path})
    callers = run_callers(directory / 'callers', native_path)
    after = sources()
    require(before == after, 'Journal read source changed during qualification')
    proof = {'schema': 'trnm.worker-journal-read-qualification.v1', 'status': 'PASS',
             'executed_directory': str(directory), 'source_root': str(ROOT),
             'source_inputs': before, 'source_after': after, 'python': python_row,
             'native': native, 'original': original, 'cases': cases,
             'protocols': protocols, 'callers': callers, **{name: False for name in FLAGS}}
    proof['retained_files'] = retained(directory)
    save(directory / 'qualification.json', proof)
    validate(directory, negatives=False)
    baseline = retained(directory)
    rows = [_mutation_check(directory, name) for name in MUTATIONS]
    require(retained(directory) == baseline, 'Negative read controls modified original evidence')
    controls = {'status': 'PASS', 'baseline_unchanged': True, 'rows': rows}
    save(directory / 'negative-controls/report.json', controls)
    proof['readback_controls'] = controls
    save(directory / 'qualification.json', proof)
    validate(directory)
    return proof


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--read-only', action='store_true')
    args = parser.parse_args()
    proof = validate(args.output) if args.read_only else qualify(args.output)
    print(json.dumps({'status': proof['status'], 'cases': len(proof['cases']),
                      'protocols': proof['protocols']['controls'], 'callers': len(proof['callers']['callers']),
                      'readback_controls': len(proof['readback_controls']['rows'])}, sort_keys=True))


if __name__ == '__main__':
    main()
