"""Fresh thirteen-object Witness composition with the explicit V28 optimized authority."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from hia.platform.generation_witness_optimized_native_stack_v30.binding import bind_sources, identity, need
from hia.platform.generation_witness_owned_transport_v25.build import build as build_typed
from hia.platform.pq_sign_matrix_cache_v24.owned_build import build as build_cached_owner
from hia.platform.generation_witness_linux_io_v26.build import build as build_linux
from hia.platform.generation_witness_constructor_v17.link_readback import check_object
from hia.platform.generation_sqlite_owner_v2.link_readback import Image
from hia.tools import toolchain
from hia.platform.generation_witness_optimized_native_stack_v30.contract import AUTH_SOURCE, authority_profile, unit_stem

COMPILER_SHA = '87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54'
KEPT_TYPED = ('v17-v16-carrier.o', 'v17-v16-step-private.o', 'v17-binding-private.o',
              'v17-admission-private.o', 'v17-carrier.o', 'physical-private.o',
              'terminal-private.o', 'carrier.o')
REMOVED_PQ = ('v17-pq-owned.o', 'v17-pq-auth-private.o',
              'v17-pq-verify-private.o', 'v17-pq-profile-private.o')
NATIVE_OBJECTS = tuple('typed-' + name for name in KEPT_TYPED) + (
    'cached-owned.o', 'optimized-auth-private.o', 'cached-verify-private.o',
    'cached-profile-private.o', 'linux-io.o')
LINK_FLAGS = '-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none,--no-relax,-Bsymbolic-functions'


def text_bytes(path):
    raw = Path(path).read_bytes()
    sections = [row for row in Image(raw, 1).sections if row[1] == 1 and row[2] & 4 and row[5]]
    need(len(sections) == 1, 'Exactly one native instruction section required')
    section = sections[0]
    return raw[section[4]:section[4] + section[5]]


def build(backend, output):
    output = Path(output)
    need(backend in ('selfhost', 'direct') and output.is_absolute()
         and output.resolve() == output and not output.exists()
         and not output.is_relative_to(ROOT), 'Fresh external composition output required')
    output.mkdir(parents=True, mode=0o700)
    report = {'schema': 'trnm.generation-witness-optimized-native-stack-build.v30', 'status': 'FAIL',
        'backend': backend, 'commands': [], 'pq_units': {},
        'runtime_c_carrier': False, 'host_crypto_callback': False, 'host_physical_callback': False,
        'owned_transport_execution_qualified': False, 'actual_socket_outcomes_qualified': False,
        'deadline_performance_closed': False, 'whole_chain_native': False, 'production_activation': False}

    def execute(argv, raw=None):
        argv = list(map(str, argv))
        stem = 'command-' + str(len(report['commands'])).zfill(3)
        (output / (stem + '.stdin.raw')).write_bytes(raw or b'')
        row = {'argv': argv, 'cwd': str(ROOT), 'timeout_seconds': 60}
        stdout = stderr = b''
        try:
            done = subprocess.run(argv, input=raw, cwd=ROOT, capture_output=True, timeout=60)
            stdout, stderr = done.stdout, done.stderr
            row.update(returncode=done.returncode, timed_out=False)
        except subprocess.TimeoutExpired as error:
            stdout, stderr = error.stdout or b'', error.stderr or b''
            row.update(returncode=None, timed_out=True)
            raise
        finally:
            for name, contents in (('stdout', stdout), ('stderr', stderr)):
                path = output / (stem + '.' + name + '.raw')
                path.write_bytes(contents)
                row[name] = {'path': path.name, **identity(path)}
            report['commands'].append(row)
        done.check_returncode()
        return stdout

    try:
        execute(['bash', ROOT / 'scripts/project-preflight.sh'])
        need(not sys.flags.optimize and not os.environ.get('PYTHONOPTIMIZE'),
             'Ordinary Python validation semantics required')
        before = bind_sources()
        compiler = Path(os.environ['HIA_NATIVE_COMPILER']).resolve(strict=True)
        need(identity(compiler)['sha256'] == COMPILER_SHA
             and os.environ['HIA_NATIVE_COMPILER_SHA256'] == COMPILER_SHA,
             'Actual pinned selfhost compiler required')
        typed = output / 'native-v25-dependency'
        _, previous = build_typed(backend, typed)
        need(previous['status'] == 'NATIVE_TYPED_OWNED_EMITTED_NOT_EXECUTED'
             and previous['source_interval_unchanged'] is True
             and set(previous['dependency_objects']) == set(KEPT_TYPED + REMOVED_PQ),
             'Fresh typed owner dependency or complete object roster differs')
        dependencies = []
        for name in KEPT_TYPED:
            source, target = typed / name, output / ('typed-' + name)
            need(identity(source) == previous['dependency_objects'][name], 'Typed predecessor object changed')
            shutil.copy2(source, target)
            dependencies.append((target, previous['linked_machine_readback'][name]['anchor']))
        report['typed_dependency_build'] = identity(typed / 'build.json')
        report['excluded_frozen_pq_objects'] = list(REMOVED_PQ)
        cache_root = ROOT / 'hia/platform/pq_sign_matrix_cache_v24'
        execute([sys.executable, '-I', '-S', '-B', cache_root / 'authoring/derive_cache.py', '--check'])
        execute([sys.executable, '-I', '-S', '-B',
                 ROOT / 'hia/platform/pq_sign_optimized_v28/authoring/derive.py', '--check'])
        cache = output / 'native-v24-owner'
        carrier = build_cached_owner(backend, cache)
        need(carrier['status'] == 'CARRIER_EMITTED_ONLY'
             and carrier['source_interval_unchanged'] is True
             and carrier['actual_hia_emitter_executed'] is True
             and carrier['full_elf_matches_reviewed_derivation'] is True,
             'The actual cached native owner emitter did not pass')
        shutil.copy2(cache / 'owned.o', output / 'cached-owned.o')
        need(identity(output / 'cached-owned.o') == carrier['emitted_object'], 'Cached owner copy differs')
        dependencies.append((output / 'cached-owned.o', 'trnm_pq_seed_copy'))
        report['cached_owner_build'] = identity(cache / 'build.json')
        toolchain.pinned_toolchain()
        from hepta.object_symbols import inspect_object_symbols
        options = {} if backend == 'direct' else {'compiler': str(compiler), 'compiler_sha256': COMPILER_SHA}
        for role, source, anchor in (
            ('auth', ROOT / AUTH_SOURCE, 'trnm_pq_auth_private'),
            ('verify', ROOT / 'hia/src/crypto/pq_auth_verify.hepta', 'trnm_pq_verify_private'),
            ('profile', ROOT / 'hia/src/crypto/pq_profile_auth.hepta', 'trnm_pq_profile_private')):
            raw, private = output / (unit_stem(role) + '.o'), output / (unit_stem(role) + '-private.o')
            receipt, program = toolchain.build_native(source, raw, kind='object',
                byte_exports=('f0',), backend=backend, **options)
            need(receipt['ok'] is True and receipt['claims']['fallback_used'] is False,
                 'Actual native cached composition unit failed')
            symbols = inspect_object_symbols(raw.read_bytes(), 'ELF64', 62)
            need('f0' in symbols['defined'], 'Native cached unit lost its entry')
            execute(['/usr/bin/objcopy', '--redefine-sym', 'f0=' + anchor,
                     *['--localize-symbol=' + name for name in sorted(symbols['defined'] - {'f0'})],
                     raw, private])
            rebound = inspect_object_symbols(private.read_bytes(), 'ELF64', 62)
            need(rebound == {**symbols, 'defined': frozenset({anchor})}
                 and text_bytes(raw) == text_bytes(private),
                 'Private cached binding changed symbols or instructions')
            report['pq_units'][role] = {
                'source': source.relative_to(ROOT).as_posix(), 'receipt': receipt,
                'functions': len(program['functions']),
                'blocks': sum(len(fn['blocks']) for fn in program['functions']),
                'max_blocks_per_function': max(len(fn['blocks']) for fn in program['functions']),
                'ops': sum(len(block['ops']) for fn in program['functions'] for block in fn['blocks']),
                'raw_object': identity(raw), 'private_object': identity(private),
                'anchor': anchor, 'private_rename_text_equal': True}
            if role == 'auth':
                report['authority_profile'] = authority_profile(program)
            dependencies.append((private, anchor))
        need(report['pq_units']['auth']['functions'] == 127
             and report['pq_units']['auth']['ops'] == 7596, 'Complete reviewed optimized auth program differs')
        physical = output / 'native-v26-dependency' / backend
        _, linux = build_linux(backend, physical)
        need(linux['status'] == 'NATIVE_PHYSICAL_IO_EMITTED_NOT_EXECUTED'
             and linux['source_interval_unchanged'] is True and linux['direct_linux_syscalls'] is True
             and linux['undefined_symbols'] == [] and linux['runtime_needed_libraries'] == [],
             'Fresh direct native physical dependency failed')
        shutil.copy2(physical / 'io-emitted.o', output / 'linux-io.o')
        need(identity(output / 'linux-io.o') == linux['emitted_object'], 'Native physical object copy differs')
        dependencies.append((output / 'linux-io.o', 'trnm_witness_linux_io_v26_new'))
        report['physical_dependency_build'] = identity(physical / 'build.json')
        need(tuple(path.name for path, _ in dependencies) == NATIVE_OBJECTS and len(dependencies) == 13,
             'Exact thirteen-object composition differs')
        image = output / 'witness-optimized-native-stack-v30.so'
        execute(['/usr/bin/cc', '-shared', LINK_FLAGS,
                 '-Wl,--version-script=' + str(HERE / 'exports.map'),
                 *[path for path, _ in dependencies], '-o', image])
        exports = json.loads((HERE / 'exports.json').read_bytes())
        wanted = set(exports['pq_auth']) | set(exports['owned_transport']) | set(exports['linux_io'])
        public = sorted(line.split()[-1] for line in execute(
            ['/usr/bin/nm', '-D', '--defined-only', image]).decode().splitlines() if line.strip())
        need(set(public) == wanted and len(public) == 68, 'Exact public native composition ABI differs')
        permitted = set()
        for path, _ in dependencies:
            permitted.update(inspect_object_symbols(path.read_bytes(), 'ELF64', 62)['defined'])
        links = {path.name: check_object(image.read_bytes(), path.read_bytes(), anchor, permitted)
                 for path, anchor in dependencies}
        need(bind_sources() == before, 'Actual composition source interval changed')
        report.update(status='OPTIMIZED_NATIVE_STACK_EMITTED_NOT_EXECUTED',
            image=str(image), image_identity=identity(image), native_object_count=13,
            public_exports=public, dependency_objects={path.name: identity(path) for path, _ in dependencies},
            linked_machine_readback=links, source_interval_unchanged=True,
            sources={str(path): identity(path) for path in before},
            v24_owned_cache_carrier_integrated=True, v28_optimized_auth_integrated=True, direct_linux_physical_integrated=True,
            physical_results_classified_in_hia=True, terminal_priority_in_hia=True,
            same_image_v28_native_pq=True, same_image_frozen_request_authentication=True)
        return image, report
    except BaseException as error:
        report['error'] = repr(error)
        (output / 'failure.txt').write_text(traceback.format_exc())
        raise
    finally:
        (output / 'build.json').write_text(json.dumps(report, sort_keys=True, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend', choices=('selfhost', 'direct'), required=True)
    parser.add_argument('--output', type=Path, required=True)
    arguments = parser.parse_args()
    _, observed = build(arguments.backend, arguments.output)
    print(json.dumps({name: observed[name] for name in ('status', 'backend', 'image_identity')}, sort_keys=True))
