"""Independently bind fresh commands, complete images and actual typed results."""
import copy
import json
import os
from pathlib import Path
import re
import stat
import sys

from hia.platform.generation_witness_optimized_native_stack_v30.binding import ROOT, identity, need
from hia.platform.generation_witness_optimized_native_stack_v30 import observations, original_build, qualify, error_observations
from hia.platform.generation_witness_optimized_native_stack_v30.build import (
    COMPILER_SHA, KEPT_TYPED, REMOVED_PQ, NATIVE_OBJECTS, text_bytes)
from hia.platform.generation_witness_owned_transport_v25.readback import (
    PROFILE as TYPED_PROFILE, V17_OBJECTS as TYPED_V17_OBJECTS, NATIVE_OBJECTS as TYPED_OBJECTS)
from hia.platform.generation_witness_linux_io_v26 import readback as physical_reader
from hia.tools import toolchain
from hia.platform.generation_witness_optimized_native_stack_v30.contract import AUTH_SOURCE, authority_profile, unit_stem
from hia.platform.generation_witness_optimized_native_stack_v30.authoring.derive_reference import check as check_reference

PROFILE = Path('hia/platform/generation_witness_optimized_native_stack_v30')
LINK_FLAGS = '-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none,--no-relax,-Bsymbolic-functions'
exact = physical_reader.exact


def ordinary(path):
    path = Path(path)
    info = path.lstat()
    need(path.is_absolute() and path.resolve(strict=True) == path
         and stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
         'An ordinary canonical evidence file is required: ' + str(path))
    return identity(path)


def cargo_library(path, target):
    path, target = Path(path), Path(target)
    need(path.is_absolute() and target.is_absolute() and target.resolve(strict=True) == target
         and path.resolve(strict=True) == path and path.is_relative_to(target)
         and stat.S_ISREG(path.lstat().st_mode),
         'An original Cargo library must stay inside its own fresh target')
    return identity(path)


def build_commands(directory, commands):
    need(type(commands) is list and commands, 'Missing actual native build command observations')
    for index, row in enumerate(commands):
        exact({key: row[key] for key in ('cwd', 'returncode', 'timed_out', 'timeout_seconds')},
              {'cwd': str(ROOT), 'returncode': 0, 'timed_out': False, 'timeout_seconds': 60},
              'An actual native build command failed or changed scope')
        need(type(row['argv']) is list and row['argv'] and all(type(value) is str for value in row['argv']),
             'Invalid actual native build arguments')
        label = f'command-{index:03}'
        ordinary(directory / (label + '.stdin.raw'))
        for stream in ('stdout', 'stderr'):
            name = label + '.' + stream + '.raw'
            exact(row[stream], {'path': name, **ordinary(directory / name)},
                  'An actual native build stream changed')
        need(not any('__wrap' in value or '--wrap=' in value for value in row['argv']),
             'The production image contains an injected wrapper')


def typed_dependency(directory, backend, expected):
    from hia.platform.generation_witness_constructor_v17.link_readback import check_object
    from hia.platform.generation_sqlite_owner_v2.link_readback import Image
    exact(ordinary(directory / 'build.json'), expected['receipt'], 'The actual build receipt changed')
    build = observations.read_json(directory / 'build.json')
    required = {'schema': 'trnm.generation-witness-owned-transport-build.v25',
        'status': 'NATIVE_TYPED_OWNED_EMITTED_NOT_EXECUTED', 'backend': backend,
        'native_object_count': 12, 'source_interval_unchanged': True,
        'runtime_c_carrier': False, 'host_crypto_callback': False,
        'owned_transport_execution_qualified': False, 'actual_socket_outcomes_qualified': False,
        'v24_signing_cache_integrated': False, 'deadline_performance_closed': False,
        'whole_chain_native': False, 'production_activation': False,
        'physical_results_classified_in_hia': True, 'terminal_priority_in_hia': True,
        'same_image_frozen_native_pq': True, 'same_image_frozen_request_authentication': True}
    exact({key: build[key] for key in required}, required, 'The native build scope differs')
    image = directory / 'witness-owned-transport-v25.so'
    exact(build['image'], str(image), 'The actual image path differs')
    exact(ordinary(image), expected['image'], 'The executed native image changed')
    exact(build['image_identity'], expected['image'], 'The build image identity differs')
    exact(sorted(build['dependency_objects']), sorted(TYPED_OBJECTS), 'The full native object roster differs')
    exact(sorted(build['linked_machine_readback']), sorted(TYPED_OBJECTS), 'The linked text roster is incomplete')
    permitted = set()
    for name in TYPED_OBJECTS:
        path = directory / name
        exact(ordinary(path), build['dependency_objects'][name], 'An actual native object changed: ' + name)
        for symbols in Image(path.read_bytes(), 1).tables.values():
            permitted.update(symbol for symbol, info, section, address, size in symbols if section)
    raw_image = image.read_bytes()
    for name in TYPED_OBJECTS:
        row = build['linked_machine_readback'][name]
        exact(check_object(raw_image, (directory / name).read_bytes(), row['anchor'], permitted), row,
              'The complete actual text or relocation differs: ' + name)
    exports = observations.read_json(ROOT / TYPED_PROFILE / 'exports.json')
    wanted = sorted(set(exports['pq_auth']) | set(exports['owned_transport']))
    need(len(wanted) == 63 and not any(value.startswith('trnm_test') for value in wanted),
         'The public owned transport export roster differs')
    exact(build['public_exports'], wanted, 'The actual public native export roster changed')
    build_commands(directory, build['commands'])
    links = [row['argv'] for row in build['commands'] if '-shared' in row['argv']]
    exact(links, [['/usr/bin/cc', '-shared', LINK_FLAGS,
        '-Wl,--version-script=' + str(ROOT / TYPED_PROFILE / 'exports.map'),
        *(str(directory / name) for name in TYPED_OBJECTS), '-o', str(image)]],
        'The actual unwrapped production link differs')
    names = [index for index, row in enumerate(build['commands'])
             if row['argv'] == ['/usr/bin/nm', '-D', '--defined-only', str(image)]]
    need(len(names) == 1, 'Missing actual image symbol observation')
    text = (directory / f'command-{names[0]:03}.stdout.raw').read_text()
    exact(sorted(line.split()[-1] for line in text.splitlines() if line.strip()), wanted,
          'The actual linked public symbols differ')
    carrier = build['carrier']
    need(carrier['actual_native_carrier_linked'] is True and carrier['assembler_reference_linked'] is False
         and carrier['execution']['status'] == 'PASS' and carrier['execution']['actual_native_emission'] is True
         and carrier['execution']['sealed_memfd'] is True and carrier['build']['ok'] is True
         and carrier['build']['claims']['fallback_used'] is False,
         'The actual HIA-emitted calling layer evidence is missing')
    need((directory / 'carrier.o').read_bytes() == (directory / 'carrier-reference.o').read_bytes(),
         'The actual HIA carrier differs from its independent assembler reference')
    exact(ordinary(directory / 'carrier.o')['sha256'], carrier['authoring']['object_sha256'],
          'The actual HIA carrier differs from its authoring bytes')
    dependency = directory / 'native-v17-dependency'
    exact(ordinary(dependency / 'build.json'), build['dependency_build'],
          'The actual frozen predecessor build receipt changed')
    previous = observations.read_json(dependency / 'build.json')
    need(previous['status'] == 'NATIVE_COMPOSITION_EMITTED_NOT_EXECUTED'
         and previous['source_interval_unchanged'] is True and previous['fresh_native_dependencies'] is True
         and previous['native_pq_dependency_backend'] == 'selfhost'
         and previous['native_pq_calls_bound_to_same_image'] is True,
         'The frozen same-image native dependency build changed')
    for name in TYPED_V17_OBJECTS:
        exact(ordinary(dependency / name), previous['dependency_objects'][name], 'An actual predecessor object changed')
        exact(ordinary(dependency / name), ordinary(directory / ('v17-' + name)),
              'The linked predecessor differs from its freshly built object')
    for role in ('physical', 'terminal'):
        row = build['units'][role]
        receipt = row['receipt']
        need(receipt['ok'] is True and receipt['claims']['fallback_used'] is False
             and row['private_rename_text_equal'] is True, 'A native typed decision was substituted')
        exact(receipt['chain_migration']['backend'], backend, 'The decision used another backend')
        exact(ordinary(directory / (role + '-private.o')), row['private'], 'A private native decision object changed')
        need((directory / (role + '-raw.text')).read_bytes() == (directory / (role + '-private.text')).read_bytes(),
             'Private symbol binding changed native instructions')
    return build



