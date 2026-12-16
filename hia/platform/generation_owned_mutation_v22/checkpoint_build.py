"""Build a fresh real SQLite checkpoint reader without a Witness response shim."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import traceback

from hia.platform.generation_sqlite_readback_current_v11.binding import bind_sources as bind_v11
from hia.platform.generation_sqlite_readback_current_v11.build import LinkedOwner
from hia.platform.generation_witness_constructor_v17.link_readback import check_object
from hia.platform.generation_sqlite_owner_v2.link_readback import check_linked_provider
from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.tests.test_settlement_generation_sqlite_observation_v2 import provider_dependencies
from hia.tools import toolchain as tooling

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
COMPILER_SHA = '87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54'
ENTRY = 'trnm_generation_owned_mutation_v22_checkpoint'
OWN_FILES = ('checkpoint.h', 'checkpoint_linux_x64.S', 'checkpoint.hepta', 'checkpoint_emitter.hepta',
             'checkpoint-exports.map', 'checkpoint_build.py', 'emit_host.py',
             'checkpoint-source-inputs.json',
             'checkpoint-component-fragment.json', 'CHECKPOINT.md',
             'authoring/checkpoint.dsl.py', 'authoring/generate_checkpoint.py', 'authoring/generate_carrier.py')


def need(value, reason):
    if not value:
        raise ValueError(reason)


def identity(path):
    path = Path(path)
    need(path.is_file() and not path.is_symlink(), 'Ordinary source/artifact required: ' + str(path))
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def bind_sources():
    sources = bind_v11()
    pins = json.loads((HERE / 'checkpoint-source-inputs.json').read_bytes())
    need(pins['schema'] == 'trnm.generation-checkpoint-frozen-inputs.v22', 'Wrong checkpoint source binding schema')
    for name, expected in pins['files'].items():
        path = ROOT / name
        need(identity(path) == expected, 'Frozen checkpoint predecessor changed: ' + name)
        sources[path] = path.read_bytes()
    for name in OWN_FILES:
        path = HERE / name
        need(not path.is_symlink(), 'Linked checkpoint source')
        sources[path] = path.read_bytes()
    original = (ROOT / 'hia/platform/generation_sqlite_readback_current_v11/carrier_linux_x64.S').read_text()
    a = original.index('.type gc11_snapshot_transport,@function')
    marker = '.size gc11_snapshot_transport,.-gc11_snapshot_transport'
    b = original.index(marker) + len(marker)
    expected = original[a:b].replace('gc11_snapshot_transport', 'gm22_snapshot_transport').replace(
        '.Lsnapshot', '.Lcp22_snapshot')
    actual = (HERE / 'checkpoint_linux_x64.S').read_text()
    a = actual.index('.type gm22_snapshot_transport,@function')
    marker = '.size gm22_snapshot_transport,.-gm22_snapshot_transport'
    b = actual.index(marker) + len(marker)
    need(actual[a:b] == expected, 'Frozen actual snapshot transport changed beyond local symbol names')
    return sources


def build(backend, output):
    output = Path(output)
    need(backend in ('selfhost', 'direct') and output.is_absolute() and output.resolve() == output
         and not output.exists() and not output.is_relative_to(ROOT), 'Fresh external checkpoint build required')
    output.mkdir(parents=True, mode=0o700)
    report = {'schema': 'trnm.generation-checkpoint-native-build.v22', 'status': 'FAIL',
              'backend': backend, 'commands': [], 'native_cases_executed': False,
              'runtime_c_carrier': False, 'witness_response_invented': False,
              'mutation_coordinator_qualified': False, 'whole_chain_native': False, 'production_activation': False}

    def execute(argv, raw=None):
        argv = list(map(str, argv))
        prefix = 'command-' + str(len(report['commands'])).zfill(3)
        row = {'argv': argv, 'cwd': str(ROOT), 'timeout_seconds': 60}
        stdout = stderr = b''
        (output / (prefix + '.stdin.raw')).write_bytes(raw or b'')
        try:
            done = subprocess.run(argv, input=raw, cwd=ROOT, capture_output=True, timeout=60)
            stdout, stderr = done.stdout, done.stderr
            row.update(returncode=done.returncode, timed_out=False)
        except subprocess.TimeoutExpired as error:
            stdout, stderr = error.stdout or b'', error.stderr or b''
            row.update(returncode=None, timed_out=True)
            raise
        finally:
            for stream, value in (('stdout', stdout), ('stderr', stderr)):
                path = output / (prefix + '.' + stream + '.raw')
                path.write_bytes(value)
                row[stream] = {'path': path.name, **identity(path)}
            report['commands'].append(row)
        done.check_returncode()
        return stdout

    try:
        execute(['bash', ROOT / 'scripts/project-preflight.sh'])
        before = bind_sources()
        compiler = Path(os.environ['HIA_NATIVE_COMPILER']).resolve(strict=True)
        need(identity(compiler)['sha256'] == COMPILER_SHA
             and os.environ['HIA_NATIVE_COMPILER_SHA256'] == COMPILER_SHA, 'Actual pinned compiler required')
        provider = ProviderBuild(provider_dependencies(), output / 'provider').run().parent
        with LinkedOwner(backend, provider, output=output / 'native-readback-dependency') as dependency:
            need(dependency.receipt['status'] == 'PASS'
                 and dependency.receipt['checkpoint_comparison_in_hia'] is True, 'Actual fresh V11 build failed')
            report['predecessor_build'] = identity(output / 'native-readback-dependency/build.json')
        tooling.pinned_toolchain()
        from hepta.object_symbols import inspect_object_symbols
        dependencies = []
        for role in ('step', 'snapshot'):
            source = output / 'native-readback-dependency' / (role + '-private.o')
            target = output / ('v11-' + role + '-private.o')
            shutil.copy2(source, target)
            dependencies.append((target, 'trnm_generation_current_v11_' + role))
        execute([sys.executable, '-I', '-S', '-B', HERE / 'authoring/generate_checkpoint.py', '--check'])
        execute([sys.executable, '-I', '-S', '-B', HERE / 'authoring/generate_carrier.py',
                 '--unit', 'checkpoint', '--check', '--receipt', output / 'checkpoint-authoring.json'])
        authoring = json.loads((output / 'checkpoint-authoring.json').read_bytes())
        options = {} if backend == 'direct' else {'compiler': str(compiler), 'compiler_sha256': COMPILER_SHA}
        raw, private = output / 'checkpoint-gate.o', output / 'checkpoint-gate-private.o'
        native, program = tooling.build_native(HERE / 'checkpoint.hepta', raw, kind='object',
                                               byte_exports=('f0',), backend=backend, **options)
        need(native['ok'] and not native['claims']['fallback_used'], 'Actual HIA checkpoint gate failed')
        symbols = inspect_object_symbols(raw.read_bytes(), 'ELF64', 62)
        need('f0' in symbols['defined'] and symbols['undefined'] <=
             {'abort', 'calloc', 'free', 'memcpy', 'memset', 'memmove'}, 'Unexpected HIA checkpoint import')
        anchor = ENTRY + '_gate'
        execute(['/usr/bin/objcopy', '--redefine-sym', 'f0=' + anchor,
                 *['--localize-symbol=' + name for name in sorted(symbols['defined'] - {'f0'})], raw, private])
        for label, path in (('raw', raw), ('private', private)):
            execute(['/usr/bin/objcopy', '--dump-section', '.text=' + str(output / (label + '.text')),
                     path, output / (label + '-text-copy.o')])
        need((output / 'raw.text').read_bytes() == (output / 'private.text').read_bytes(),
             'Private gate binding changed native instructions')
        dependencies.append((private, anchor))
        report['gate'] = {'build': native, 'functions': len(program['functions']), 'private_rename_text_equal': True}
        emitter = output / 'checkpoint-emitter.so'
        emitted_build, _ = tooling.build_native(HERE / 'checkpoint_emitter.hepta', emitter,
            kind='shared', byte_exports=('f0',), backend=backend, **options)
        need(emitted_build['ok'] and not emitted_build['claims']['fallback_used'], 'Native emitter build failed')
        carrier = output / 'checkpoint-carrier.o'
        emitted = json.loads(execute([sys.executable, '-I', '-S', '-B', HERE / 'emit_host.py'],
            json.dumps({'image': str(emitter), 'sha256': identity(emitter)['sha256'],
                        'object_bytes': authoring['object_bytes'], 'output': str(carrier)}).encode()))
        reference = output / 'checkpoint-reference.o'
        execute(['/usr/bin/as', '--64', HERE / 'checkpoint_linux_x64.S', '-o', reference])
        need(emitted['status'] == 'PASS' and emitted['actual_native_emission'] is True
             and emitted['sealed_memfd'] is True and carrier.read_bytes() == reference.read_bytes()
             and identity(carrier)['sha256'] == authoring['object_sha256'], 'Actual carrier/reference mismatch')
        dependencies.append((carrier, ENTRY))
        provider_objects = []
        for name in ('sqlite', 'witness', 'provider'):
            target = output / ('provider-' + name + '.o')
            shutil.copy2(provider / (name + '.o'), target)
            provider_objects.append(target)
        image = output / 'generation-checkpoint-v22.so'
        execute(['/usr/bin/cc', '-shared',
                 '-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none,--no-relax,-Bsymbolic-functions',
                 '-Wl,--version-script=' + str(HERE / 'checkpoint-exports.map'),
                 *[path for path, _ in dependencies], *provider_objects, '-lm', '-ldl', '-lpthread', '-o', image])
        exports = {line.split()[-1] for line in execute(['/usr/bin/nm', '-D', '--defined-only', image]).decode().splitlines()
                   if line.strip()}
        need(exports == {ENTRY}, 'Actual checkpoint-only export surface differs')
        permitted = {'trnm_task_provider', 'trnm_task_provider_new', 'trnm_task_provider_reset', 'trnm_task_provider_free'}
        for path, _ in dependencies:
            permitted |= inspect_object_symbols(path.read_bytes(), 'ELF64', 62)['defined']
        readbacks = {path.name: check_object(image.read_bytes(), path.read_bytes(), anchor, permitted)
                     for path, anchor in dependencies}
        provider_readback = check_linked_provider(image.read_bytes(),
            (output / 'provider-provider.o').read_bytes(), (output / 'provider-witness.o').read_bytes(),
            (output / 'provider-sqlite.o').read_bytes())
        need(bind_sources() == before, 'Actual checkpoint source interval changed')
        report.update(status='NATIVE_CHECKPOINT_EMITTED_NOT_EXECUTED', image=str(image), image_identity=identity(image),
            public_exports=sorted(exports), native_object_count=4, provider_object_count=3,
            dependency_objects={path.name: identity(path) for path, _ in dependencies},
            provider_objects={path.name: identity(path) for path in provider_objects},
            carrier={'authoring': authoring, 'native_build': emitted_build, 'native_execution': emitted,
                     'assembler_reference_linked': False, 'actual_native_carrier_linked': True},
            linked_machine_readback=readbacks, sqlite_direct_targets=provider_readback,
            source_interval_unchanged=True, sources={str(path): identity(path) for path in before})
    except BaseException as error:
        report['error'] = repr(error)
        (output / 'failure.txt').write_text(traceback.format_exc())
        raise
    finally:
        (output / 'build.json').write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
    return image, report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend', choices=('selfhost', 'direct'), required=True)
    parser.add_argument('--output', type=Path, required=True)
    arguments = parser.parse_args()
    image, result = build(arguments.backend, arguments.output)
    print(json.dumps({key: result[key] for key in ('status', 'backend', 'image_identity')}, sort_keys=True))
