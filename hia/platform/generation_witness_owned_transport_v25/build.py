"""Fresh native owned typed transport composition, preserving frozen V17 PQ."""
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
from hia.platform.generation_witness_owned_transport_v25.binding import bind_sources, identity, need
from hia.platform.generation_witness_constructor_v17.build import build as build_constructor
from hia.platform.generation_witness_constructor_v17.link_readback import check_object
from hia.tools import toolchain as tooling

COMPILER_SHA = '87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54'


def build(backend, output):
    output = Path(output)
    need(backend in ('selfhost', 'direct') and output.is_absolute() and output.resolve() == output
         and not output.exists() and not output.is_relative_to(ROOT), 'Fresh external native output required')
    output.mkdir(parents=True, mode=0o700)
    report = {'schema': 'trnm.generation-witness-owned-transport-build.v25', 'status': 'FAIL',
              'backend': backend, 'commands': [], 'units': {},
              'runtime_c_carrier': False, 'host_crypto_callback': False,
              'owned_transport_execution_qualified': False, 'actual_socket_outcomes_qualified': False,
              'v24_signing_cache_integrated': False, 'deadline_performance_closed': False,
              'whole_chain_native': False, 'production_activation': False}

    def execute(argv, raw=None):
        argv = list(map(str, argv))
        label = f'command-{len(report["commands"]):03}'
        row = {'argv': argv, 'cwd': str(ROOT), 'timeout_seconds': 60}
        (output / (label + '.stdin.raw')).write_bytes(raw or b'')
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
            for name, body in [('stdout', stdout), ('stderr', stderr)]:
                path = output / (label + '.' + name + '.raw')
                path.write_bytes(body)
                row[name] = {'path': path.name, **identity(path)}
            report['commands'].append(row)
        done.check_returncode()
        return stdout

    try:
        execute(['bash', ROOT / 'scripts/project-preflight.sh', '--dev'])
        need(not sys.flags.optimize and not os.environ.get('PYTHONOPTIMIZE'), 'Ordinary Python semantics required')
        before = bind_sources()
        compiler = Path(os.environ['HIA_NATIVE_COMPILER']).resolve(strict=True)
        need(identity(compiler)['sha256'] == COMPILER_SHA and os.environ['HIA_NATIVE_COMPILER_SHA256'] == COMPILER_SHA,
             'Actual pinned native compiler required')
        dependency_directory = output / 'native-v17-dependency'
        _, previous = build_constructor(backend, dependency_directory)
        need(previous['status'] == 'NATIVE_COMPOSITION_EMITTED_NOT_EXECUTED'
             and previous['source_interval_unchanged'] is True, 'Fresh frozen native constructor failed')
        dependencies = []
        for name, expected in previous['dependency_objects'].items():
            source, target = dependency_directory / name, output / ('v17-' + name)
            need(identity(source) == expected, 'Fresh native predecessor object changed')
            shutil.copy2(source, target)
            dependencies.append((target, previous['linked_machine_readback'][name]['anchor']))
        report['dependency_build'] = identity(dependency_directory / 'build.json')
        tooling.pinned_toolchain()
        from hepta.object_symbols import inspect_object_symbols
        options = {} if backend == 'direct' else {'compiler': str(compiler), 'compiler_sha256': COMPILER_SHA}
        execute([sys.executable, '-I', '-S', '-B', HERE / 'authoring/generate_terminal.py', '--check'])
        execute([sys.executable, '-I', '-S', '-B', ROOT /
                 'hia/platform/generation_witness_physical_result_v23/authoring/generate.py', '--check'])
        units = [('physical', ROOT / 'hia/platform/generation_witness_physical_result_v23/decision.hepta',
                  'trnm_witness_owned_transport_v25_physical_private'),
                 ('terminal', HERE / 'terminal.hepta', 'trnm_witness_owned_transport_v25_terminal_private')]
        for role, source, anchor in units:
            raw, private = output / (role + '.o'), output / (role + '-private.o')
            receipt, program = tooling.build_native(source, raw, kind='object', byte_exports=('f0',),
                                                     backend=backend, **options)
            need(receipt['ok'] and not receipt['claims']['fallback_used'], 'Actual native typed unit failed')
            symbols = inspect_object_symbols(raw.read_bytes(), 'ELF64', 62)
            need('f0' in symbols['defined'] and symbols['undefined'] <=
                 {'abort', 'calloc', 'free', 'memcpy', 'memset', 'memmove'}, 'Unexpected typed unit imports')
            execute(['/usr/bin/objcopy', '--redefine-sym', 'f0=' + anchor,
                     *['--localize-symbol=' + name for name in sorted(symbols['defined'] - {'f0'})], raw, private])
            after = inspect_object_symbols(private.read_bytes(), 'ELF64', 62)
            need(after == {**symbols, 'defined': frozenset({anchor})}, 'Private native binding changed symbols')
            for label, path in [('raw', raw), ('private', private)]:
                execute(['/usr/bin/objcopy', '--dump-section', '.text=' + str(output / (role + '-' + label + '.text')),
                         path, output / (role + '-' + label + '-copy.o')])
            need((output / (role + '-raw.text')).read_bytes() == (output / (role + '-private.text')).read_bytes(),
                 'Private symbol binding changed native instructions')
            report['units'][role] = {'receipt': receipt, 'functions': len(program['functions']),
                'anchor': anchor, 'private': identity(private), 'private_rename_text_equal': True}
            dependencies.append((private, anchor))
        authoring_path = output / 'carrier-authoring.json'
        execute([sys.executable, '-I', '-S', '-B', HERE / 'authoring/generate_carrier.py',
                 '--check', '--receipt', authoring_path])
        authoring = json.loads(authoring_path.read_bytes())
        emitter = output / 'carrier-emitter.so'
        emission_build, _ = tooling.build_native(HERE / 'carrier_emitter.hepta', emitter,
            kind='shared', byte_exports=('f0',), backend=backend, **options)
        need(emission_build['ok'] and not emission_build['claims']['fallback_used'], 'Native emitter failed')
        carrier = output / 'carrier.o'
        emission = json.loads(execute([sys.executable, '-I', '-S', '-B', HERE / 'emit_host.py'],
            json.dumps({'image': str(emitter), 'sha256': identity(emitter)['sha256'],
                        'object_bytes': authoring['object_bytes'], 'output': str(carrier)}).encode()))
        reference = output / 'carrier-reference.o'
        execute(['/usr/bin/as', '--64', HERE / 'carrier_linux_x64.S', '-o', reference])
        need(emission['status'] == 'PASS' and emission['sealed_memfd'] is True
             and emission['actual_native_emission'] is True and carrier.read_bytes() == reference.read_bytes()
             and identity(carrier)['sha256'] == authoring['object_sha256'], 'Actual HIA emitted carrier differs')
        dependencies.append((carrier, 'trnm_witness_owned_transport_v25_new'))
        need(len(dependencies) == 12, 'Exact native owned/physical/terminal object roster differs')
        image = output / 'witness-owned-transport-v25.so'
        execute(['/usr/bin/cc', '-shared',
            '-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none,--no-relax,-Bsymbolic-functions',
            '-Wl,--version-script=' + str(HERE / 'exports.map'), *[p for p, _ in dependencies], '-o', image])
        exports = json.loads((HERE / 'exports.json').read_bytes())
        wanted = set(exports['pq_auth']) | set(exports['owned_transport'])
        actual = {line.split()[-1] for line in execute(['/usr/bin/nm', '-D', '--defined-only', image]).decode().splitlines()
                  if line.strip()}
        need(actual == wanted and len(actual) == 63, 'Actual owned transport public native ABI differs')
        permitted = set()
        for path, _ in dependencies:
            permitted |= inspect_object_symbols(path.read_bytes(), 'ELF64', 62)['defined']
        readbacks = {path.name: check_object(image.read_bytes(), path.read_bytes(), anchor, permitted)
                     for path, anchor in dependencies}
        need(bind_sources() == before, 'Actual typed owned source interval changed')
        report.update(status='NATIVE_TYPED_OWNED_EMITTED_NOT_EXECUTED', image=str(image),
            image_identity=identity(image), native_object_count=12, public_exports=sorted(actual),
            linked_machine_readback=readbacks, dependency_objects={p.name: identity(p) for p, _ in dependencies},
            source_interval_unchanged=True, sources={str(p): identity(p) for p in before},
            carrier={'authoring': authoring, 'build': emission_build, 'execution': emission,
                     'assembler_reference_linked': False, 'actual_native_carrier_linked': True},
            physical_results_classified_in_hia=True, terminal_priority_in_hia=True,
            same_image_frozen_native_pq=True, same_image_frozen_request_authentication=True)
    except BaseException as error:
        report['error'] = repr(error)
        (output / 'failure.txt').write_text(traceback.format_exc())
        raise
    finally:
        (output / 'build.json').write_text(json.dumps(report, sort_keys=True, indent=2) + '\n')
    return image, report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend', choices=('selfhost', 'direct'), required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    _, result = build(args.backend, args.output)
    print(json.dumps({k: result[k] for k in ('status', 'backend', 'image_identity')}, sort_keys=True))