def native_receipt(source, artifact, receipt, backend, kind):
    """Recompute the source/Core/wire contract without invoking a compiler."""
    checked, composed, _, pin, captured = toolchain.checked_source(source)
    program = checked.as_dict()
    for path, raw in captured:
        exact(ordinary(path), observations.raw_identity(raw), 'Native source changed during admission')
    migration = {
        'toolchain_repository': pin['repository'], 'toolchain_revision': pin['revision'],
        'source_sha256': observations.raw_identity(captured[0][1])['sha256'],
        'composed_source_sha256': observations.raw_identity(composed)['sha256'],
        'core_sha256': checked.sha256,
        'inputs': [{'path': p.relative_to(ROOT / 'hia').as_posix(),
                    'sha256': observations.raw_identity(raw)['sha256']} for p, raw in captured],
        'backend': backend, 'hosted_build_driver': True, 'whole_chain_native': False}
    exact(receipt['chain_migration'], migration, 'Actual native source/Core provenance differs')
    exact({'bytes': receipt['artifact_bytes'], 'sha256': receipt['artifact_sha256']},
          ordinary(artifact), 'Native artifact receipt differs from actual bytes')
    exact(receipt['output'], str(artifact), 'Actual native artifact location differs')
    exact(receipt['kind'], kind, 'Actual native artifact kind differs')
    exact(receipt['status'], 'native_emitted_not_executed', 'Native emission scope differs')
    from hepta.hia_program_native import WIDTHS
    scalar_types = set(WIDTHS) | {'bool'}
    direct_exports = {'f0'} | {fn['name'] for fn in program['functions']
        if fn['name'] in checked.scalar_entrypoints
        and all(p['type'] in scalar_types for p in fn['params'])
        and len(fn['returns']) <= 1
        and all(t in scalar_types | {'unit'} for t in fn['returns'])}
    expected_exports = ['f0'] if backend == 'selfhost' else sorted(direct_exports)
    exact(receipt['exports'], expected_exports, 'Admitted borrowed/scalar native entry roster differs')
    need(receipt['ok'] is True, 'Actual native compiler did not succeed')
    for flag, value in {'direct_machine_code': True, 'fallback_used': False,
                        'external_linker_used': kind == 'shared'}.items():
        need(receipt['claims'][flag] is value, 'Actual native compiler flag differs: ' + flag)
    first = program['functions'][0]
    exact([first['name'], [p['type'] for p in first['params']], first['returns']],
          ['f0', ['readbuf', 'mutbuf', 'mutbuf'], ['u32']], 'Borrowed native source entry differs')
    need('exports' not in program, 'Borrowed source unexpectedly defines scalar exports')
    compiler = Path(os.environ['HIA_NATIVE_COMPILER']).resolve(strict=True)
    exact(ordinary(compiler), {'bytes': 673903, 'sha256': COMPILER_SHA},
          'Pinned compiler bytes differ')
    exact(os.environ.get('HIA_NATIVE_COMPILER_SHA256'), COMPILER_SHA, 'Configured compiler pin differs')
    raw = artifact.read_bytes()
    from hepta.elf_shared_abi import inspect_owned_shared_elf
    from hepta.hia_program_native import _inspect_object
    inventory = (inspect_owned_shared_elf(raw, tuple(expected_exports)) if kind == 'shared'
                 else _inspect_object(raw, tuple(expected_exports)))
    if backend == 'selfhost':
        wire_program = copy.deepcopy(program)
        wire_program['module'] = 'selfhost_elf'
        from hepta.hia_agent_assembly import render_assembly
        wire = render_assembly(wire_program).encode()
        exact(receipt['schema'], 'trnm.hia.selfhost-build.v1', 'Selfhost receipt schema differs')
        exact(receipt['compiler_sha256'], COMPILER_SHA, 'Selfhost compiler provenance differs')
        exact(receipt['compiler_wire_sha256'], observations.raw_identity(wire)['sha256'],
              'Selfhost exact compiler input differs')
        exact(receipt['borrowed_entry_profile'], 'legacy-f0-private-buffers',
              'Selfhost borrowed entry profile differs')
        exact(receipt['output_profile_selection'], 'selfhost_elf', 'Selfhost output profile differs')
        for flag, value in {'self_hosted': True, 'python_emitter_used': False,
                            'whole_native_delivery_qualified': False}.items():
            need(receipt['claims'][flag] is value, 'Selfhost scope differs: ' + flag)
    else:
        exact(receipt['schema'], 'hepta.hia.program.direct-native.v1', 'Direct receipt schema differs')
        exact(receipt['target'], 'x86_64-unknown-linux-gnu', 'Direct target differs')
        exact(receipt['profile'], 'hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1',
              'Direct borrowed profile differs')
        exact(receipt['flags'], physical_reader.LINK_FLAGS if kind == 'shared' else [],
              'Direct linker flags differ')
        exact(receipt['foreign_buffer_exports'], [['f0', 1048576]], 'Direct borrowed extent differs')
        exact(receipt['binary_inventory'], inventory, 'Direct binary inventory differs')
        exact(receipt['core_sha256'], checked.sha256, 'Direct admitted Core differs')
        exact(receipt['input_sha256'], checked.sha256, 'Direct input Core differs')
        for flag, value in {'self_hosted': False, 'c_codegen_used': False, 'rust_codegen_used': False,
            'llvm_codegen_used': False, 'llvm_ir_used': False, 'assembler_used': False,
            'source_ast_required': False, 'foreign_buffer_entrypoints_exposed': True,
            'standalone_core_reverified': True, 'native_execution_qualified': False}.items():
            need(receipt['claims'][flag] is value, 'Direct scope differs: ' + flag)
    if kind == 'object':
        exact(receipt['object_sha256'], ordinary(artifact)['sha256'], 'Actual object identity differs')
    return program


