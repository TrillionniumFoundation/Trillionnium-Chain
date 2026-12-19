"""Bind complete Linux I/O evidence without executing candidate native code."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from hia.platform.generation_witness_linux_io_v26.build import COMPILER_SHA, sources
from hia.platform.generation_witness_constructor_v17.link_readback import check_object
from hia.tools import toolchain

SCENARIOS = ('bulk-blocking', 'bulk-nonblocking', 'fragmented-blocking',
             'fragmented-nonblocking', 'partial-eof', 'expired-before-write')
EXPORTS = set('trnm_witness_linux_io_v26_' + name
              for name in ('new', 'local', 'transport', 'close', 'release'))
PROFILE = 'hia/platform/generation_witness_linux_io_v26/'
EMITTER = PROFILE + 'io_emitter.hepta'
LINK_FLAGS = ['-m', 'elf_x86_64', '-shared', '-z', 'defs', '-z', 'noexecstack',
              '-z', 'relro', '-z', 'now', '--build-id=none', '--hash-style=both']


def need(ok, why):
    if not ok:
        raise ValueError(why)


def exact(actual, expected, why):
    if type(actual) is bytes or type(expected) is bytes:
        need(type(actual) is type(expected) is bytes and actual == expected, why)
        return
    need(json.dumps(actual, sort_keys=True, allow_nan=False) ==
         json.dumps(expected, sort_keys=True, allow_nan=False), why)


def digest(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def ordinary_bytes(path):
    path = Path(path)
    info = path.lstat()
    need(path.is_absolute() and path.resolve(strict=True) == path
         and stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
         'Canonical single-link ordinary file required: ' + str(path))
    return path.read_bytes()


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, 'Duplicate JSON field: ' + key)
        result[key] = value
    return result


def load_json(raw):
    def invalid(value):
        raise ValueError('Nonfinite JSON value: ' + value)
    return json.loads(raw, object_pairs_hook=unique_pairs, parse_constant=invalid)


def relative_file(root, name):
    need(type(name) is str, 'Evidence path must be text')
    path = Path(name)
    need(not path.is_absolute() and '..' not in path.parts and path.as_posix() == name,
         'Nonlocal evidence member')
    return ordinary_bytes(root / path)


def bound(root, entry):
    exact(sorted(entry), ['bytes', 'path', 'sha256'], 'Raw evidence identity fields differ')
    raw = relative_file(root, entry['path'])
    exact(digest(raw), {key: entry[key] for key in ('bytes', 'sha256')},
          'Raw evidence identity differs')
    return raw


def native_source_admission(expected_sources):
    """Use the pinned Python parser only; never build or execute a native image."""
    checked, raw, _, pin, captured = toolchain.checked_source(HERE / 'io_emitter.hepta')
    compiler = Path(os.environ['HIA_NATIVE_COMPILER']).resolve(strict=True)
    exact(digest(ordinary_bytes(compiler)), {'bytes': 673903, 'sha256': COMPILER_SHA},
          'Actual pinned compiler image differs')
    exact(os.environ.get('HIA_NATIVE_COMPILER_SHA256'), COMPILER_SHA,
          'Configured native compiler pin differs')
    rows = []
    for path, contents in captured:
        name = path.relative_to(ROOT).as_posix()
        need(name in expected_sources, 'Native compiler input escaped complete source interval')
        exact(digest(contents), expected_sources[name], 'Actual compiler input differs')
        rows.append({'path': path.relative_to(ROOT / 'hia').as_posix(),
                     'sha256': digest(contents)['sha256']})
    exact([row['path'] for row in rows],
          ['platform/generation_witness_linux_io_v26/io_emitter.hepta', 'components.json'],
          'Native emitter dependency roster differs')
    program = checked.as_dict()
    wire_program = copy.deepcopy(program)
    first = wire_program['functions'][0]
    exact([first['name'], [p['type'] for p in first['params']], first['returns']],
          ['f0', ['readbuf', 'mutbuf', 'mutbuf'], ['u32']], 'Borrowed emitter entry differs')
    need('exports' not in wire_program, 'Emitter source export profile differs')
    wire_program['module'] = 'selfhost_elf'
    from hepta.hia_agent_assembly import render_assembly
    wire = render_assembly(wire_program).encode()
    return {
        'toolchain_repository': pin['repository'], 'toolchain_revision': pin['revision'],
        'source_sha256': expected_sources[EMITTER]['sha256'],
        'composed_source_sha256': digest(raw)['sha256'], 'core_sha256': checked.sha256,
        'inputs': rows, 'hosted_build_driver': True, 'whole_chain_native': False,
    }, digest(wire)['sha256'], len(program['functions'])


def emitter_readback(directory, built, backend, migration, wire_sha, functions):
    image = ordinary_bytes(directory / 'io-emitter.so')
    identity = digest(image)
    receipt = built['emitter_build']
    exact({'bytes': receipt['artifact_bytes'], 'sha256': receipt['artifact_sha256']},
          identity, 'Actual emitter image/build identity differs')
    exact(receipt['chain_migration'], {**migration, 'backend': backend},
          'Actual emitter chain_migration differs')
    exact(receipt['exports'], ['f0'], 'Actual emitter export roster differs')
    exact(receipt['kind'], 'shared', 'Actual emitter build kind differs')
    exact(receipt['status'], 'native_emitted_not_executed', 'Emitter build status differs')
    need(receipt['ok'] is True, 'Emitter build did not succeed')
    for flag, expected in {'direct_machine_code': True, 'external_linker_used': True,
                           'fallback_used': False}.items():
        need(receipt['claims'][flag] is expected, 'Emitter compiler flag differs: ' + flag)
    from hepta.elf_shared_abi import inspect_owned_shared_elf
    inventory = inspect_owned_shared_elf(image, ('f0',))
    if backend == 'selfhost':
        exact(receipt['schema'], 'trnm.hia.selfhost-build.v1', 'Selfhost receipt schema differs')
        exact(receipt['compiler_sha256'], COMPILER_SHA, 'Selfhost compiler pin differs')
        exact(receipt['compiler_wire_sha256'], wire_sha, 'Selfhost compiler wire differs')
        exact(receipt['borrowed_entry_profile'], 'legacy-f0-private-buffers',
              'Selfhost borrowed entry profile differs')
        exact(receipt['output_profile_selection'], 'selfhost_elf', 'Selfhost object profile differs')
        for flag, expected in {'self_hosted': True, 'python_emitter_used': False,
                               'whole_native_delivery_qualified': False}.items():
            need(receipt['claims'][flag] is expected, 'Selfhost compiler flag differs: ' + flag)
    else:
        exact(receipt['schema'], 'hepta.hia.program.direct-native.v1', 'Direct receipt schema differs')
        exact(receipt['target'], 'x86_64-unknown-linux-gnu', 'Direct target differs')
        exact(receipt['profile'], 'hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1',
              'Direct borrowed entry profile differs')
        exact(receipt['flags'], LINK_FLAGS, 'Direct linker flags differ')
        exact(receipt['foreign_buffer_exports'], [['f0', 1048576]],
              'Direct borrowed export extent differs')
        exact(receipt['binary_inventory'], inventory, 'Actual emitter ELF inventory differs')
        for key in ('core_sha256', 'input_sha256'):
            exact(receipt[key], migration['core_sha256'], 'Direct compiler core differs')
        for flag, expected in {
            'self_hosted': False, 'c_codegen_used': False, 'rust_codegen_used': False,
            'llvm_codegen_used': False, 'llvm_ir_used': False, 'assembler_used': False,
            'source_ast_required': False, 'foreign_buffer_entrypoints_exposed': True,
            'standalone_core_reverified': True, 'native_execution_qualified': False,
        }.items():
            need(receipt['claims'][flag] is expected, 'Direct compiler flag differs: ' + flag)
    exact(built['emitter_functions'], functions, 'Emitter function roster differs')
    physical = Path(built['image'])
    need(physical.is_absolute() and '..' not in physical.parts
         and physical.name == 'witness-linux-io-v26.so' and physical.parent.name == backend,
         'Recorded physical image location differs')
    exact(receipt['output'], str(physical.with_name('io-emitter.so')),
          'Recorded actual emitter location differs')
    return identity, physical


def readback(root):
    root = Path(root).absolute()
    need(root.resolve(strict=True) == root and root.is_dir(), 'Canonical evidence directory required')
    qualification = load_json(ordinary_bytes(root / 'qualification.json'))
    need(qualification['schema'] == 'trnm.witness-linux-io-qualification.v26'
         and qualification['status'] == 'PASS'
         and qualification['source_interval_unchanged'] is True
         and qualification['actual_socket_execution_qualified'] is True,
         'Qualification completion differs')
    for field in ('runtime_c_carrier', 'host_physical_callback',
                  'owned_authentication_qualified', 'whole_chain_native', 'production_activation'):
        need(qualification[field] is False, 'Qualification scope differs: ' + field)
    exact(qualification['ordinary_exchanges'], 12, 'Exchange roster count differs')
    expected_sources = sources()
    need(type(qualification['sources']) is dict and bool(qualification['sources']),
         'Complete source interval is required')
    exact(qualification['sources'], expected_sources, 'Complete source interval differs')
    migration, wire_sha, functions = native_source_admission(expected_sources)
    backends, physical_paths, emitters = {}, {}, {}
    exact(len(qualification['backends']), 2, 'Backend roster count differs')
    for row in qualification['backends']:
        backend = row['backend']
        need(backend not in backends and backend in ('selfhost', 'direct'), 'Backend roster differs')
        exact(row['build_path'], backend + '/build.json', 'Backend build record path differs')
        directory = root / backend
        built = load_json(relative_file(root, row['build_path']))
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
        backends[backend], physical_paths[backend], emitters[backend] = (
            digest(image), str(recorded_image), emitter_identity)
    exact(sorted(backends), ['direct', 'selfhost'], 'Both independent HIA backends are required')
    seen = set()
    request = hashlib.shake_256(b'trnm-v26-public-request-v1').digest(3554)
    reply = hashlib.shake_256(b'trnm-v26-public-reply-v1').digest(3481)
    exact(len(qualification['executions']), 12, 'Native execution roster count differs')
    for execution in qualification['executions']:
        backend, scenario = execution['backend'], execution['scenario']
        key = (backend, scenario)
        need(key not in seen and backend in backends and scenario in SCENARIOS, 'Execution roster differs')
        seen.add(key)
        need(execution['returncode'] == 0 and execution['timed_out'] is False, 'Native worker failed')
        exact(execution['argv'], [sys.executable, '-I', '-S', '-B', str(HERE / 'worker.py')],
              'Actual native worker command differs')
        observed = load_json(bound(root, execution['stdout']))
        payload = load_json(bound(root, execution['input']))
        need(not bound(root, execution['stderr']), 'Worker stderr must be retained and empty on pass')
        exact(observed, execution['observed'], 'Native process observation identity differs')
        exact(payload, {'image': physical_paths[backend], 'scenario': scenario,
                        'sha256': backends[backend]['sha256']}, 'Actual worker image input differs')
        need(observed['schema'] == 'trnm.witness-linux-io-execution.v26'
             and observed['scenario'] == scenario and observed['status'] == 'PASS',
             'Native execution observation scope differs')
        exact({'bytes': observed['image_bytes'], 'sha256': observed['image_sha256']},
              backends[backend], 'Actual worker image identity differs')
        for field in ('actual_native_execution', 'sealed_memfd', 'caller_flags_unchanged',
                      'constructor_retains_caller_fd', 'owned_fd_cloexec',
                      'caller_closed_before_transport', 'owned_fd_consumed',
                      'peer_eof_after_close', 'guards_unchanged'):
            need(observed[field] is True, 'Required native observation absent: ' + field)
        for field in ('host_physical_callback', 'runtime_c_carrier',
                      'owned_authentication_qualified', 'whole_chain_native'):
            need(observed[field] is False, 'Qualification exceeded physical I/O scope: ' + field)
        exact(observed['compiler_modules_in_worker'], [], 'Compiler module loaded in native worker')
        exact(observed['close_status'], 0, 'Owned descriptor close failed')
        need(len(observed['entropy_sha256']) == 2 and len(set(observed['entropy_sha256'])) == 2,
             'Kernel entropy observations differ')
        exact(observed['request_sha256'], digest(request)['sha256'], 'Actual request bytes differ')
        descriptor = observed['descriptor']
        values = [descriptor[name] for name in ('kind', 'phase', 'errno_value', 'sent_bytes', 'received_bytes')]
        expected = ([1, 1, 0, 0, 0] if scenario == 'expired-before-write' else
                    [2, 2, 0, 3554, 143] if scenario == 'partial-eof' else [0, 3, 0, 3554, 3481])
        exact(values, expected, 'Physical terminal descriptor differs')
        exact(observed['actual_reply_sha256'], digest(reply[:expected[4]])['sha256'],
              'Actual physical reply bytes differ')
    need(seen == {(backend, scenario) for backend in ('selfhost', 'direct') for scenario in SCENARIOS},
         'Native matrix is incomplete')
    exact(sources(), expected_sources, 'Producer changed during evidence readback')
    return {
        'schema': 'trnm.witness-linux-io-readback.v26', 'status': 'PASS',
        'native_exchanges': len(seen), 'backends': backends, 'emitters': emitters,
        'full_linked_text_checked': True, 'actual_kernel_io': True,
        'sources_complete': True, 'actual_emitter_images_checked': True,
        'compiler_provenance_checked': True, 'emission_inputs_checked': True,
        'new_native_calls_in_readback': 0, 'owned_authentication_qualified': False,
        'whole_chain_native': False, 'production_activation': False,
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    print(json.dumps(readback(args.output), sort_keys=True))
