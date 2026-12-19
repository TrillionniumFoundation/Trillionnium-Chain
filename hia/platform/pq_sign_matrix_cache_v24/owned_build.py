"""Build and execute the actual V24 HIA owner emitter, without a host carrier."""
from pathlib import Path
import argparse
import json
import os
import subprocess
import sys
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from hia.platform.pq_sign_matrix_cache_v24.authoring.derive_owned import (
    FROZEN, derive, identity, need, source_report)
from hia.platform.pq_auth.qualification.contract import check_platform_environment
from hia.tools import ml_dsa_original, toolchain

COMPILER_SHA = '87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54'


def regular(path):
    need(path.is_file() and not any(parent.is_symlink() for parent in (path, *path.parents)),
         'Regular unlinked build input required: ' + str(path))
    return path.read_bytes()


def build(backend, output):
    need(backend in ('selfhost', 'direct'), 'Explicit native backend required')
    output = Path(output)
    need(output.is_absolute() and output.resolve() == output and not output.exists()
         and not output.is_relative_to(ROOT), 'Fresh external carrier output required')
    output.mkdir(mode=0o700, parents=True)
    report = {'schema': 'trnm.pq-sign-matrix-cache-owned-build.v24', 'status': 'FAIL',
              'backend': backend, 'commands': [], 'source_interval_unchanged': False,
              'actual_hia_emitter_executed': False, 'resource_lifecycle_executed': False,
              'full_authentication_qualified': False, 'whole_chain_native': False,
              'runtime_c_carrier': False, 'runtime_host_business_proxy': False}
    captured = {}

    def capture(path):
        raw = regular(path)
        need(path not in captured or captured[path] == raw, 'Build source changed during capture')
        captured[path] = raw
        target = output / 'inputs' / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)

    def execute(argv, incoming=b''):
        argv = list(map(str, argv))
        label = 'command-' + str(len(report['commands'])).zfill(3)
        (output / (label + '.stdin.raw')).write_bytes(incoming)
        row = {'argv': argv, 'cwd': str(ROOT), 'timeout_seconds': 60, 'stdin': identity(incoming)}
        stdout = stderr = b''
        try:
            done = subprocess.run(argv, cwd=ROOT, input=incoming, capture_output=True, timeout=60)
            stdout, stderr = done.stdout, done.stderr
            row.update(returncode=done.returncode, timed_out=False)
        except subprocess.TimeoutExpired as error:
            stdout, stderr = error.stdout or b'', error.stderr or b''
            row.update(returncode=None, timed_out=True)
            raise
        finally:
            for name, raw in (('stdout', stdout), ('stderr', stderr)):
                target = output / (label + '.' + name + '.raw')
                target.write_bytes(raw)
                row[name] = {'path': target.name, **identity(raw)}
            report['commands'].append(row)
        done.check_returncode()
        return stdout

    try:
        report['environment_guard'] = ml_dsa_original.check_environment(ROOT, os.environ)
        report['platform_guard'] = check_platform_environment(os.environ)
        for name in ('scripts/project-preflight.sh', 'hia/components.json', 'hia/toolchain.lock.json',
                     'hia/qualification/compiler-binding.json', 'hia/tools/toolchain.py',
                     'hia/tools/ml_dsa_original.py', 'hia/platform/pq_auth/qualification/contract.py',
                     'hia/platform/pq_auth/emit_owned.py', 'hia/platform/pq_auth/owned_exports.json'):
            capture(ROOT / name)
        for path in (Path(__file__), HERE / 'owned_emitter.hepta', HERE / 'owned-source-inputs.json',
                     HERE / 'authoring/derive_owned.py', FROZEN):
            capture(path)
        execute(['bash', ROOT / 'scripts/project-preflight.sh'])
        expected_source, expected_object = derive(captured[FROZEN])
        need(captured[HERE / 'owned_emitter.hepta'] == expected_source, 'Derived emitter source changed')
        need(json.loads(captured[HERE / 'owned-source-inputs.json']) ==
             source_report(captured[FROZEN], expected_source, expected_object), 'Owned source receipt changed')
        _, composed, _, _, inputs = toolchain.checked_source(HERE / 'owned_emitter.hepta')
        for path, raw in inputs:
            capture(path)
            need(captured[path] == raw, 'Composed emitter source changed')
        (output / 'owned-emitter.composed.hepta').write_bytes(composed)
        options = {}
        if backend == 'selfhost':
            compiler = Path(os.environ['HIA_NATIVE_COMPILER']).resolve(strict=True)
            need(identity(regular(compiler))['sha256'] == COMPILER_SHA and
                 os.environ['HIA_NATIVE_COMPILER_SHA256'] == COMPILER_SHA, 'Pinned native compiler required')
            options = {'compiler': str(compiler), 'compiler_sha256': COMPILER_SHA}
        image = output / 'owned-emitter.so'
        receipt, program = toolchain.build_native(HERE / 'owned_emitter.hepta', image,
            byte_exports=('f0',), kind='shared', backend=backend, **options)
        need(receipt['ok'] and receipt['claims']['fallback_used'] is False, 'Actual HIA emitter build failed')
        report['emitter_build'] = receipt
        report['emitter_functions'] = len(program['functions'])
        image_identity = identity(regular(image))
        request = {'image': str(image), 'sha256': image_identity['sha256'], 'output': str(output / 'owned.o')}
        observed = json.loads(execute([sys.executable, '-I', '-S', '-B', ROOT / 'hia/platform/pq_auth/emit_owned.py'],
                                      json.dumps(request, sort_keys=True).encode()))
        actual = regular(output / 'owned.o')
        need(observed['status'] == 'PASS' and observed['host_compiler_modules_loaded'] == [] and
             observed['object_bytes'] == len(actual) and observed['object_sha256'] == identity(actual)['sha256']
             and actual == expected_object, 'Actual emitted carrier differs from entire reviewed ELF')
        from hepta.object_symbols import inspect_object_symbols
        symbols = inspect_object_symbols(actual, 'ELF64', 62)
        exports = json.loads(captured[ROOT / 'hia/platform/pq_auth/owned_exports.json'])['exports']
        need(symbols['defined'] == set(exports) and symbols['undefined'] ==
             {'calloc', 'free', 'memcpy', 'trnm_pq_auth_private', 'trnm_pq_profile_private', 'trnm_pq_verify_private'},
             'Owner public ABI/imports changed')
        execute(['/usr/bin/objdump', '-dr', output / 'owned.o'])
        need({path: regular(path) for path in captured} == captured, 'Carrier source changed during emission')
        report.update(status='CARRIER_EMITTED_ONLY', source_interval_unchanged=True,
            actual_hia_emitter_executed=True, emitter_image=image_identity,
            emitted_object=identity(actual), full_elf_matches_reviewed_derivation=True,
            exports=sorted(symbols['defined']), imports=sorted(symbols['undefined']))
        return report
    except BaseException:
        report['traceback'] = traceback.format_exc()
        raise
    finally:
        report['source_before'] = {path.relative_to(ROOT).as_posix(): identity(raw)
                                   for path, raw in captured.items()}
        report['source_after'] = {path.relative_to(ROOT).as_posix(): identity(regular(path))
                                  for path in captured}
        (output / 'build.json').write_text(json.dumps(report, sort_keys=True, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend', required=True, choices=('selfhost', 'direct'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    value = build(args.backend, args.output)
    print(json.dumps({'status': value['status'], 'backend': args.backend,
                      'emitted_object': value['emitted_object']}, sort_keys=True))