def cached_owner(directory, backend, expected):
    from hia.platform.pq_sign_matrix_cache_v24.authoring import derive_owned
    exact(ordinary(directory / 'build.json'), expected, 'Cached owner build receipt changed')
    built = observations.read_json(directory / 'build.json')
    required = {'schema': 'trnm.pq-sign-matrix-cache-owned-build.v24', 'status': 'CARRIER_EMITTED_ONLY',
        'backend': backend, 'source_interval_unchanged': True, 'actual_hia_emitter_executed': True,
        'resource_lifecycle_executed': False, 'full_authentication_qualified': False,
        'whole_chain_native': False, 'runtime_c_carrier': False, 'runtime_host_business_proxy': False,
        'full_elf_matches_reviewed_derivation': True}
    exact({key: built[key] for key in required}, required, 'Cached owner emission scope differs')
    cache = ROOT / 'hia/platform/pq_sign_matrix_cache_v24'
    selected = [ROOT / p for p in (
        'scripts/project-preflight.sh', 'hia/components.json', 'hia/toolchain.lock.json',
        'hia/qualification/compiler-binding.json', 'hia/tools/toolchain.py', 'hia/tools/ml_dsa_original.py',
        'hia/platform/pq_auth/qualification/contract.py', 'hia/platform/pq_auth/emit_owned.py',
        'hia/platform/pq_auth/owned_exports.json')]
    selected += [cache / p for p in (
        'owned_build.py', 'owned_emitter.hepta', 'owned-source-inputs.json', 'authoring/derive_owned.py')]
    selected += [derive_owned.FROZEN]
    _, composed, _, _, admitted = toolchain.checked_source(cache / 'owned_emitter.hepta')
    selected += [path for path, _ in admitted]
    sources = {path.relative_to(ROOT).as_posix(): ordinary(path) for path in selected}
    exact(built['source_before'], sources, 'Complete cached emitter input roster differs')
    exact(built['source_after'], sources, 'Cached emitter input interval differs')
    for name, identity_row in sources.items():
        exact(ordinary(directory / 'inputs' / name), identity_row, 'Retained cached source differs')
    exact((directory / 'owned-emitter.composed.hepta').read_bytes(), composed,
          'Retained cached composed source differs')
    source, expected_object = derive_owned.derive(derive_owned.FROZEN.read_bytes())
    exact((cache / 'owned_emitter.hepta').read_bytes(), source, 'Cached HIA emitter derivation differs')
    exact(observations.read_json(cache / 'owned-source-inputs.json'),
          derive_owned.source_report(derive_owned.FROZEN.read_bytes(), source, expected_object),
          'Cached source derivation record differs')
    obj = directory / 'owned.o'
    exact(obj.read_bytes(), expected_object, 'Complete emitted owner ELF differs from reviewed derivation')
    exact(ordinary(obj), built['emitted_object'], 'Actual emitted cached owner differs')
    emitter = directory / 'owned-emitter.so'
    exact(ordinary(emitter), built['emitter_image'], 'Actual cached emitter image differs')
    program = native_receipt(cache / 'owned_emitter.hepta', emitter, built['emitter_build'], backend, 'shared')
    exact(built['emitter_functions'], len(program['functions']), 'Cached emitter function roster differs')
    from hepta.object_symbols import inspect_object_symbols
    symbols = inspect_object_symbols(obj.read_bytes(), 'ELF64', 62)
    wanted = observations.read_json(ROOT / 'hia/platform/pq_auth/owned_exports.json')['exports']
    imports = ['calloc', 'free', 'memcpy', 'trnm_pq_auth_private',
               'trnm_pq_profile_private', 'trnm_pq_verify_private']
    exact(sorted(symbols['defined']), sorted(wanted), 'Actual cached owner public ABI differs')
    exact(sorted(symbols['undefined']), imports, 'Actual cached owner imports differ')
    exact(built['exports'], sorted(wanted), 'Cached owner recorded exports differ')
    exact(built['imports'], imports, 'Cached owner recorded imports differ')
    commands = built['commands']
    build_commands(directory, commands)
    exact([row['argv'] for row in commands], [
        ['bash', str(ROOT / 'scripts/project-preflight.sh')],
        [sys.executable, '-I', '-S', '-B', str(ROOT / 'hia/platform/pq_auth/emit_owned.py')],
        ['/usr/bin/objdump', '-dr', str(obj)]], 'Actual cached owner command roster differs')
    for index, row in enumerate(commands):
        raw = (directory / f'command-{index:03}.stdin.raw').read_bytes()
        exact(observations.raw_identity(raw), row['stdin'], 'Cached command stdin identity differs')
        if index != 1:
            exact(raw, b'', 'Unexpected cached owner command stdin')
    exact(json.loads((directory / 'command-001.stdin.raw').read_bytes()),
          {'image': str(emitter), 'sha256': ordinary(emitter)['sha256'], 'output': str(obj)},
          'Actual cached emitter input differs')
    emitted = json.loads((directory / 'command-001.stdout.raw').read_bytes())
    exact(emitted, {'status': 'PASS', 'image_sha256': ordinary(emitter)['sha256'],
          'object_bytes': len(expected_object), 'object_sha256': ordinary(obj)['sha256'],
          'host_compiler_modules_loaded': []}, 'Actual cached emitter output differs')
    exact((directory / 'command-001.stderr.raw').read_bytes(), b'', 'Cached emitter stderr differs')
    return built

