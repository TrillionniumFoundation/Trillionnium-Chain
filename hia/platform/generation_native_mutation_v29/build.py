"""Build real HIA mutation, owned Witness, held prepare and physical rereads."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import traceback
from hia.platform.generation_native_mutation_v29.binding import ROOT, HERE, bind_sources, need
from hia.platform.generation_owned_mutation_v22.checkpoint_build import identity
from hia.platform.generation_sqlite_readback_recoverable_owner_v20.build import build as build_owned
from hia.platform.generation_sqlite_fenced_prepare_v21.build import LinkedOwner as FencedPrepare
from hia.platform.generation_sqlite_fenced_prepare_v21.link_readback import check_carrier as check_prepare_carrier
from hia.platform.generation_witness_constructor_v17.link_readback import check_object
from hia.platform.generation_sqlite_owner_v2.link_readback import check_linked_provider
from hia.tools import toolchain as tooling
from hia.platform.generation_witness_native_stack_v27.build import build as build_native_witness, text_bytes

COMPILER_SHA = '87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54'
CHECKPOINT = ROOT / 'hia/platform/generation_owned_mutation_v22'
EXCLUDED_WITNESS = {
    'pq-owned.o', 'pq-auth-private.o', 'pq-verify-private.o', 'pq-profile-private.o',
    'v16-carrier.o', 'v16-step-private.o', 'binding-private.o', 'admission-private.o', 'v17-carrier.o'}
V20_RENAMES = {
    'trnm_witness_constructor_v17_new': 'gm29_witness_new_private',
    'trnm_witness_constructor_v17_request': 'trnm_witness_owned_transport_v25_request',
    'trnm_witness_constructor_v17_close': 'trnm_witness_owned_transport_v25_close',
    'trnm_witness_constructor_v17_is_unavailable': 'trnm_witness_owned_transport_v25_is_unavailable'}
MUTATION_RENAMES = {
    'trnm_generation_owned_mutation_v22_' + suffix:
        ('gm29_mutation_new_private' if suffix == 'new'
         else 'trnm_generation_native_mutation_v29_' + suffix)
    for suffix in ('new', 'prepare', 'is_quarantined', 'is_witness_unavailable',
                   'construction_error', 'close', 'checkpoint')}



def build(backend, output):
    output = Path(output)
    need(backend in ('selfhost', 'direct') and output.is_absolute() and output.resolve() == output
         and not output.exists() and not output.is_relative_to(ROOT), 'Fresh external native mutation build required')
    output.mkdir(parents=True, mode=0o700)
    report = {'schema': 'trnm.generation-native-mutation-build.v29', 'status': 'FAIL',
              'backend': backend, 'commands': [], 'units': {}, 'carriers': {}, 'symbol_rebindings': {},
              'native_constructor_execution_qualified': False, 'native_mutation_execution_qualified': False,
              'runtime_c_carrier': False, 'host_business_decision_proxy': False,
              'host_crypto_callback_used': False, 'host_physical_callback_used': False,
              'whole_chain_native': False, 'production_activation': False}

    def execute(argv, raw=None):
        argv = list(map(str, argv))
        label = 'command-' + str(len(report['commands'])).zfill(3)
        row = {'argv': argv, 'cwd': str(ROOT), 'timeout_seconds': 60}
        stdout = stderr = b''
        (output / (label + '.stdin.raw')).write_bytes(raw or b'')
        try:
            done = subprocess.run(argv, input=raw, cwd=ROOT, capture_output=True, timeout=60)
            stdout, stderr = done.stdout, done.stderr
            row.update(returncode=done.returncode, timed_out=False)
        except subprocess.TimeoutExpired as error:
            stdout, stderr = error.stdout or b'', error.stderr or b''
            row.update(returncode=None, timed_out=True)
            raise
        finally:
            for name, data in (('stdout', stdout), ('stderr', stderr)):
                path = output / (label + '.' + name + '.raw')
                path.write_bytes(data)
                row[name] = {'path': path.name, **identity(path)}
            report['commands'].append(row)
        done.check_returncode()
        return stdout

    def rebind(source, target, renames):
        symbols = inspect_object_symbols(source.read_bytes(), 'ELF64', 62)
        present = symbols['defined'] | symbols['undefined']
        selected = {name: value for name, value in renames.items() if name in present}
        need(selected, 'Reviewed object rebinding has no actual target')
        execute(['/usr/bin/objcopy',
                 *['--redefine-sym=' + name + '=' + value for name, value in selected.items()],
                 source, target])
        expected = dict(symbols)
        for kind in ('defined', 'undefined'):
            expected[kind] = frozenset(selected.get(name, name) for name in symbols[kind])
        actual = inspect_object_symbols(target.read_bytes(), 'ELF64', 62)
        need(actual == expected and text_bytes(source) == text_bytes(target),
             'Explicit private symbol rebinding changed instructions or another symbol')
        report['symbol_rebindings'][target.name] = {
            'source': source.name, 'source_identity': identity(source),
            'target_identity': identity(target), 'mapping': selected,
            'complete_instruction_bytes_unchanged': True}

    try:
        execute(['bash', ROOT / 'scripts/project-preflight.sh'])
        before = bind_sources()
        compiler = Path(os.environ['HIA_NATIVE_COMPILER']).resolve(strict=True)
        need(identity(compiler)['sha256'] == COMPILER_SHA
             and os.environ['HIA_NATIVE_COMPILER_SHA256'] == COMPILER_SHA, 'Actual pinned native compiler required')
        tooling.pinned_toolchain()
        from hepta.object_symbols import inspect_object_symbols
        owned_directory = output / 'native-owned-dependency'
        _, owned = build_owned(backend, owned_directory)
        need(owned['status'] == 'NATIVE_COMPOSITION_EMITTED_NOT_EXECUTED'
             and owned['source_interval_unchanged'] is True and owned['test_fault_wrapper_linked'] is False,
             'Fresh owned Witness dependency failed')
        prepare_directory = output / 'native-fenced-prepare-dependency'
        with FencedPrepare(backend, owned_directory / 'provider', output=prepare_directory) as dependency:
            prepared = dependency.receipt
            need(prepared['status'] == 'PASS' and prepared['observed'] is False
                 and prepared['physical_held_snapshot_fence'] is True
                 and prepared['held_write_transaction'] is True, 'Fresh actual held prepare dependency failed')
        witness_directory = output / 'native-witness-stack-dependency'
        _, witness = build_native_witness(backend, witness_directory)
        need(witness['status'] == 'NATIVE_STACK_EMITTED_NOT_EXECUTED'
             and witness['source_interval_unchanged'] is True
             and witness['native_object_count'] == 13
             and witness['v24_signing_cache_integrated'] is True
             and witness['direct_linux_physical_integrated'] is True,
             'Fresh same-image native Witness stack failed')
        need(EXCLUDED_WITNESS <= set(owned['dependency_objects']),
             'Complete old Witness replacement roster differs')
        dependencies = []
        for name, expected in owned['dependency_objects'].items():
            if name in EXCLUDED_WITNESS:
                continue
            source, target = owned_directory / name, output / ('v20-' + name)
            need(identity(source) == expected, 'Owned native dependency object changed')
            if name == 'carrier.o':
                rebind(source, target, V20_RENAMES)
                need(report['symbol_rebindings'][target.name]['mapping'] == V20_RENAMES,
                     'All four actual V20 private Witness calls must be rebound')
            else:
                shutil.copy2(source, target)
            dependencies.append((target, owned['linked_machine_readback'][name]['anchor']))
        need(len(dependencies) == 7, 'Exactly seven retained V20 objects required')
        for name, expected in witness['dependency_objects'].items():
            source, target = witness_directory / name, output / ('v27-' + name)
            need(identity(source) == expected, 'Actual native Witness object changed')
            shutil.copy2(source, target)
            dependencies.append((target, witness['linked_machine_readback'][name]['anchor']))
        for role, row in prepared['units'].items():
            source = prepare_directory / (role + '-private.o')
            target = output / ('v21-' + role + '-private.o')
            need(identity(source)['sha256'] == row['private_sha256'], 'Fenced prepare private object changed')
            shutil.copy2(source, target)
            dependencies.append((target, row['symbol']))
        shutil.copy2(prepare_directory / 'carrier.o', output / 'v21-carrier.o')
        dependencies.append((output / 'v21-carrier.o', 'trnm_generation_sqlite_fenced_prepare_v21'))
        report['dependency_builds'] = {'owned': identity(owned_directory / 'build.json'),
            'fenced_prepare': identity(prepare_directory / 'build.json'),
            'native_witness': identity(witness_directory / 'build.json')}
        report['excluded_uncached_witness_objects'] = sorted(EXCLUDED_WITNESS)
        tooling.pinned_toolchain()
        from hepta.object_symbols import inspect_object_symbols
        options = {} if backend == 'direct' else {'compiler': str(compiler), 'compiler_sha256': COMPILER_SHA}
        for role, source_root, anchor in (
            ('checkpoint', CHECKPOINT, 'trnm_generation_owned_mutation_v22_checkpoint_gate'),
            ('coordinator', HERE, 'trnm_generation_owned_mutation_v22_step')):
            execute([sys.executable, '-I', '-S', '-B',
                     source_root / 'authoring' / ('generate_' + role + '.py'), '--check'])
            raw, private = output / (role + '.o'), output / (role + '-private.o')
            receipt, program = tooling.build_native(source_root / (role + '.hepta'), raw,
                kind='object', byte_exports=('f0',), backend=backend, **options)
            need(receipt['ok'] and not receipt['claims']['fallback_used'], 'Actual new HIA mutation unit failed')
            symbols = inspect_object_symbols(raw.read_bytes(), 'ELF64', 62)
            need('f0' in symbols['defined'] and symbols['undefined'] <=
                 {'abort', 'calloc', 'free', 'memcpy', 'memset', 'memmove'}, 'Unexpected mutation unit import')
            execute(['/usr/bin/objcopy', '--redefine-sym', 'f0=' + anchor,
                     *['--localize-symbol=' + name for name in sorted(symbols['defined'] - {'f0'})], raw, private])
            for label, path in (('raw', raw), ('private', private)):
                execute(['/usr/bin/objcopy', '--dump-section', '.text=' + str(output / (role + '-' + label + '.text')),
                         path, output / (role + '-' + label + '-copy.o')])
            need((output / (role + '-raw.text')).read_bytes() == (output / (role + '-private.text')).read_bytes(),
                 'Private mutation unit binding changed actual instructions')
            report['units'][role] = {'build': receipt, 'functions': len(program['functions']),
                                    'private_rename_text_equal': True, 'anchor': anchor, 'object': identity(private)}
            dependencies.append((private, anchor))
        for role, source_root, anchor, renames in (
            ('checkpoint', CHECKPOINT, 'trnm_generation_native_mutation_v29_checkpoint',
             {'trnm_generation_owned_mutation_v22_checkpoint': 'trnm_generation_native_mutation_v29_checkpoint'}),
            ('mutation', HERE, 'gm29_mutation_new_private', MUTATION_RENAMES),
            ('factory', HERE, 'trnm_generation_native_mutation_v29_new', {})):
            authoring_path = output / (role + '-authoring.json')
            execute([sys.executable, '-I', '-S', '-B', source_root / 'authoring/generate_carrier.py',
                     '--unit', role, '--check', '--receipt', authoring_path])
            authoring = json.loads(authoring_path.read_bytes())
            emitter = output / (role + '-emitter.so')
            receipt, _ = tooling.build_native(source_root / (role + '_emitter.hepta'), emitter,
                kind='shared', byte_exports=('f0',), backend=backend, **options)
            need(receipt['ok'] and not receipt['claims']['fallback_used'], 'Actual mutation carrier emitter failed')
            raw_carrier = output / (role + '-emitted-raw.o')
            carrier = output / (role + '-carrier.o')
            emitted = json.loads(execute([sys.executable, '-I', '-S', '-B', HERE / 'emit_host.py'],
                json.dumps({'image': str(emitter), 'sha256': identity(emitter)['sha256'],
                            'object_bytes': authoring['object_bytes'], 'output': str(raw_carrier)}).encode()))
            reference = output / (role + '-reference.o')
            execute(['/usr/bin/as', '--64', source_root / (role + '_linux_x64.S'), '-o', reference])
            need(emitted['status'] == 'PASS' and emitted['actual_native_emission'] is True
                 and emitted['sealed_memfd'] is True and raw_carrier.read_bytes() == reference.read_bytes()
                 and identity(raw_carrier)['sha256'] == authoring['object_sha256'], 'Actual mutation carrier/reference mismatch')
            if renames:
                rebind(raw_carrier, carrier, renames)
            else:
                shutil.copy2(raw_carrier, carrier)
            report['carriers'][role] = {'authoring': authoring, 'native_build': receipt,
                'native_execution': emitted, 'assembler_reference_linked': False, 'actual_native_carrier_linked': True,
                'emitted_object': identity(raw_carrier), 'linked_object': identity(carrier), 'symbol_renames': renames}
            dependencies.append((carrier, anchor))
        provider_objects = []
        for name, expected in owned['provider_objects'].items():
            source, target = owned_directory / name, output / name
            need(identity(source) == expected, 'Actual shared provider object changed')
            shutil.copy2(source, target)
            provider_objects.append(target)
        need(len(dependencies) == 33 and len(provider_objects) == 3, 'Complete actual mutation object roster differs')
        image = output / 'generation-native-mutation-v29.so'
        execute(['/usr/bin/cc', '-shared',
            '-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none,--no-relax,-Bsymbolic-functions',
            '-Wl,--version-script=' + str(HERE / 'exports.map'),
            *[path for path, _ in dependencies], *provider_objects, '-lm', '-ldl', '-lpthread', '-o', image])
        exports = json.loads((HERE / 'exports.json').read_bytes())
        wanted = set(exports['pq_auth']) | set(exports['composition'])
        actual = {line.split()[-1] for line in execute(['/usr/bin/nm', '-D', '--defined-only', image]).decode().splitlines()
                  if line.strip()}
        need(actual == wanted and len(actual) == 62, 'Actual public mutation/native PQ exports differ')
        permitted = {'trnm_task_provider', 'trnm_task_provider_new', 'trnm_task_provider_reset', 'trnm_task_provider_free'}
        for path, _ in dependencies:
            permitted |= inspect_object_symbols(path.read_bytes(), 'ELF64', 62)['defined']
        readbacks = {}
        for path, anchor in dependencies:
            if path.name == 'v21-carrier.o':
                # The frozen V21 carrier also has three exact PC-relative LEA
                # relocations selecting HIA leaves. Its own complete checker
                # binds those targets as well as every direct call.
                row = check_prepare_carrier(image.read_bytes(), path.read_bytes(), observed=False)
                readbacks[path.name] = {'anchor': anchor, **row}
            else:
                readbacks[path.name] = check_object(image.read_bytes(), path.read_bytes(), anchor, permitted)
        provider_readback = check_linked_provider(image.read_bytes(),
            (output / 'provider-provider.o').read_bytes(), (output / 'provider-witness.o').read_bytes(),
            (output / 'provider-sqlite.o').read_bytes())
        need(bind_sources() == before, 'Actual mutation source interval changed')
        report.update(status='NATIVE_MUTATION_EMITTED_NOT_EXECUTED', image=str(image), image_identity=identity(image),
            public_exports=sorted(actual), native_object_count=33, provider_object_count=3,
            dependency_objects={path.name: identity(path) for path, _ in dependencies},
            provider_objects={path.name: identity(path) for path in provider_objects},
            linked_machine_readback=readbacks, sqlite_direct_targets=provider_readback,
            source_interval_unchanged=True, sources={str(path): identity(path) for path in before},
            same_image_native_pq=True, same_image_fenced_prepare=True, same_image_physical_checkpoint=True,
            same_image_typed_transport=True, same_image_direct_linux_io=True,
            factory_descriptor_bytes=32, host_physical_callback_functions=0,
            original_mutation_program_preserved=True)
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
    args = parser.parse_args()
    image, result = build(args.backend, args.output)
    print(json.dumps({key: result[key] for key in ('status', 'backend', 'image_identity')}, sort_keys=True))
