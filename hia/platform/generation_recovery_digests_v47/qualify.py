"""Execute both HIA digest backends and independently check every byte.

Python hashlib uses the retained original Rust domains as an independent
reference. This driver does not claim that original Rust was executed here.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from hia.platform.generation_recovery_digests_v47 import build_static
from hia.platform.generation_streaming_bulk_fold_v34.qualify_static import object_readback
from hia.platform.generation_witness_constructor_v17 import link_readback
from hia.platform.generation_optimized_native_mutation_v31.elf_exports import public_exports
from hia.platform.generation_streaming_prepare_v32 import build_static as retained
from hia.tools import toolchain

CONTEXT_DOMAIN = b'TRNM/M12/full-generation-recovery/context/v3\0'
CHECKPOINT_DOMAIN = b'TRNM/M12/full-generation-recovery/checkpoint/v3\0'
WORK_BYTES = 133120


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    return build_static.identity(build_static.ordinary(path))


def imported_sources():
    captured = {}
    for name, module in tuple(sys.modules.items()):
        if name != 'hia' and not name.startswith('hia.'):
            continue
        location = ROOT.joinpath(*name.split('.'))
        package = getattr(module, '__path__', None)
        if package is not None:
            require(list(package) and all(Path(path) == location for path in package),
                    'Recovery observation imported a foreign HIA namespace')
            require(location.resolve(strict=True) == location and location.is_dir(),
                    'Recovery observation imported a noncanonical HIA namespace')
        source = getattr(module, '__file__', None)
        if source is None:
            require(package is not None, 'Recovery observation module has no source')
            continue
        expected = location / '__init__.py' if package is not None else location.with_suffix('.py')
        require(Path(source) == expected, 'Recovery observation module belongs to another producer')
        captured[expected] = identity(expected)
    return captured


def seed(size, label):
    raw, index = b'', 0
    while len(raw) < size:
        raw += hashlib.sha512(label.encode() + index.to_bytes(8, 'big')).digest()
        index += 1
    return raw[:size]


def vectors(role):
    if role == 'context':
        frames = [('zero', bytes(132)), ('ones', bytes([255]) * 132),
                  ('ascending', bytes(range(132))), ('seeded', seed(132, 'context'))]
        for maximum in (1, 32, 4096):
            frames.append(('typed_maximum_' + str(maximum), seed(96, 'configuration')
                           + maximum.to_bytes(4, 'little') + seed(32, 'journal')))
        base = seed(96, 'configuration') + (32).to_bytes(4, 'little') + seed(32, 'journal')
    else:
        counts = (0, 1, 255, 256, 65535, 65536, (1 << 32) - 1, 1 << 32,
                  (1 << 63) - 1, 1 << 63, (1 << 64) - 2, (1 << 64) - 1)
        patterns = (('zero', bytes(96)), ('ones', bytes([255]) * 96),
                    ('ascending', bytes(range(96))), ('seeded', seed(96, 'checkpoint')))
        frames = [(name + '_events_' + str(count), raw[:64] + count.to_bytes(8, 'big') + raw[64:])
                  for name, raw in patterns for count in counts]
        base = seed(64, 'context') + bytes(8) + seed(32, 'event-root')
    for bit in range(len(base) * 8):
        raw = bytearray(base)
        raw[bit // 8] ^= 1 << (bit % 8)
        frames.append(('single_bit_' + str(bit), bytes(raw)))
    return frames


def reference(role, raw):
    if role == 'context':
        require(len(raw) == 132, 'Reference context extent differs')
        return 0, hashlib.sha512(CONTEXT_DOMAIN + (100).to_bytes(8, 'big') + raw).digest()
    require(len(raw) == 104, 'Reference checkpoint extent differs')
    count = int.from_bytes(raw[64:72], 'big')
    if count == (1 << 64) - 1:
        return 1, None
    sequence = (count + 1).to_bytes(8, 'big')
    digest = hashlib.sha512(CHECKPOINT_DOMAIN + raw[:64] + sequence + raw[72:]).digest()
    return 0, sequence + digest


def invoke(function, raw, output_bytes, work_bytes):
    sentinel = 0xA7
    input_array = (ctypes.c_ubyte * (len(raw) + 32))(*([sentinel] * (len(raw) + 32)))
    input_array[:len(raw)] = raw
    output = (ctypes.c_ubyte * (output_bytes + 32))(*([sentinel] * (output_bytes + 32)))
    work = (ctypes.c_ubyte * (work_bytes + 32))(*([sentinel] * (work_bytes + 32)))
    before_input = bytes(input_array)
    code = int(function(input_array, len(raw), output, output_bytes, work, work_bytes))
    require(bytes(input_array) == before_input, 'Recovery native entry changed its borrowed input')
    require(bytes(output)[output_bytes:] == bytes([sentinel]) * 32,
            'Recovery native entry exceeded its declared output')
    require(bytes(work)[work_bytes:] == bytes([sentinel]) * 32,
            'Recovery native entry exceeded its declared work arena')
    if code != 0:
        require(bytes(output) == bytes([sentinel]) * len(output),
                'Refused recovery call published partial output')
        require(bytes(work) == bytes([sentinel]) * len(work),
                'Refused recovery call changed private state')
    return code, bytes(output[:output_bytes])


def link(directory, role, declaration):
    archive = directory / declaration['archive']
    image = directory / (role + '.so')
    argv = ['cc', '-shared', '-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack',
            '-Wl,--build-id=none,--no-relax,-Bsymbolic-functions', '-Wl,--whole-archive',
            str(archive), '-Wl,--no-whole-archive', '-o', str(image)]
    retained.run(argv)
    raw = image.read_bytes()
    permitted = {declaration['public']}
    exports = public_exports(raw, permitted)
    actual = link_readback.check_object(raw, (directory / (role + '.o')).read_bytes(),
                                       declaration['public'], permitted)
    return {'path': str(image), **identity(image), 'exports': exports,
            'complete_relocated_object_readback': actual, 'link_argv': argv}


def qualify(output, compiler, compiler_sha256):
    output = Path(output).absolute()
    require(not output.exists() and not output.is_relative_to(ROOT), 'Use a fresh external digest qualification')
    output.mkdir(parents=True)
    result = {'schema': 'trnm.hia.recovery-digests-qualification.v47', 'status': 'RUNNING',
              'native_execution_qualified': False, 'independent_hashlib_reference': True,
              'original_rust_executed': False, 'native_consumer_integrated': False,
              'all_current_contexts_qualified': False, 'whole_chain_native': False,
              'production_activation': False, 'backends': {}}
    captured = imported_sources()
    for name in ('build_static.py', 'qualify.py', 'native-abi.json'):
        captured[HERE / name] = identity(HERE / name)
    rust_path = ROOT / 'trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2/recovery_checkpoint_v3.rs'
    rust = build_static.ordinary(rust_path)
    captured[rust_path] = build_static.identity(rust)
    require(b'b"TRNM/M12/full-generation-recovery/context/v3\\0"' in rust
            and b'b"TRNM/M12/full-generation-recovery/checkpoint/v3\\0"' in rust
            and b'"GENERATION_RECOVERY_SEQUENCE"' in rust,
            'Original recovery domains or typed overflow reason changed')
    streams = {}
    try:
        for backend in ('direct', 'selfhost'):
            context = output / backend
            context.mkdir()
            actual = {}
            for role in build_static.ROLE_NAMES:
                directory = context / role
                directory.mkdir()
                options = {} if backend == 'direct' else {'compiler': compiler, 'compiler_sha256': compiler_sha256}
                build = build_static.emit(ROOT, directory, backend, role, **options)
                for relative, expected in build['source_sha256'].items():
                    path = ROOT / relative
                    require(path not in captured or captured[path] == expected, 'Recovery source changed before emission')
                    captured[path] = expected
                declaration, _ = build_static.bind(ROOT, role)
                objects = object_readback(directory, role, declaration['public'], build['compiler_receipt'],
                                          directory / declaration['archive'])
                linked = link(directory, role, declaration)
                library = ctypes.CDLL(linked['path'])
                function = getattr(library, declaration['public'])
                function.argtypes = [ctypes.c_void_p, ctypes.c_uint64, ctypes.c_void_p,
                                     ctypes.c_uint64, ctypes.c_void_p, ctypes.c_uint64]
                function.restype = ctypes.c_uint64
                expected_width = declaration['minimum_output_bytes']
                observed = []
                with (directory / 'cases.jsonl').open('x') as stream:
                    def record(name, raw, output_bytes, work_bytes, expected_code, expected):
                        code, raw_output = invoke(function, raw, output_bytes, work_bytes)
                        row = {'name': name, 'input': raw.hex(), 'output_bytes': output_bytes,
                               'work_bytes': work_bytes, 'status': code, 'output': raw_output.hex(),
                               'expected_status': expected_code, 'expected_output': None if expected is None else expected.hex()}
                        stream.write(json.dumps(row, sort_keys=True) + '\n')
                        stream.flush()
                        require(code == expected_code, role + '/' + name + ': native status differs')
                        if expected is not None:
                            require(raw_output[:len(expected)] == expected, role + '/' + name + ': native digest differs')
                            require(raw_output[len(expected):] == bytes([0xA7]) * (output_bytes - len(expected)),
                                    'Recovery native entry wrote beyond its result')
                        observed.append(row)
                    for name, raw in vectors(role):
                        code, expected = reference(role, raw)
                        record(name, raw, expected_width, WORK_BYTES, code, expected)
                    raw = vectors(role)[0][1]
                    for size in (0, len(raw) - 1, len(raw) + 1):
                        record('input_extent_' + str(size), (raw + b'\0')[:size], expected_width, WORK_BYTES, 101, None)
                    for size in (0, expected_width - 1):
                        record('output_extent_' + str(size), raw, size, WORK_BYTES, 102, None)
                    for size in (0, WORK_BYTES - 1):
                        record('work_extent_' + str(size), raw, expected_width, size, 102, None)
                    record('shape_precedes_short_capacity', raw[:-1], 0, 0, 101, None)
                    code, expected = reference(role, raw)
                    record('larger_private_buffers', raw, expected_width + 16, WORK_BYTES + 16, code, expected)
                require(len(observed) == (1072 if role == 'context' else 889), 'Digest case roster differs')
                require(identity(Path(linked['path'])) == {key: linked[key] for key in ('bytes', 'sha256')},
                        'Executed recovery ELF changed during observation')
                streams[(backend, role)] = observed
                actual[role] = {'build': build, 'objects': objects, 'linked': linked,
                    'case_stream': identity(directory / 'cases.jsonl'), 'native_calls': len(observed),
                    'successes': sum(row['status'] == 0 for row in observed),
                    'typed_sequence_overflows': sum(row['status'] == 1 for row in observed),
                    'abi_refusals': sum(row['status'] in (101, 102) for row in observed)}
            result['backends'][backend] = actual
        for role in build_static.ROLE_NAMES:
            require(streams[('direct', role)] == streams[('selfhost', role)], 'Actual digest backend streams differ')
        after_imports = imported_sources()
        require(all(path in captured and captured[path] == value for path, value in after_imports.items()),
                'Recovery observation executed an uncaptured repository module')
        require(all(identity(path) == expected for path, expected in captured.items()),
                'Recovery source changed through the complete execution interval')
        result.update(status='ACTUAL_NATIVE_DIGESTS_REFERENCE_AND_MACHINE_READBACK_PASS',
                      native_execution_qualified=True, source_interval_unchanged=True,
                      native_calls_per_backend=1961,
                      source_inputs={path.relative_to(ROOT).as_posix(): value for path, value in captured.items()})
    except BaseException as error:
        result.update(status='FAIL', failure=repr(error))
        raise
    finally:
        (output / 'result.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--compiler', type=Path, required=True)
    parser.add_argument('--compiler-sha256', required=True)
    args = parser.parse_args()
    report = qualify(args.output, args.compiler, args.compiler_sha256)
    print(json.dumps({key: report[key] for key in ('status', 'native_calls_per_backend', 'original_rust_executed')}))