def physical_dependency(directory, backend, expected):
    from hia.platform.generation_witness_constructor_v17.link_readback import check_object
    HERE = ROOT / 'hia/platform/generation_witness_linux_io_v26'
    PROFILE, EMITTER, EXPORTS = physical_reader.PROFILE, physical_reader.EMITTER, physical_reader.EXPORTS
    ordinary_bytes, digest = physical_reader.ordinary_bytes, physical_reader.digest
    load_json, relative_file, bound = physical_reader.load_json, physical_reader.relative_file, physical_reader.bound
    emitter_readback = physical_reader.emitter_readback
    exact(ordinary(directory / 'build.json'), expected, 'Physical dependency build receipt changed')
    built = observations.read_json(directory / 'build.json')
    expected_sources = physical_reader.sources()
    migration, wire_sha, functions = physical_reader.native_source_admission(expected_sources)
    row = {'image_identity': built['image_identity']}
    exact(built['schema'], 'trnm.witness-linux-io-build.v26', 'Build schema differs')
    exact(built['backend'], backend, 'Build backend differs')
    exact(built['sources'], expected_sources, 'Build source interval differs')
    need(built['status'] == 'NATIVE_PHYSICAL_IO_EMITTED_NOT_EXECUTED'
         and built['source_interval_unchanged'] is True and built['direct_linux_syscalls'] is True,
         'Native physical build completion differs')
    for field in ('assembler_reference_linked', 'runtime_c_carrier', 'host_physical_callback',
                  'actual_socket_execution_qualified', 'owned_authentication_qualified',
                  'whole_chain_native', 'production_activation'):
        need(built[field] is False, 'Build scope differs: ' + field)
    emitter_identity, recorded_image = emitter_readback(
        directory, built, backend, migration, wire_sha, functions)
    image = ordinary_bytes(directory / 'witness-linux-io-v26.so')
    obj = ordinary_bytes(directory / 'io-emitted.o')
    reference = ordinary_bytes(directory / 'io-assembler-reference.o')
    exact(digest(image), built['image_identity'], 'Actual linked image identity differs')
    exact(digest(image), row['image_identity'], 'Qualified image identity differs')
    exact(digest(obj), built['emitted_object'], 'Actual emitted object identity differs')
    exact(digest(reference), built['assembler_reference'], 'Actual reference object identity differs')
    need(obj == reference, 'Actual emitted object differs from independent assembler reference')
    exact(built['public_exports'], sorted(EXPORTS), 'Physical export roster differs')
    exact(built['undefined_symbols'], [], 'Physical imports differ')
    exact(built['runtime_needed_libraries'], [], 'Physical runtime dependencies differ')
    linked = check_object(image, obj, 'trnm_witness_linux_io_v26_new', EXPORTS)
    exact(linked, built['linked_machine_readback'], 'Full linked machine readback differs')
    commands = built['commands']
    exact(len(commands), 7, 'Complete build command roster differs')
    streams = []
    for index, command in enumerate(commands):
        need(command['returncode'] == 0 and command['timed_out'] is False, 'Build command failed')
        exact(command['cwd'], str(ROOT), 'Build command producer differs')
        stem = 'command-' + str(index).zfill(3)
        for name in ('stdout', 'stderr'):
            exact(command[name]['path'], stem + '.' + name + '.raw',
                  'Build command stream roster differs')
        streams.append((bound(directory, command['stdout']), bound(directory, command['stderr'])))
        if index != 2:
            exact(relative_file(directory, stem + '.stdin.raw'), b'', 'Unexpected build command stdin')
    exact(commands[2]['argv'], [sys.executable, '-I', '-S', '-B', str(HERE / 'emit_host.py')],
          'Actual native emitter command differs')
    emission_input = load_json(relative_file(directory, 'command-002.stdin.raw'))
    exact(emission_input, {
        'image': str(recorded_image.with_name('io-emitter.so')),
        'sha256': emitter_identity['sha256'], 'object_bytes': len(obj),
        'output': str(recorded_image.with_name('io-emitted.o')),
    }, 'Actual native emission stdin differs')
    emission = load_json(streams[2][0])
    exact(emission, built['native_emission'], 'Native emission raw receipt differs')
    exact(emission, {
        'status': 'PASS', 'object_bytes': len(obj), 'object_sha256': digest(obj)['sha256'],
        'host_compiler_modules_loaded': [], 'input_and_output_guards': True,
        'actual_native_emission': True, 'sealed_memfd': True,
    }, 'Actual native emission observation differs')
    need(not streams[2][1], 'Native emitter stderr differs')
    authored = load_json(ordinary_bytes(directory / 'authoring.json'))
    exact(authored, built['authoring'], 'Retained authoring receipt differs')
    exact(authored, load_json(streams[1][0]), 'Raw authoring receipt differs')
    exact(authored, {
        'schema': 'trnm.witness-linux-io-authoring.v26',
        'object_bytes': len(obj), 'object_sha256': digest(obj)['sha256'],
        'assembly_sha256': expected_sources[PROFILE + 'unix_linux_x64.S']['sha256'],
        'source_bytes': expected_sources[EMITTER]['bytes'],
        'source_sha256': expected_sources[EMITTER]['sha256'], 'functions': functions,
        'runtime_c_carrier': False, 'assembler_reference_linked': False,
        'native_emitter_required': True,
    }, 'Authoring source/object identity differs')

    exact([command['argv'] for command in commands], [
        ['bash', str(ROOT / 'scripts/project-preflight.sh'), '--dev'],
        [sys.executable, '-I', '-S', '-B', str(HERE / 'authoring/generate.py'),
         '--check', '--receipt', str(directory / 'authoring.json')],
        [sys.executable, '-I', '-S', '-B', str(HERE / 'emit_host.py')],
        ['/usr/bin/as', '--64', str(HERE / 'unix_linux_x64.S'), '-o', str(directory / 'io-assembler-reference.o')],
        ['/usr/bin/ld', '-shared', '--build-id=none', '-z', 'defs', '-z', 'relro', '-z', 'now',
         '-z', 'noexecstack', '--no-relax', '--version-script=' + str(HERE / 'exports.map'),
         str(directory / 'io-emitted.o'), '-o', str(directory / 'witness-linux-io-v26.so')],
        ['/usr/bin/nm', '-D', '--defined-only', str(directory / 'witness-linux-io-v26.so')],
        ['/usr/bin/readelf', '-d', '-W', str(directory / 'witness-linux-io-v26.so')]],
        'Complete actual native physical command roster differs')
    exact(sorted(line.split()[-1] for line in streams[5][0].decode().splitlines() if line.strip()),
          sorted(EXPORTS), 'Raw physical exported symbols differ')
    need(b'(NEEDED)' not in streams[6][0], 'Physical image imports a runtime library')
    from hepta.object_symbols import inspect_object_symbols
    symbols = inspect_object_symbols(obj, 'ELF64', 62)
    exact(sorted(symbols['defined']), sorted(EXPORTS), 'Actual physical object export roster differs')
    exact(sorted(symbols['undefined']), [], 'Actual physical object has imports')
    return built


