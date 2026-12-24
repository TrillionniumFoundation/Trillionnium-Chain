"""Fresh explicit V28 authority with the unchanged V24 HIA owner and lifecycle."""
from pathlib import Path
import argparse
import json
import os
import subprocess
import sys
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SHARED = ROOT / 'hia/platform/pq_sign_matrix_cache_v24'
sys.path.insert(0, str(ROOT))
from hia.platform.pq_sign_matrix_cache_v24.owned_build import build as build_carrier, regular, COMPILER_SHA
from hia.platform.pq_sign_matrix_cache_v24.authoring.derive_owned import identity, need
from hia.platform.generation_witness_constructor_v17.link_readback import check_object
from hia.platform.generation_sqlite_owner_v2.link_readback import Image
from hia.tools import toolchain

AUTH_SHA = '01f68e2248d7323e7656000e3750ce631ef145f0f985864aaff4a95d0ddacb51'
WRAPS = {'calloc': '__wrap_calloc', 'free': '__wrap_free',
         'trnm_pq_auth_private': '__wrap_trnm_pq_auth_private'}


def qualify(backend, output):
    need(output.is_absolute() and output.resolve() == output and not output.exists()
         and not output.is_relative_to(ROOT), 'Fresh external lifecycle build required')
    output.mkdir(parents=True, mode=0o700)
    report = {'schema': 'trnm.pq-sign-optimized-owned-qualification.v28', 'status': 'FAIL',
              'backend': backend, 'commands': [], 'units': {}, 'source_interval_unchanged': False,
              'plain_image_has_test_injection': False, 'observed_image_has_tail_markers': True,
              'full_authentication_qualified': False, 'whole_chain_native': False,
              'witness_deadline_qualified': False, 'production_activation': False}
    captured = {}

    def capture(path):
        raw = regular(path)
        need(path not in captured or captured[path] == raw, 'Qualification source changed')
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

    def text_bytes(path):
        raw = regular(path)
        sections = Image(raw, 1).sections
        code = [row for row in sections if row[1] == 1 and row[2] & 4 and row[5]]
        need(len(code) == 1, 'One actual HIA text section required')
        section = code[0]
        return raw[section[4]:section[4] + section[5]]

    try:
        execute(['bash', ROOT / 'scripts/project-preflight.sh'])
        for name in ('owned_qualify.py', 'auth.hepta', 'authoring/derive.py', 'source-derivation.json'):
            capture(HERE / name)
        for name in ('owned_build.py', 'authoring/derive_owned.py', 'owned_emitter.hepta',
                     'owned-source-inputs.json', 'owned_extent_observer.c', 'owned_lifecycle.py',
                     'cache-source-inputs.json'):
            capture(SHARED / name)
        for provider in ('pq_sign_scalar_inline_v28', 'pq_sign_twiddle_v28'):
            capture(ROOT / 'hia/platform' / provider / 'authoring/derive.py')
        for name in ('owned.map', 'owned_exports.json', 'qualification/api.py',
                     'qualification/allocator_observer.c', 'qualification/cases.json.xz'):
            capture(ROOT / 'hia/platform/pq_auth' / name)
        for name in ('hia/platform/generation_witness_constructor_v17/link_readback.py',
                     'hia/platform/generation_sqlite_owner_v2/link_readback.py',
                     'hia/platform/task_kernel/readback_provider.py'):
            capture(ROOT / name)
        need(identity(captured[HERE / 'auth.hepta'])['sha256'] == AUTH_SHA,
             'Reviewed explicit optimized V28 auth source changed')
        report['carrier_build'] = build_carrier(backend, output / 'carrier')
        for name in report['carrier_build']['source_before']:
            capture(ROOT / name)
        from hepta.object_symbols import inspect_object_symbols
        options = {} if backend == 'direct' else {
            'compiler': os.environ['HIA_NATIVE_COMPILER'], 'compiler_sha256': COMPILER_SHA}
        dependencies = [(output / 'carrier/owned.o', 'trnm_pq_seed_copy')]
        units = [('auth', HERE / 'auth.hepta', 'trnm_pq_auth_private'),
                 ('verify', ROOT / 'hia/src/crypto/pq_auth_verify.hepta', 'trnm_pq_verify_private'),
                 ('profile', ROOT / 'hia/src/crypto/pq_profile_auth.hepta', 'trnm_pq_profile_private')]
        for role, source, symbol in units:
            _, composed, _, _, inputs = toolchain.checked_source(source)
            for path, raw in inputs:
                capture(path)
                need(captured[path] == raw, 'Composed actual core source changed')
            (output / (role + '.composed.hepta')).write_bytes(composed)
            raw_object, private = output / (role + '.o'), output / (role + '-private.o')
            receipt, program = toolchain.build_native(source, raw_object, kind='object',
                byte_exports=('f0',), backend=backend, **options)
            need(receipt['ok'] and receipt['claims']['fallback_used'] is False, 'Real HIA core build failed')
            symbols = inspect_object_symbols(regular(raw_object), 'ELF64', 62)
            execute(['/usr/bin/objcopy', '--redefine-sym', 'f0=' + symbol,
                     *['--localize-symbol=' + name for name in sorted(symbols['defined'] - {'f0'})],
                     raw_object, private])
            need(text_bytes(raw_object) == text_bytes(private), 'Private binding changed HIA instructions')
            report['units'][role] = {'receipt': receipt, 'functions': len(program['functions']),
                'ops': sum(len(block['ops']) for fn in program['functions'] for block in fn['blocks']),
                'blocks': sum(len(fn['blocks']) for fn in program['functions']),
                'max_function_blocks': max(len(fn['blocks']) for fn in program['functions']),
                'private_object': identity(regular(private)), 'symbol': symbol,
                'private_rename_text_equal': True}
            dependencies.append((private, symbol))
        need(report['units']['auth']['functions'] == 127 and report['units']['auth']['ops'] == 7596
             and report['units']['auth']['blocks'] == 1408
             and report['units']['auth']['max_function_blocks'] == 114,
             'Reviewed full V28 auth unit changed')
        linker = ['/usr/bin/ld', '-m', 'elf_x86_64', '-shared', '-z', 'defs', '-z', 'noexecstack',
                  '-z', 'relro', '-z', 'now', '--build-id=none', '--hash-style=both']
        exports = json.loads(captured[ROOT / 'hia/platform/pq_auth/owned_exports.json'])['exports']
        plain = output / 'pq-owned.so'
        execute([*linker, '--version-script=' + str(ROOT / 'hia/platform/pq_auth/owned.map'),
                 *[path for path, _ in dependencies], '-lc', '-o', plain])
        native_names = set(exports) | {symbol for _, _, symbol in units}
        report['plain_readback'] = {path.name: check_object(regular(plain), regular(path), anchor, native_names)
                                     for path, anchor in dependencies}
        public = execute(['/usr/bin/nm', '-D', '--defined-only', plain]).decode().splitlines()
        need(sorted(row.split()[-1] for row in public if row.strip()) == sorted(exports),
             'Plain production image has unexpected exports')
        report['plain_image'] = identity(regular(plain))
        observer = output / 'observed'
        observer.mkdir()
        test_exports = ['trnm_pq_test_stat', 'trnm_pq_test_fail_after', 'trnm_pq_test_probe',
                        'trnm_pq24_extent_count', 'trnm_pq24_extent_row',
                        'trnm_pq24_extent_poison', 'trnm_pq24_extent_probe']
        version = observer / 'exports.map'
        version.write_text('{ global:\n' + ''.join('  ' + name + ';\n' for name in exports + test_exports)
                           + 'local: *; };\n')
        observer_objects = []
        for label, source in [('allocator', ROOT / 'hia/platform/pq_auth/qualification/allocator_observer.c'),
                              ('extent', SHARED / 'owned_extent_observer.c')]:
            target = observer / (label + '.o')
            execute(['/usr/bin/cc', '-std=c11', '-O2', '-fPIC', '-fstack-protector-strong',
                     '-Wall', '-Wextra', '-Werror', '-c', source, '-o', target])
            observer_objects.append(target)
        observed = observer / 'pq-owned-observed.so'
        execute([*linker, *['--wrap=' + name for name in WRAPS], '--version-script=' + str(version),
                 *[path for path, _ in dependencies], *observer_objects, '-lc', '-lpthread', '-o', observed])
        report['observed_readback'] = {}
        for path, anchor in dependencies:
            undefined = inspect_object_symbols(regular(path), 'ELF64', 62)['undefined']
            proof = observer / (path.name + '.exact-wrap.o')
            renamed = {name: WRAPS[name] for name in sorted(undefined & WRAPS.keys())}
            execute(['/usr/bin/objcopy', *['--redefine-sym=' + name + '=' + target for name, target in renamed.items()],
                     path, proof])
            need(text_bytes(path) == text_bytes(proof), 'Test relocation-name proof changed native instructions')
            report['observed_readback'][path.name] = {
                'exact_test_relocation_names': renamed,
                'full_text': check_object(regular(observed), regular(proof), anchor, native_names | set(WRAPS.values()))}
        public = execute(['/usr/bin/nm', '-D', '--defined-only', observed]).decode().splitlines()
        need(sorted(row.split()[-1] for row in public if row.strip()) == sorted(exports + test_exports),
             'Resource observer exports changed')
        report['observed_image'] = identity(regular(observed))
        report['observer_objects'] = {path.name: identity(regular(path)) for path in observer_objects}
        result = json.loads(execute([sys.executable, '-I', '-S', '-B', SHARED / 'owned_lifecycle.py',
            '--image', observed, '--image-sha256', report['observed_image']['sha256'], '--output', output / 'observations']))
        need(result == json.loads((output / 'observations/result.json').read_bytes())
             and result['status'] == 'OWNED_CAPACITY_LIFECYCLE_PASS', 'Real ownership lifecycle observations failed')
        need({path: regular(path) for path in captured} == captured, 'Lifecycle producer interval changed')
        report.update(status='OWNED_CAPACITY_LIFECYCLE_PASS', source_interval_unchanged=True,
                      observations=result, all_four_native_objects_fully_checked_in_both_images=True)
        return report
    except BaseException:
        report['traceback'] = traceback.format_exc()
        raise
    finally:
        report['source_before'] = {path.relative_to(ROOT).as_posix(): identity(raw) for path, raw in captured.items()}
        report['source_after'] = {path.relative_to(ROOT).as_posix(): identity(regular(path)) for path in captured}
        (output / 'result.json').write_text(json.dumps(report, sort_keys=True, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend', required=True, choices=('selfhost', 'direct'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = qualify(args.backend, args.output)
    print(json.dumps({'status': result['status'], 'backend': args.backend,
                      'plain_image': result['plain_image'],
                      'actual_private_auth_calls': result['observations']['actual_private_auth_calls']}, sort_keys=True))