def native_build(gate, backend, expected):
    toolchain.pinned_toolchain()
    from hia.platform.generation_witness_constructor_v17.link_readback import check_object
    from hepta.object_symbols import inspect_object_symbols
    directory = gate / (backend + '-build')
    exact(ordinary(directory / 'build.json'), expected['receipt'], 'The actual composite receipt changed')
    built = observations.read_json(directory / 'build.json')
    required = {'schema': 'trnm.generation-witness-optimized-native-stack-build.v30',
        'status': 'OPTIMIZED_NATIVE_STACK_EMITTED_NOT_EXECUTED', 'backend': backend,
        'native_object_count': 13, 'source_interval_unchanged': True,
        'runtime_c_carrier': False, 'host_crypto_callback': False, 'host_physical_callback': False,
        'owned_transport_execution_qualified': False, 'actual_socket_outcomes_qualified': False,
        'deadline_performance_closed': False, 'whole_chain_native': False, 'production_activation': False,
        'v24_owned_cache_carrier_integrated': True, 'v28_optimized_auth_integrated': True,
        'direct_linux_physical_integrated': True,
        'physical_results_classified_in_hia': True, 'terminal_priority_in_hia': True,
        'same_image_v28_native_pq': True, 'same_image_frozen_request_authentication': True}
    exact({key: built[key] for key in required}, required, 'Native composition scope differs')
    exact(built['excluded_frozen_pq_objects'], list(REMOVED_PQ), 'Frozen PQ replacement roster differs')
    sources = {str(path): observations.raw_identity(raw) for path, raw in qualify.bind_sources().items()}
    exact(built['sources'], sources, 'Complete composite source roster differs')
    image = directory / 'witness-optimized-native-stack-v30.so'
    exact(built['image'], str(image), 'Composite image path differs')
    exact(ordinary(image), expected['image'], 'Executed native composite image changed')
    exact(built['image_identity'], expected['image'], 'Composite image identity differs')
    exact(expected['native_object_count'], 13, 'Qualified native object census differs')
    exact(sorted(built['dependency_objects']), sorted(NATIVE_OBJECTS), 'Thirteen-object roster differs')
    exact(sorted(built['linked_machine_readback']), sorted(NATIVE_OBJECTS), 'Full-text roster differs')
    permitted = set()
    for name in NATIVE_OBJECTS:
        path = directory / name
        exact(ordinary(path), built['dependency_objects'][name], 'Actual native object changed: ' + name)
        permitted.update(inspect_object_symbols(path.read_bytes(), 'ELF64', 62)['defined'])
    for name in NATIVE_OBJECTS:
        row = built['linked_machine_readback'][name]
        exact(check_object(image.read_bytes(), (directory / name).read_bytes(), row['anchor'], permitted),
              row, 'Complete composite instructions or relocations differ: ' + name)
    exports = observations.read_json(ROOT / PROFILE / 'exports.json')
    wanted = sorted(set(exports['pq_auth']) | set(exports['owned_transport']) | set(exports['linux_io']))
    need(len(wanted) == 68 and not any('trnm_test' in name for name in wanted),
         'Composite public export roster differs')
    exact(built['public_exports'], wanted, 'Composite recorded exports differ')
    build_commands(directory, built['commands'])
    typed = directory / 'native-v25-dependency'
    previous = observations.read_json(typed / 'build.json')
    previous = typed_dependency(typed, backend, {'receipt': built['typed_dependency_build'],
                                                'image': previous['image_identity']})
    for name in KEPT_TYPED:
        target = 'typed-' + name
        exact(ordinary(typed / name), ordinary(directory / target), 'Typed native object substitution')
        exact(built['linked_machine_readback'][target]['anchor'],
              previous['linked_machine_readback'][name]['anchor'], 'Typed link anchor differs')
    owner_dir = directory / 'native-v24-owner'
    owner = cached_owner(owner_dir, backend, built['cached_owner_build'])
    exact(owner['emitted_object'], ordinary(directory / 'cached-owned.o'), 'Cached owner copy differs')
    exact(built['linked_machine_readback']['cached-owned.o']['anchor'],
          'trnm_pq_seed_copy', 'Cached owner link anchor differs')
    expected_commands = [
        ['bash', str(ROOT / 'scripts/project-preflight.sh')],
        [sys.executable, '-I', '-S', '-B',
         str(ROOT / 'hia/platform/pq_sign_matrix_cache_v24/authoring/derive_cache.py'), '--check'],
        [sys.executable, '-I', '-S', '-B',
         str(ROOT / 'hia/platform/pq_sign_optimized_v28/authoring/derive.py'), '--check']]
    exact(sorted(built['pq_units']), ['auth', 'profile', 'verify'], 'Cached core roster differs')
    for role, source, anchor in (
        ('auth', ROOT / AUTH_SOURCE, 'trnm_pq_auth_private'),
        ('verify', ROOT / 'hia/src/crypto/pq_auth_verify.hepta', 'trnm_pq_verify_private'),
        ('profile', ROOT / 'hia/src/crypto/pq_profile_auth.hepta', 'trnm_pq_profile_private')):
        raw, private = directory / (unit_stem(role) + '.o'), directory / (unit_stem(role) + '-private.o')
        unit = built['pq_units'][role]
        exact(unit['source'], source.relative_to(ROOT).as_posix(), 'Actual cached core source differs')
        exact(ordinary(raw), unit['raw_object'], 'Actual raw cached core differs')
        exact(ordinary(private), unit['private_object'], 'Actual private cached core differs')
        exact(unit['anchor'], anchor, 'Cached private symbol differs')
        need(unit['private_rename_text_equal'] is True, 'Private cached core lacks instruction binding')
        program = native_receipt(source, raw, unit['receipt'], backend, 'object')
        exact(unit['functions'], len(program['functions']), 'PQ function census differs')
        exact(unit['blocks'], sum(len(fn['blocks']) for fn in program['functions']), 'PQ block census differs')
        exact(unit['max_blocks_per_function'], max(len(fn['blocks']) for fn in program['functions']),
              'PQ per-function block census differs')
        if role == 'auth':
            exact(built['authority_profile'], authority_profile(program), 'Explicit optimized authority differs')
        exact(unit['ops'], sum(len(b['ops']) for f in program['functions'] for b in f['blocks']),
              'Cached instruction census differs')
        symbols = inspect_object_symbols(raw.read_bytes(), 'ELF64', 62)
        rebound = inspect_object_symbols(private.read_bytes(), 'ELF64', 62)
        need('f0' in symbols['defined'] and rebound == {**symbols, 'defined': frozenset({anchor})},
             'Cached symbol binding or imports differ')
        exact(text_bytes(raw), text_bytes(private), 'Private cached binding changed instructions')
        exact(built['linked_machine_readback'][private.name]['anchor'], anchor, 'Cached link anchor differs')
        expected_commands.append(['/usr/bin/objcopy', '--redefine-sym', 'f0=' + anchor,
            *['--localize-symbol=' + name for name in sorted(symbols['defined'] - {'f0'})], str(raw), str(private)])
    exact([built['pq_units']['auth']['functions'], built['pq_units']['auth']['ops']],
          [127, 7596], 'Complete optimized authentication Core differs')
    physical = physical_dependency(directory / 'native-v26-dependency' / backend, backend,
                                   built['physical_dependency_build'])
    exact(ordinary(directory / 'linux-io.o'), physical['emitted_object'], 'Physical object copy differs')
    exact(built['linked_machine_readback']['linux-io.o']['anchor'],
          'trnm_witness_linux_io_v26_new', 'Physical link anchor differs')
    expected_commands += [
        ['/usr/bin/cc', '-shared', LINK_FLAGS, '-Wl,--version-script=' + str(ROOT / PROFILE / 'exports.map'),
         *(str(directory / name) for name in NATIVE_OBJECTS), '-o', str(image)],
        ['/usr/bin/nm', '-D', '--defined-only', str(image)]]
    exact([row['argv'] for row in built['commands']], expected_commands,
          'Actual composite command roster or native link differs')
    for index in range(len(expected_commands)):
        exact((directory / f'command-{index:03}.stdin.raw').read_bytes(), b'',
              'Unexpected composite build stdin')
    exact(sorted(line.split()[-1] for line in
          (directory / ('command-' + str(len(expected_commands) - 1).zfill(3) + '.stdout.raw')).read_text().splitlines() if line.strip()),
          wanted, 'Actual composite exported symbols differ')
    return built


def gate_commands(gate, commands):
    need(type(commands) is list and len(commands) == 15, 'The actual complete command census differs')
    for index, row in enumerate(commands):
        exact({key: row[key] for key in ('cwd', 'returncode', 'timed_out')},
              {'cwd': str(ROOT), 'returncode': 0, 'timed_out': False},
              'An actual isolated command did not finish normally')
        exact(observations.read_json(gate / 'commands' / f'{index:03}.json'), row,
              'The retained actual command record differs')
        for stream in ('stdout', 'stderr'):
            name = f'commands/{index:03}.{stream}.raw'
            exact(row[stream], {'path': name, **ordinary(gate / name)}, 'The actual command stream changed')
    exact(commands[0]['argv'], ['bash', str(ROOT / 'scripts/project-preflight.sh')],
          'The original project preflight is missing')
    return commands


def original_reference(gate, observed, commands, original_root, reference_source=original_build.REFERENCE):
    reference = observed['original_build']
    for flag in ('fresh_locked_offline_original_build', 'candidate_and_original_run_in_separate_processes',
                 'original_process_receives_no_candidate_image_or_observation'):
        need(reference[flag] is True, 'The actual independent original build evidence is incomplete')
    need(reference['original_implementation_modified'] is False, 'The original implementation changed')
    exact(reference['source'], observed['original_source'], 'The actual original compile tree differs')
    exact(sorted(reference['libraries']), sorted(original_build.LIBRARIES), 'The original library roster changed')
    target, observer = gate / 'original-cargo-target', gate / 'original-node-typed-reference'
    exact(ordinary(observer), reference['observer'], 'The actual original observer executable changed')
    exact(ordinary(reference_source), reference['observer_source'], 'The actual observer source changed')
    versions = {}
    for role, suffix in (('rustc', ['--version', '--verbose']), ('cargo', ['--version'])):
        found = [row for row in commands if row['argv'][1:] == suffix]
        need(len(found) == 1, 'Missing actual pinned compiler version output')
        row = found[0]
        exact(identity(Path(row['argv'][0])), reference[role], 'The selected original compiler changed')
        version = (gate / row['stdout']['path']).read_text()
        exact(version, reference[role + '_version'], 'The recorded original compiler version changed')
        need(version.split()[1] == '1.95.0', 'The original compiler version differs')
        versions[role] = row['argv'][0]
    found = [row for row in commands if len(row['argv']) > 1 and row['argv'][1] == 'build']
    need(len(found) == 1, 'Missing actual fresh original Node Cargo compilation')
    cargo = found[0]
    exact(cargo['argv'], [versions['cargo'], 'build', '--locked', '--offline', '--manifest-path',
          str(original_root / 'trillionnium/Cargo.toml'), '--target-dir', str(target),
          '--lib', '-p', 'trnm-pon-node', '--message-format=json'], 'The actual original Cargo command differs')
    events = [json.loads(line) for line in (gate / cargo['stdout']['path']).read_bytes().splitlines()]
    need(events[-1].get('reason') == 'build-finished' and events[-1].get('success') is True,
         'The actual original Cargo event stream did not finish')
    compile_argv = [versions['rustc'], '--edition=2024', '-Dwarnings', '-C', 'debuginfo=0',
                    '-L', 'dependency=' + str(target / 'debug/deps')]
    for name in original_build.LIBRARIES:
        rows = [row for row in events if row.get('reason') == 'compiler-artifact'
                and row['target']['name'] == name and row['target']['kind'] == ['lib'] and not row['profile']['test']]
        need(len(rows) == 1 and rows[0]['fresh'] is False,
             'An original library was reused instead of being built fresh: ' + name)
        paths = [Path(path) for path in rows[0]['filenames'] if path.endswith('.rlib')]
        need(len(paths) == 1, 'An actual original library is ambiguous')
        exact(cargo_library(paths[0], target), reference['libraries'][name], 'An actual original library changed')
        if name == 'trnm_pon_node':
            exact(rows[0]['target']['src_path'], str(original_root / 'trillionnium/crates/trnm-pon-node/src/lib.rs'),
                  'The genuine original Node source was replaced')
            exact(rows[0]['features'], ['default'], 'The genuine original Node features changed')
        compile_argv += ['--extern', name + '=' + str(paths[0])]
    native_paths = sorted({path for row in events if row.get('reason') == 'build-script-executed'
                           for path in row['linked_paths']})
    for path in native_paths:
        need(path.startswith('native=') and Path(path[7:]).resolve(strict=True).is_relative_to(target),
             'An original native search path escaped the fresh target')
        compile_argv += ['-L', path]
    compile_argv += [str(reference_source), '-o', str(observer)]
    compiled = [row for row in commands if '--edition=2024' in row['argv']]
    need(len(compiled) == 1, 'Missing actual independent observer compiler invocation')
    exact(compiled[0]['argv'], compile_argv, 'The actual independent observer compiler command differs')
    for name, expected in reference['native_libraries'].items():
        exact(ordinary(target / name), expected, 'An actual original native library changed')
    return observer


def validate(gate, observed, original_root):
    gate, original_root = Path(gate), Path(original_root)
    expected_keys = {'schema', 'status', 'source_root', 'scope', 'native', 'builds', 'original_build',
        'unit_tests', 'sources', 'original_source', 'original', 'census', 'common_input_identity',
        'errors', 'error_census', 'authority_profile',
        'commands', *qualify.TRUE_FLAGS, *qualify.FALSE_FLAGS}
    exact(sorted(observed), sorted(expected_keys), 'The complete typed transport qualification fields differ')
    exact(observed['schema'], 'trnm.generation-witness-optimized-native-stack-qualification.v30', 'Wrong qualification schema')
    exact(observed['status'], 'NATIVE_LINUX_OPTIMIZED_UNIX_NORMAL_AND_ERRORS_PASS', 'The complete ordinary typed transport domain did not pass')
    exact(observed['scope'], 'ordinary-and-fixed-errors-native-linux-v28-optimized-current-and-cas', 'The qualified scope changed')
    exact(observed['source_root'], str(ROOT), 'The actual source root differs')
    exact(observed['authority_profile'], authority_profile(), 'The top-level optimized authority differs')
    check_reference()
    for flag in qualify.TRUE_FLAGS:
        need(observed[flag] is True, 'A required actual observation is missing: ' + flag)
    for flag in qualify.FALSE_FLAGS:
        need(observed[flag] is False, 'The ordinary observation overstates its scope: ' + flag)
    sources = {str(path): observations.raw_identity(raw) for path, raw in qualify.qualification_sources().items()}
    exact(observed['sources'], sources, 'The complete current producer input roster changed')
    for name, expected in sources.items():
        path = Path(name)
        exact(ordinary(gate / 'source' / path.relative_to(ROOT)), expected,
              'A retained actual producer input changed')
    exact(original_build.original_snapshot(original_root), observed['original_source'],
          'The genuine original source changed')
    commands = gate_commands(gate, observed['commands'])
    builds = {backend: native_build(gate, backend, observed['builds'][backend])
              for backend in ('selfhost', 'direct')}
    observer = original_reference(gate, observed, commands, original_root)
    build_rows = [row for row in commands if 'hia.platform.generation_witness_optimized_native_stack_v30.build' in row['argv']]
    need(len(build_rows) == 2, 'Missing both actual fresh native backend builds')
    for backend in ('selfhost', 'direct'):
        matches = [row for row in build_rows if row['argv'][-3] == backend]
        need(len(matches) == 1, 'An actual native build is missing or repeated')
        interpreter = matches[0]['argv'][0]
        need(Path(interpreter).resolve(strict=True) == Path(sys.executable).resolve(strict=True),
             'The actual native build used another Python interpreter')
        exact(matches[0]['argv'], [interpreter, '-B', '-m', 'hia.platform.generation_witness_optimized_native_stack_v30.build',
            '--backend', backend, '--output', str(gate / (backend + '-build'))],
            'The actual native backend build command differs')
    common = gate / 'inputs'
    wanted = [[sys.executable, '-B', '-m', 'unittest', '-v', qualify.UNIT_TEST],
              [str(observer), '--inputs', str(common)]]
    wanted += [[str(observer), '--native', str(gate / (backend + '-build/witness-optimized-native-stack-v30.so')),
                observed['builds'][backend]['image']['sha256'],
                str(gate / (backend + '-build/witness-optimized-native-stack-v30.so')),
                observed['builds'][backend]['image']['sha256'], str(common), str(gate / backend)]
               for backend in ('selfhost', 'direct')]
    wanted += [[str(observer), '--faults-native', str(gate / (backend + '-build/witness-optimized-native-stack-v30.so')),
                observed['builds'][backend]['image']['sha256'],
                str(gate / (backend + '-build/witness-optimized-native-stack-v30.so')),
                observed['builds'][backend]['image']['sha256'], str(common), str(gate / (backend + '-errors'))]
               for backend in ('selfhost', 'direct')]
    wanted += [[str(observer), '--original', str(common), str(gate / 'original')],
               [str(observer), '--faults-original', str(common), str(gate / 'original-errors')]]
    exact([row['argv'] for row in commands[7:]], wanted,
          'Actual native/original process order or no-feedback command inputs differ')
    unit_log = (gate / commands[7]['stderr']['path']).read_text()
    need(len(re.findall(r'^test_[^\n]+ \.\.\. ok$', unit_log, flags=re.MULTILINE)) == 5
         and re.search(r'\nRan 5 tests in [0-9.]+s\n\nOK\n\Z', unit_log) is not None,
         'The actual complete native terminal unit suite did not pass without skips')
    exact(observed['unit_tests'], {'module': qualify.UNIT_TEST, 'tests_run': 5, 'failures': 0, 'errors': 0, 'skips': 0},
          'The actual unit test roster differs')
    outputs = [b'',
               *[{'status': observed['native'][backend]['status'], 'mode': 'native',
                  'native_physical_provider': True, 'cached_native_signing': True}
                 for backend in ('selfhost', 'direct')],
               *[{'status': observed['errors'][backend]['status'], 'mode': 'native-errors',
                  'native_physical_provider': True, 'cached_native_signing': True}
                 for backend in ('selfhost', 'direct')],
               {'status': observed['original']['status'], 'mode': 'original'},
               {'status': observed['errors']['original']['status'], 'mode': 'original-errors'}]
    for row, expected in zip(commands[8:], outputs):
        raw_stdout = (gate / row['stdout']['path']).read_bytes()
        actual_stdout = raw_stdout if type(expected) is bytes else json.loads(raw_stdout)
        exact(actual_stdout, expected,
              'The actual independent process stdout differs from its recorded result')
    exact(qualify.directory_identity(common), observed['common_input_identity'], 'The common input bytes changed')
    exact(observations.validate_observations(gate, observed), observed['census'],
          'The actual complete native/original result census differs')
    exact(error_observations.validate_errors(gate, observed), observed['error_census'],
          'The complete actual native Unix error and release census differs')
    return {'builds': builds, 'census': observed['census'], 'error_census': observed['error_census'],
            'all_actual_native_objects_rechecked': 26,
            'actual_native_and_original_process_order_verified': True, 'new_native_calls_in_readback': 0}
