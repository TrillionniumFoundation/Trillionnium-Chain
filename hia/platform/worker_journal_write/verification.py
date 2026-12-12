"""Read actual compiler products, raw kernel controls and durable side effects."""
from pathlib import Path
import json
import math
import re
import stat
import struct

from hia.platform.worker_journal_file.verification import command
from hia.platform.elf_object_storage import verify_retained
from hia.platform.worker_journal_write import contract, observe
from hia.platform.worker_journal_write.original import (
    ROOT, HERE, DECLARATIONS, ORIGINAL_SHA256, LOCK_SHA256, FEATURES, MANIFEST,
    BACKEND_SOURCES, fixture_source, projected_lock, check_metadata, digest, identity, require,
    require_current_original,
)

# Reviewed outputs of the actual pinned HIA producer. Matching mutually edited
# receipts is insufficient: these source-owned identities are checked first.
CORE_FILE_SHA256 = '9a5e2b587b3af631e838d9439f06ad3139795fa62a63228e549590f9090824df'
CORE_SHA256 = 'd9619a381792e7390e73d76347df72a668cf2cfd9470e4f0472e85e93a4ca549'
WIRE_SHA256 = '0a817f508494673a798fe3a9704dc220ef6f2472a2f0c405fbb79d40ccc3e15b'
EMITTER_OBJECT_SHA256 = 'ab4179c3aa33393cb4cee543786b1fc1c9f188bf96d23cee8953663652a70c14'
ORIGINAL_TOOLS = {'rustc': 'bff349e72704ff70bc08a234a3847338e797065bbedde5e556808bc87b7bf7c6',
                  'cargo': '841072d1d92f9e841d9ba5b0814182a0adf064acf4527cd120967b7bc49dcb66'}
BACKEND_PINS = {
    'Cargo.toml': '002ff7c091117de52e339a38db3e3ce6356caec3d693e6f427e02d129278b36b',
    'src/backends.rs': 'b918d1ccebc13d484129b05638346f5f3de489b357f12aca92f6070b94d0f1e7',
    'src/backends/linux_android_with_fallback.rs': '78a5c62a17d654cccb66bc0772c7017e57b0b6451e0d7135f834917456f343fb',
    'src/backends/use_file.rs': '37dfc2ed2a454064196a2a268fc3bc90318ea1db11a9e24a77d53474c5001d70',
    'src/utils/lazy_ptr.rs': '5c0c29f1d636f303f65be626c998f0ef7f3e3329d6be1696479af07e53370920',
    'src/utils/sys_fill_exact.rs': 'd18e26399844e96b0a8e6ff0e82a9d7d3ee315e97e31eb51498430b201cb768c',
    'src/utils/get_errno.rs': 'd5afe0e5e41a32a85105fb5242156fc1c15096fd0ebb20363cb3368a5e63c7b2',
    'src/error.rs': '529e5d8e3b119bc8f1cb1cde844c667a321d7f2cda764e5a1b7459d75c7050a3',
    'src/lib.rs': '68bd1f2daa0aec1b55da25c07744869728a8be25d7c7d127bc788cd50fd8687b',
}
PROVIDER_SOURCE_SHA256 = '8b90364bc2be75ec57cedb486df541542dc52b095612e3c9481967fe8ada3e88'


def plt_bindings(header, sections, symbols, imports):
    """Decode every standard x86-64 PLT/GOT slot, independently of link receipts."""
    dynamic = list(struct.iter_unpack('<QQ', sections['.dynamic']['data']))
    got_values = [value for tag, value in dynamic if tag == 3]
    require(len(got_values) == 1, 'Unique actual platform GOT required')
    got_at = got_values[0]
    got = [row for row in sections.values() if row['address'] == got_at and row['bytes']]
    require(len(got) == 1, 'Actual platform GOT section is ambiguous')
    got = got[0]
    dynsyms = symbols('.dynsym')
    rels = list(struct.iter_unpack('<QQq', sections['.rela.plt']['data']))
    require(len(rels) == len(imports), 'Complete platform jump-slot roster differs')
    plt = sections['.plt']; address = plt['address']
    secure = sections.get('.plt.sec')
    require(plt['flags'] == 6 and got['flags'] == 3
            and {name for name, row in sections.items() if row['flags'] & 4 and row['bytes']}
            <= {'.plt', '.plt.sec', '.text', '.wjf_rx'}, 'Unexpected executable linker section')
    expected = bytearray(b'\xff\x35' + struct.pack('<i', got_at + 8 - (address + 6))
        + b'\xff\x25' + struct.pack('<i', got_at + 16 - (address + 12)) + b'\x0f\x1f\x40\x00')
    words = [sections['.dynamic']['address'], 0, 0]
    targets, secure_bytes = {}, bytearray()
    for index, (slot, info, addend) in enumerate(rels):
        symbol_index, kind = info >> 32, info & 0xffffffff
        require(symbol_index < len(dynsyms) and kind == 7 and addend == 0
                and slot == got_at + 8 * (index + 3), 'Platform relocation slot/type differs')
        name = dynsyms[symbol_index]['name']
        require(name in imports and name not in targets, 'Unknown or duplicate platform symbol binding')
        entry = address + 16 * (index + 1)
        if secure is None:
            targets[name] = entry
            expected += b'\xff\x25' + struct.pack('<i', slot - (entry + 6))
            expected += b'\x68' + struct.pack('<I', index) + b'\xe9' + struct.pack('<i', address - (entry + 16))
            words.append(entry + 6)
        else:
            # GNU's actual IBT form retains a separate protected callable slot
            # and an ENDBR64 lazy-resolution landing site. BIND_NOW is still
            # mandatory, so both forms resolve the same reviewed GOT symbol.
            target = secure['address'] + 16 * index
            targets[name] = target
            expected += b'\xf3\x0f\x1e\xfa\x68' + struct.pack('<I', index)
            expected += b'\xe9' + struct.pack('<i', address - (entry + 14)) + b'\x66\x90'
            secure_bytes += b'\xf3\x0f\x1e\xfa\xff\x25' + struct.pack('<i', slot - (target + 10))
            secure_bytes += b'\x66\x0f\x1f\x44\x00\x00'
            words.append(entry)
    require(set(targets) == set(imports) and plt['data'] == bytes(expected)
            and got['data'] == struct.pack('<' + 'Q' * len(words), *words),
            'Actual platform PLT/GOT instructions or initial targets differ')
    if secure is not None:
        require(secure['flags'] == 6 and secure['data'] == bytes(secure_bytes),
                'Actual protected platform-call landing slots differ')
    return targets


def relocated_text(original_object, linked_image, imports, exported, *, writer):
    """Apply all reviewed object relocations and compare every linked instruction."""
    _, source, source_symbols, _ = contract.elf(original_object)
    header, linked, linked_symbols, _ = contract.elf(linked_image)
    require(header[9] == 56 and header[5] + 56 * header[10] <= len(linked_image),
            'Complete native program-header table required')
    loads = [row for row in (struct.unpack_from('<IIQQQQQQ', linked_image, header[5] + 56 * index)
                            for index in range(header[10])) if row[0] == 1]
    require(loads and all(row[1] in (4, 5, 6) and row[2] + row[5] <= len(linked_image)
                        and row[5] <= row[6] for row in loads), 'Native load permissions/extent differ')
    for name, row in linked.items():
        if not row['bytes'] or not row['flags'] & 2: continue
        permissions = 5 if row['flags'] & 4 else 6 if row['flags'] & 1 else 4
        require(any(load[1] == permissions and load[3] <= row['address']
                    and row['address'] + row['bytes'] <= load[3] + load[6]
                    and (row['type'] == 8 or row['offset'] - load[2] == row['address'] - load[3])
                    for load in loads), 'Native allocated section is not mapped with its declared permissions: ' + name)
    targets = plt_bindings(header, linked, linked_symbols, imports)
    src_symbols = source_symbols('.symtab')
    by_index = {row['index']: name for name, row in source.items()}
    expected = bytearray(source['.text']['data'])
    positions = set()
    require(linked['.text']['flags'] == 6 and linked['.text']['bytes'] == len(expected),
            'Linked native function extent or permissions differ')
    for offset, info, addend in struct.iter_unpack('<QQq', source['.rela.text']['data']):
        index, kind = info >> 32, info & 0xffffffff
        require(index < len(src_symbols) and kind in (2, 4) and offset + 4 <= len(expected)
                and not positions.intersection(range(offset, offset + 4)), 'Unexpected or overlapping object relocation')
        positions.update(range(offset, offset + 4))
        symbol = src_symbols[index]
        if symbol['section'] == 0:
            require(kind == 4 and symbol['name'] in targets, 'Unbound native external relocation')
            value = targets[symbol['name']]
        else:
            name = by_index[symbol['section']]
            require(name in linked, 'Relocation source section omitted from linked image')
            value = linked[name]['address'] + symbol['value']
        displacement = value + addend - (linked['.text']['address'] + offset)
        require(-(1 << 31) <= displacement < 1 << 31, 'Native PC-relative relocation overflow')
        struct.pack_into('<i', expected, offset, displacement)
    require(linked['.text']['data'] == bytes(expected),
            'Linked native text differs from the complete independently relocated object')
    exported_source = [row for row in src_symbols if row['name'] == exported and row['section']]
    exported_link = [row for row in linked_symbols('.symtab') if row['name'] == exported and row['section']]
    require(len(exported_source) == len(exported_link) == 1
            and exported_link[0]['value'] == linked['.text']['address'] + exported_source[0]['value']
            and exported_link[0]['bytes'] == exported_source[0]['bytes'], 'Actual native callable target differs')
    if writer:
        for name in ('.rodata', '.data', '.wjf_rx', '.wjf_rw'):
            require(linked[name]['data'] == source[name]['data'] and linked[name]['flags'] == source[name]['flags'],
                    'Actual source-owned constants/state/dependency image differs: ' + name)
        starts = [row for row in src_symbols if row['name'] == '_start' and row['section']]
        require(len(starts) == 1 and header[4] == linked['.text']['address'] + starts[0]['value'],
                'Actual declared native executable entry differs')
    return linked


def original(directory, proof, executed):
    directory, executed = Path(directory), Path(executed)
    require_current_original(directory, proof)
    source_root = proof['source_root']
    require(Path(source_root).is_absolute() and proof['executed_directory'] == str(executed),
            'Exact original source/executed directories differ')
    driver, declarations = fixture_source()
    require(proof['status'] == 'PASS' and proof['source_sha256'] == ORIGINAL_SHA256
            and proof['driver_sha256'] == digest(driver) and proof['declarations_sha256'] == declarations
            and set(declarations) == set(DECLARATIONS)
            and (directory / 'journal-reference.rs').read_bytes() == driver
            and proof['original_operation_bodies_unchanged'] is True
            and proof['original_complete_worker_suite_run'] is False,
            'Complete untouched original parent/named-check/atomic-write declarations are required')
    require(set(proof['tools']) == set(ORIGINAL_TOOLS) and set(proof['artifacts']) == {'bin', 'cdylib'},
            'Exact original tools and both callable/normal products are required')
    for name, row in proof['tools'].items():
        require(identity(directory / (name + '-retained')) == {key: row[key] for key in ('bytes', 'sha256')}
                and row['sha256'] == ORIGINAL_TOOLS[name], 'Reviewed original compiler bytes differ: ' + name)
    rustc, cargo = (proof['tools'][name]['path'] for name in ('rustc', 'cargo'))
    require(Path(rustc).parent == Path(cargo).parent, 'Original compiler family differs')
    row, streams = command(directory, 'rustc-version', [rustc, '--version', '--verbose'])
    require(type(row['exit_code']) is int and row['exit_code'] == 0
            and row['cwd'] == source_root and row['timeout_seconds'] == 10
            and not streams['stdin'] and not streams['stderr'] and streams['stdout'].startswith(b'rustc 1.95.0 ')
            and b'release: 1.95.0\n' in streams['stdout']
            and b'host: x86_64-unknown-linux-gnu\n' in streams['stdout']
            and streams['stdout'].decode().splitlines()[0] == proof['rustc_version'],
            'Actual original Rust version/platform differs')
    from hia.tools.ml_dsa_original import ENVIRONMENT_GUARD
    require(proof['environment_guard'] == ENVIRONMENT_GUARD and proof['full_lock_sha256'] == LOCK_SHA256
            and proof['projected_lock_sha256'] == digest(projected_lock())
            and (directory / 'dependencies/Cargo.lock').read_bytes() == projected_lock()
            and (directory / 'dependencies/Cargo.toml').read_text() == MANIFEST
            and (directory / 'dependencies/src/lib.rs').read_bytes() == b'#![forbid(unsafe_code)]\n'
            and proof['features'] == FEATURES, 'Original lock projection/features or environment guard differ')
    expected = [
        [cargo, 'metadata', '--offline', '--locked', '--format-version=1', '--filter-platform',
         'x86_64-unknown-linux-gnu', '--manifest-path', str(executed / 'dependencies/Cargo.toml')],
        [cargo, 'build', '--offline', '--locked', '--lib', '--manifest-path',
         str(executed / 'dependencies/Cargo.toml'), '--target-dir', str(executed / 'dependency-target'),
         '--message-format=json'],
    ]
    require(len(proof['dependency_commands']) == 2 and len(proof['compiler_commands']) == 2,
            'Actual locked dependency or Rust compile command omitted')
    for index, stem in enumerate(('cargo-metadata', 'cargo-build')):
        row, streams = command(directory, stem, expected[index])
        require(row == proof['dependency_commands'][index] and not streams['stdin']
                and type(row['exit_code']) is int and row['exit_code'] == 0
                and row['cwd'] == source_root and row['timeout_seconds'] == 60
                and row['environment']['RUSTC'] == rustc and row['environment']['CARGO_BUILD_JOBS'] == '2'
                and row['environment']['CARGO_INCREMENTAL'] == '0'
                and row['environment']['CARGO_NET_OFFLINE'] == 'true', 'Original Cargo command environment differs')
        if index == 0:
            require(not streams['stderr'], 'Original Cargo metadata emitted diagnostics')
            check_metadata(streams['stdout'])
        else:
            messages = [json.loads(line) for line in streams['stdout'].splitlines()]
            require(messages and messages[-1].get('reason') == 'build-finished'
                    and messages[-1].get('success') is True, 'Original Cargo completion omitted')
    rlibs = proof['rlibs']
    actual_rlibs = {path.relative_to(directory).as_posix(): identity(path)
                   for path in sorted((directory / 'dependency-target/debug/deps').glob('*.rlib'))}
    require(rlibs == actual_rlibs and rlibs, 'Exact retained original libraries differ')
    externs = []
    for name in ('anyhow', 'getrandom', 'hex', 'rustix'):
        found = [key for key in rlibs if '/lib' + name + '-' in key and key.endswith('.rlib')]
        require(len(found) == 1, 'Original direct dependency is missing or ambiguous')
        externs += ['--extern', name + '=' + str(executed / found[0])]
    for index, (kind, name) in enumerate((('bin', 'journal-reference'), ('cdylib', 'journal-reference.so'))):
        argv = [rustc, '--edition=2021', '-Dwarnings', '--crate-type=' + kind,
            str(executed / 'journal-reference.rs'), '-L', 'dependency=' + str(executed / 'dependency-target/debug/deps'),
            *externs, '-o', str(executed / name)]
        row, streams = command(directory, kind, argv)
        artifact = proof['artifacts'][kind]
        require(row == proof['compiler_commands'][index] and not any(streams.values())
                and type(row['exit_code']) is int and row['exit_code'] == 0
                and row['cwd'] == source_root and row['timeout_seconds'] == 30
                and artifact['filename'] == name and identity(directory / name) ==
                {key: artifact[key] for key in ('bytes', 'sha256')}
                and (directory / name).read_bytes().startswith(b'\x7fELF\x02\x01'),
                'Actual unchanged-original compilation/artifact differs')
    require(set(proof['getrandom_sources']) == set(BACKEND_SOURCES) == set(BACKEND_PINS),
            'Reviewed complete selected GNU entropy backend source omitted')
    for name, pin in BACKEND_PINS.items():
        require(identity(directory / 'getrandom-source' / name) == proof['getrandom_sources'][name]
                and proof['getrandom_sources'][name]['sha256'] == pin,
                'Pinned original getrandom implementation differs: ' + name)


def native(directory, proof, sources, executed):
    directory, executed = Path(directory), Path(executed)
    raw = (directory / 'owner.o').read_bytes()
    shape = contract.inspect_object(raw)
    require(proof['schema'] == 'trnm.worker-journal-write-build.v1' and proof['status'] == 'PASS'
            and proof['object'] == {'bytes': len(raw), 'sha256': digest(raw), 'elf': shape}
            and proof['entry'] == contract.ENTRY and proof['file_image_sha256'] == contract.FILE_IMAGE_SHA256
            and proof['dynamic_platform_boundary'] is True
            and all(proof[name] is False for name in ('runtime_host_language', 'runtime_host_business_proxy',
                'whole_worker_native', 'production_activation', 'semantic_qualification_by_this_build'))
            and proof['source_inputs'] == proof['source_after']
            and set(proof['source_inputs']) == set(contract.BUILD_INPUTS) | {'components.json'},
            'Native source/build closure or truthful scope differs')
    require((directory / 'independent-reference.o').read_bytes() == raw,
            'Complete independent refusal reference differs from HIA object')
    require(verify_retained(directory / 'reference-storage') == raw,
            'Raw assembler storage conversion differs from the unchanged HIA object pin')
    for name, value in proof['source_inputs'].items():
        require(sources['hia/' + name]['sha256'] == value
                and identity(directory / 'source' / name)['sha256'] == value, 'Retained native source differs: ' + name)
    from hia.tools.ml_dsa_original import boundary_inputs
    require(proof['repository_source_inputs'] == proof['repository_source_after']
            and set(proof['repository_source_inputs']) == set(contract.ROOT_INPUTS) | set(boundary_inputs(ROOT)),
            'Complete actual preflight repository roster omitted')
    for name, value in proof['repository_source_inputs'].items():
        require(sources[name]['sha256'] == value
                and identity(directory / 'repository-source' / name)['sha256'] == value,
                'Actual source boundary input differs: ' + name)
    from hia.platform.qualification_preflight import require_audit
    require_audit(directory / 'preflight')
    require(set(proof['build_tools']) == {'as', 'readelf', 'objcopy', 'objdump', 'ld'},
            'Actual native construction/inspection tools omitted')
    for name, value in proof['build_tools'].items():
        require(identity(directory / 'build-tools' / name) == value, 'Native build tool bytes differ')
    require(identity(directory / 'native-compiler.elf')['sha256'] == contract.COMPILER_SHA256
            and identity(directory / 'emitter.core.json')['sha256'] == CORE_FILE_SHA256
            and identity(directory / 'emitter.wire')['sha256'] == WIRE_SHA256
            and identity(directory / 'emitter.o')['sha256'] == EMITTER_OBJECT_SHA256,
            'Reviewed actual compiler/core/wire/object products differ')
    core = json.loads((directory / 'emitter.core.json').read_text())
    require(digest(json.dumps(core, sort_keys=True, separators=(',', ':')).encode()) == CORE_SHA256,
            'Canonical source-derived native core differs')
    emitter_name = 'platform/worker_journal_write/emitter.hepta'
    chain = {'backend': 'selfhost', 'composed_source_sha256': sources['hia/' + emitter_name]['sha256'],
        'core_sha256': CORE_SHA256, 'hosted_build_driver': True,
        'inputs': [{'path': name, 'sha256': sources['hia/' + name]['sha256']}
                   for name in (emitter_name, 'components.json')],
        'source_sha256': sources['hia/' + emitter_name]['sha256'],
        'toolchain_repository': 'TrillionniumFoundation/Hepta',
        'toolchain_revision': 'f33d8da316de8fdf27b504371f1a5310997ff548', 'whole_chain_native': False}
    object_receipt = json.loads((directory / 'emitter-object.receipt.json').read_text())
    require(object_receipt == proof['emitter_object_receipt'], 'Native object producer receipt differs')
    for kind, row, name in (('shared', proof['emitter'], 'emitter.so'), ('object', object_receipt, 'emitter.o')):
        require(row['schema'] == 'trnm.hia.selfhost-build.v1' and row['ok'] is True
                and row['status'] == 'native_emitted_not_executed' and row['kind'] == kind
                and row['borrowed_entry_profile'] == 'legacy-f0-private-buffers'
                and row['output_profile_selection'] == 'selfhost_elf' and row['exports'] == ['f0']
                and row['chain_migration'] == chain and row['compiler_sha256'] == contract.COMPILER_SHA256
                and row['compiler_wire_sha256'] == WIRE_SHA256 and row['object_sha256'] == EMITTER_OBJECT_SHA256
                and identity(directory / name) == {'bytes': row['artifact_bytes'], 'sha256': row['artifact_sha256']}
                and row['claims'] == {'direct_machine_code': True, 'external_linker_used': kind == 'shared',
                    'fallback_used': False, 'python_emitter_used': False, 'self_hosted': True,
                    'whole_native_delivery_qualified': False}, 'Actual HIA producer bindings differ')
    require(object_receipt['output'] == str(executed / 'emitter.o'), 'Actual object command target differs')
    call = json.loads((directory / 'compiler.receipt.json').read_text())
    require(call == proof['compiler_invocation'] and call['exit_code'] == 0 and call['timed_out'] is False
            and call['seals'] == 15 and call['compiler_sha256'] == contract.COMPILER_SHA256
            and call['environment'] == {'PATH': ''} and len(call['pass_fds']) == 1
            and call['argv'] == ['/proc/self/fd/' + str(call['pass_fds'][0])]
            and call['timeout_seconds'] == 30 and math.isfinite(call['seconds']) and call['seconds'] >= 0,
            'Actual held/sealed native compiler execution differs')
    for name in ('stdin', 'stdout', 'stderr'):
        require(digest((directory / ('compiler.' + name + '.raw')).read_bytes()) == call[name + '_sha256'],
                'Raw native compiler stream omitted')
    require((directory / 'compiler.stdin.raw').read_bytes() == (directory / 'emitter.wire').read_bytes()
            and (directory / 'compiler.stdout.raw').read_bytes() == (directory / 'emitter.o').read_bytes()
            and not (directory / 'compiler.stderr.raw').read_bytes(), 'Actual native compiler byte relation differs')
    ld = str(Path('/usr/bin/ld').resolve(strict=True))
    link = json.loads((directory / 'emitter-link.receipt.json').read_text())
    argv = [ld, '-m', 'elf_x86_64', '-shared', '-z', 'defs', '-z', 'noexecstack', '-z', 'relro',
        '-z', 'now', '--build-id=none', '--hash-style=both', str(executed / 'emitter.o'), '-lc',
        '-o', str(executed / 'emitter-relinked.so')]
    require(link == proof['emitter_link'] and link['argv'] == argv and link['exit_code'] == 0
            and link['timed_out'] is False and link['timeout_seconds'] == 30
            and link['linker_sha256'] == proof['build_tools']['ld']['sha256']
            and (directory / 'emitter-relinked.so').read_bytes() == (directory / 'emitter.so').read_bytes()
            and not (directory / 'emitter-link.stdout.raw').read_bytes()
            and not (directory / 'emitter-link.stderr.raw').read_bytes(), 'Executed native emitter relink omitted')
    names = ['exact', 'empty', 'short', 'long', 'wrong', 'empty-output', 'short-output', 'invalid-before-capacity']
    require([row['name'] for row in proof['emitter_calls']] == names, 'Actual native emitter admission/refusal roster differs')
    for row in proof['emitter_calls']:
        at = directory / 'emitter-calls' / row['name']
        require(json.loads((at / 'receipt.json').read_text()) == row and row['status'] == 'returned'
                and row['process_exit_code'] == 0 and row['abi_status'] == 0, 'Actual emitter invocation did not return')
        before = [(at / (name + '.before.raw')).read_bytes() for name in ('request', 'output', 'scratch')]
        after = [(at / (name + '.after.raw')).read_bytes() for name in ('request', 'output', 'scratch')]
        if row['name'] == 'exact':
            require(before == [contract.REQUEST, b'\xa5' * (contract.OBJECT_BYTES + 17), b'retained-canary']
                    and after == [contract.REQUEST, raw + b'\xa5' * 17, b'retained-canary']
                    and row['value'] == contract.OBJECT_BYTES, 'Complete actual HIA-emitted object differs')
        else: require(before == after and row['value'] == 0xfffffffe, 'Emitter refusal modified caller spans')
    root = Path(proof['preflight']['cwd'])
    inputs = set()
    require(set(proof['artifacts']) == set(proof['native_links']) == {'shared', 'normal'},
            'Both actual native callable/ordinary products are required')
    for kind, name in (('shared', 'owner.so'), ('normal', 'owner.elf')):
        linked = (directory / name).read_bytes()
        relocated_text(raw, linked, contract.IMPORTS, contract.ENTRY, writer=True)
        expected_shape = contract.inspect_linked(linked, kind)
        require(proof['artifacts'][kind] == {'filename': name, **identity(directory / name), 'elf': expected_shape},
                'Native linked image or actual ELF protections/imports differ')
        argv = [ld, '-m', 'elf_x86_64', '-z', 'defs', '-z', 'noexecstack', '-z', 'relro', '-z', 'now',
            '--build-id=none', '--hash-style=both', '-Bsymbolic-functions',
            '--version-script=' + str(root / 'hia/platform/worker_journal_write/owned.map'),
            '-T', str(root / 'hia/platform/worker_journal_write/owner_sections.ld'), '-t']
        argv += ['-shared'] if kind == 'shared' else ['-e', '_start', '--dynamic-linker=' + contract.INTERPRETER]
        argv += [str(executed / 'owner.o'), '-lc', '-o', str(executed / name)]
        link = json.loads((directory / (kind + '-link.receipt.json')).read_text())
        traced = (directory / (kind + '-link.stdout.raw')).read_text().splitlines()
        require(link['argv'] == argv and link['exit_code'] == 0 and link['timed_out'] is False
                and link['timeout_seconds'] == 30 and link['linker_sha256'] == proof['build_tools']['ld']['sha256']
                and proof['native_links'][kind] == {**link, 'traced_inputs': traced}
                and traced[0] == str(executed / 'owner.o')
                and {Path(value).name for value in traced[1:]} ==
                    {'libc.so', 'libc.so.6', 'libc_nonshared.a', 'ld-linux-x86-64.so.2'}
                and not (directory / (kind + '-link.stderr.raw')).read_bytes(),
                'Exact native object/system-platform link invocation differs')
        inputs.update(traced[1:])
    require(set(proof['platform_inputs']) == inputs
            and {Path(name).name for name in inputs} == {'libc.so', 'libc.so.6', 'libc_nonshared.a', 'ld-linux-x86-64.so.2'},
            'Complete actual platform link boundary omitted')
    for name, row in proof['platform_inputs'].items():
        require(Path(name).is_absolute() and Path(row['resolved']).is_absolute()
                and identity(directory / row['retained']) == {key: row[key] for key in ('bytes', 'sha256')},
                'Actual linked libc/loader input bytes differ')


def provider(directory, proof, executed):
    directory, executed = Path(directory), Path(executed)
    require(proof['status'] == 'PASS' and proof['runtime_product_dependency'] is False
            and proof['successful_values_fabricated'] is False
            and proof['purpose'] == 'qualification-only transparent real SYS_getrandom forwarding'
            and proof['source_sha256'] == PROVIDER_SOURCE_SHA256
            and identity(directory / 'entropy_provider.c')['sha256'] == PROVIDER_SOURCE_SHA256
            and proof['object_sha256'] == identity(directory / 'provider.o')['sha256']
            and proof['image_sha256'] == identity(directory / 'entropy-provider.so')['sha256'],
            'Qualification-only entropy forwarding provider differs from reviewed real-syscall implementation')
    object_raw = (directory / 'provider.o').read_bytes()
    header, sections, symbols, _ = contract.elf(object_raw)
    body = sections['.text']['data']
    forward = bytes.fromhex('89d131c04889f24889febf3e010000e900000000')
    require(header[1] == 1 and body in (forward, b'\xf3\x0f\x1e\xfa' + forward)
            and sections['.text']['flags'] == 6
            and all(not row['bytes'] or name in ('.text', '.eh_frame', '.note.gnu.property')
                    for name, row in sections.items() if row['flags'] & 2),
            'Provider object must only shuffle the original arguments and tail-call real SYS_getrandom')
    syms = symbols('.symtab')
    require({row['name'] for row in syms if row['section'] == 0 and row['name']} == {'syscall'}
            and {row['name'] for row in syms if row['section'] and row['info'] >> 4 == 1} == {'getrandom'},
            'Provider object exposes a fabricated-return or host-business dependency')
    relocations = list(struct.iter_unpack('<QQq', sections['.rela.text']['data']))
    require(len(relocations) == 1 and relocations[0][0] == len(body) - 4
            and relocations[0][1] & 0xffffffff == 4 and relocations[0][2] == -4
            and syms[relocations[0][1] >> 32]['name'] == 'syscall',
            'Provider real-kernel tail-call relocation differs')
    image = (directory / 'entropy-provider.so').read_bytes()
    linked = relocated_text(object_raw, image, {'syscall'}, 'getrandom', writer=False)
    header, _, symbols, string = contract.elf(image)
    programs = [struct.unpack_from('<IIQQQQQQ', image, header[5] + 56 * index) for index in range(header[10])]
    require(header[1] == 3 and header[4] == 0 and header[9] == 56
            and all(row[1] in (4, 5, 6) for row in programs if row[0] == 1)
            and [row[1] for row in programs if row[0] == 0x6474e551] == [6]
            and not any(row[0] == 3 for row in programs), 'Provider image has unexpected executable permissions/entry')
    relro = [row for row in programs if row[0] == 0x6474e552]
    require(len(relro) == 1 and relro[0][1] == 4, 'Actual provider platform GOT lacks GNU RELRO')
    dynamic = list(struct.iter_unpack('<QQ', linked['.dynamic']['data']))
    require([string(linked['.dynstr']['data'], value) for tag, value in dynamic if tag == 1] == ['libc.so.6']
            and not any(tag in (15, 22, 29) for tag, _ in dynamic)
            and not any(tag in (12, 13, 25, 26) and value for tag, value in dynamic)
            and any(tag == 30 and value & 8 for tag, value in dynamic)
            and any(tag == 0x6ffffffb and value & 1 for tag, value in dynamic),
            'Provider added an unbound loader search, constructor or lazy platform dependency')
    dy = symbols('.dynsym')
    require({row['name'] for row in dy if row['section'] == 0 and row['name']} == {'syscall'}
            and {row['name'] for row in dy if row['section'] and row['info'] >> 4 == 1} == {'getrandom'},
            'Actual provider dynamic callable boundary differs')
    for row in linked.values():
        if row['type'] not in (4, 9): continue
        require(row['type'] == 4 and row['entry_bytes'] == 24, 'Unexpected provider runtime relocation')
        for address, info, addend in struct.iter_unpack('<QQq', row['data']):
            require(info & 0xffffffff == 7 and dy[info >> 32]['name'] == 'syscall' and addend == 0
                    and relro[0][3] <= address and address + 8 <= relro[0][3] + relro[0][6],
                    'Provider actual kernel-call binding escapes the protected GOT')
    require(set(proof['tools']) == {'cc', 'ld', 'nm', 'readelf', 'objdump'}, 'Provider construction tools omitted')
    for name, row in proof['tools'].items():
        require(identity(directory / 'tools' / name)['sha256'] == row['sha256'], 'Actual provider tool bytes differ')
    tool = {name: row['path'] for name, row in proof['tools'].items()}
    commands = [
        ('compile', [tool['cc'], '-c', '-fPIC', '-O2', '-Wall', '-Wextra', '-Werror',
                     str(executed / 'entropy_provider.c'), '-o', str(executed / 'provider.o')]),
        ('link', [tool['ld'], '-m', 'elf_x86_64', '-shared', '-z', 'defs', '-z', 'noexecstack',
            '-z', 'relro', '-z', 'now', '--build-id=none', '-t', str(executed / 'provider.o'),
            '-lc', '-o', str(executed / 'entropy-provider.so')]),
        ('symbols', [tool['nm'], '-D', str(executed / 'entropy-provider.so')]),
        ('instructions', [tool['objdump'], '-dr', '-Mintel', str(executed / 'provider.o')]),
        ('headers', [tool['readelf'], '-lWd', str(executed / 'entropy-provider.so')]),
    ]
    require(len(proof['commands']) == len(commands), 'Actual provider construction commands omitted')
    for recorded, (name, argv) in zip(proof['commands'], commands):
        row = json.loads((directory / (name + '.command.json')).read_text())
        require(row == recorded and row['label'] == name and row['argv'] == argv and row['exit_code'] == 0
                and row['timed_out'] is False and row['timeout_seconds'] == 30
                and row['seconds'] >= 0 and math.isfinite(row['seconds'])
                and row['environment'] == {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'},
                'Actual transparent provider command differs')
        for stream in ('stdout', 'stderr'):
            require(identity(directory / (name + '.' + stream + '.raw'))['sha256'] == row[stream + '_sha256'],
                    'Actual provider raw command stream omitted')
        require(not (directory / (name + '.stderr.raw')).read_bytes(), 'Provider construction emitted diagnostics')
    syms = (directory / 'symbols.stdout.raw').read_text().splitlines()
    require([line.split()[-1] for line in syms if ' T ' in line] == ['getrandom']
            and [line.split()[-1].split('@')[0] for line in syms if ' U ' in line] == ['syscall'],
            'Provider export/platform boundary differs')
    traced = (directory / 'link.stdout.raw').read_text().splitlines()
    require(traced[0] == str(executed / 'provider.o') and set(traced[1:]) == set(proof['platform_inputs'])
            and {Path(value).name for value in traced[1:]} ==
                {'libc.so', 'libc.so.6', 'libc_nonshared.a', 'ld-linux-x86-64.so.2'},
            'Actual entropy provider platform linker trace omitted')
    for row in proof['platform_inputs'].values():
        require(identity(directory / row['retained']) == {key: row[key] for key in ('bytes', 'sha256')},
                'Retained provider platform dependency differs')


def expected_directory(scenario, statuses):
    old, new = b'old-original-destination\n', b'new-journal-payload-data\n'
    out = {}
    for index, status in enumerate(statuses):
        data = new if status == 0 or scenario in ('named-second-eio', 'parent-open-eacces', 'parent-sync-eio') else old
        if scenario == 'empty-data': data = b''
        if scenario == 'named-second-replaced':
            data = b'actual-new-inode\n'
            out['journal0.retained'] = (stat.S_IFREG | 0o600, new)
        out['journal' + str(index)] = (stat.S_IFREG | 0o600, data)
    if scenario == 'open-collision': out['.journal0.<entropy>.tmp'] = (stat.S_IFREG | 0o600, b'actual-competing-file\n')
    if scenario == 'cleanup-error-suppressed': out['.journal0.<entropy>.tmp'] = (stat.S_IFREG | 0o600, b'')
    if scenario.startswith('named-first-') and scenario in ('named-first-replaced', 'named-first-directory', 'named-first-directory-fd-eio'):
        out['.journal0.<entropy>.tmp.retained'] = (stat.S_IFREG | 0o600, new)
        if 'directory' in scenario: out['.journal0.<entropy>.tmp'] = (stat.S_IFDIR | 0o700, None)
    return out


def verify_order(report, scenario):
    """Independent semantic constraints supplement the complete pairwise trace."""
    for end in report['ended_calls']:
        phase = end['call']; status = end['status']
        events = [row for row in report['events'] if row['phase'] == phase]
        positions = {id(row): index for index, row in enumerate(events)}
        def where(number, predicate=lambda row: True):
            return [row for row in events if row['number'] == number and predicate(row)]
        renames = where(82)
        unlinks = where(87)
        closes = where(3, lambda row: row['fd'] is not None)
        parent_closes = [row for row in closes if stat.S_ISDIR(row['fd']['mode'])]
        file_closes = [row for row in closes if stat.S_ISREG(row['fd']['mode'])]
        parent_syncs = where(74, lambda row: row['fd'] is not None and stat.S_ISDIR(row['fd']['mode']))
        file_syncs = where(74, lambda row: row['fd'] is not None and stat.S_ISREG(row['fd']['mode']))
        temporary_opens = where(257, lambda row: row['path_hex'] is not None and bytes.fromhex(row['path_hex']).endswith(b'.tmp'))
        for row in temporary_opens:
            require(row['args'][2] == 0xa00c1 and row['args'][3] == 0o600,
                    'Temporary file admission flags differ from original create_new write-only mode')
        for row in parent_closes:
            require(parent_syncs and positions[id(row)] > positions[id(parent_syncs[-1])],
                    'Parent close preceded its actual sync attempt')
        if parent_closes and file_closes:
            require(positions[id(parent_closes[-1])] < positions[id(file_closes[-1])],
                    'Temporary file dropped before the parent descriptor')
        if renames:
            require(len(renames) == 1 and file_syncs and file_syncs[-1]['errno'] == 0
                    and positions[id(file_syncs[-1])] < positions[id(renames[0])],
                    'Rename retry or file durability ordering differs')
            before = events[:positions[id(renames[0])]]
            named = [row for row in before if row['number'] == 332 and row['args'][2] == 0x100]
            opened = [row for row in before if row['number'] == 332 and row['args'][2] == 0x1000]
            require(named and opened and positions[id(named[-1])] < positions[id(opened[-1])] < positions[id(renames[0])],
                    'First named metadata/descriptor check ordering differs')
        if parent_syncs:
            require(renames and renames[0]['errno'] == 0, 'Parent durability preceded successful rename')
            last_named = [row for row in events if row['number'] == 332 and row['args'][2] == 0x100]
            last_opened = [row for row in events if row['number'] == 332 and row['args'][2] == 0x1000]
            require(len(last_named) == 2 and len(last_opened) == 2
                    and positions[id(renames[0])] < positions[id(last_named[-1])] < positions[id(last_opened[-1])]
                    < positions[id(parent_syncs[0])], 'Second named check or parent durability ordering differs')
        for row in unlinks:
            require(status != 0 and len(unlinks) == 1 and file_closes
                    and positions[id(row)] < positions[id(file_closes[-1])]
                    and bytes.fromhex(row['path_hex']).endswith(b'.tmp'),
                    'Error-only old-temporary cleanup/drop ordering differs')
            if parent_closes:
                require(positions[id(parent_closes[-1])] < positions[id(row)],
                        'Cleanup ran before the parent descriptor drop')
        if status == 0:
            require(not unlinks and len(renames) == 1 and len(parent_closes) == len(file_closes) == 1,
                    'Successful atomic replacement omitted original descriptor lifetime')
        if status >> 32 in (7, 8) or scenario == 'filename-before-entropy':
            require(not temporary_opens and not renames and not unlinks, 'Earlier entropy/path error changed the filesystem')
        for row in closes:
            if row['fd']['path_hex'] == b'/dev/random'.hex(): continue
            index = positions[id(row)]
            require(index > 0 and events[index-1]['number'] == 72
                    and events[index-1]['args'][0] == row['args'][0]
                    and events[index-1]['args'][1] == 1,
                    'Original debug checked-close guard or non-retried close omitted')


def case(directory, scenario, executed, python, artifacts, hashes, native_proof, provider_proof, provider_path):
    directory, executed = Path(directory), Path(executed)
    pair, platforms = {}, {}
    for backend in ('original', 'native'):
        at, ran = directory / backend, executed / backend
        report = json.loads((at / 'report.json').read_text())
        raw = (at / 'stdout.raw').read_bytes(); stderr = (at / 'stderr.raw').read_bytes()
        result = json.loads(raw)
        statuses = observe.EXPECTED_STATUSES[scenario]
        required = observe.REQUIRED_INJECTIONS.get(scenario, set())
        require(report['schema'] == 'trnm.worker-journal-write-notify.v1' and report['scenario'] == scenario
                and report['backend'] == backend and report['exit_code'] == 0 and report['timed_out'] is False
                and report['seconds'] >= 0 and math.isfinite(report['seconds'])
                and report['artifact_sha256'] == hashes[backend]
                and report['stdout_sha256'] == digest(raw) and report['stderr_sha256'] == digest(stderr)
                and not stderr and report['successful_io_fabricated'] is False
                and report['required_injections'] == sorted(required) and report['control_reached'] is True
                and report['injections'] == {name: 1 for name in sorted(required)}
                and result['statuses'] == statuses and [row['status'] for row in report['ended_calls']] == statuses,
                'Actual original/native statuses, entropy control reach or kernel evidence differ: ' + scenario)
        argv = report['argv']
        require(len(argv) == 7 and argv[:4] == [str(python), '-B', str(HERE / 'observe.py'), '--child']
                and argv[4].isdecimal() and int(argv[4]) > 2
                and argv[5:] == [str(artifacts[backend]), str(ran / 'config.json')],
                'Actual sealed-artifact observer command differs')
        calls = []
        for index in range(len(statuses)):
            path = bytes(str(ran / 'fixture' / ('journal' + str(index))), 'utf-8')
            data = b'' if scenario == 'empty-data' else b'new-journal-payload-data\n'
            if scenario == 'filename-before-entropy': path = b'/'
            if scenario == 'nul-after-entropy': path += b'\0bad'
            calls.append({'path_hex': path.hex(), 'data_hex': data.hex()})
        require(json.loads((at / 'config.json').read_text()) == {'backend': backend,
            'scenario': scenario, 'calls': calls, 'artifact_sha256': hashes[backend]},
            'Exact original/native ABI input config differs')
        messages = []
        for index, status in enumerate(statuses):
            messages += [(b'B' + struct.pack('<I', index)).hex(), (b'E' + struct.pack('<IQ', index, status)).hex()]
        messages += [b'D'.hex()]
        require(report['messages'] == messages and [row['call'] for row in report['ended_calls']] == list(range(len(statuses))),
                'Actual operation boundaries or returned status evidence omitted')
        runtime = result['runtime']
        platforms[backend] = {'version': runtime['libc_version'], 'sha256': runtime['libc_sha256']}
        libc = [row for name, row in native_proof['platform_inputs'].items() if Path(name).name == 'libc.so.6']
        require(len(libc) == 1 and runtime['libc_sha256'] == libc[0]['sha256']
                and re.fullmatch(r'[0-9]+\.[0-9]+', runtime['libc_version']) is not None
                and runtime['image_seals'] == 15 and runtime['image_sha256'] == hashes[backend]
                and runtime['callable_address'] > 0 and runtime['getrandom_address'] > 0,
                'Actual loaded immutable artifact/platform libc differs')
        mappings = [row.split() for row in runtime['runtime_maps'] if '/memfd:trnm-journal-write-' in row]
        require(mappings and all(row[1] in ('r--p', 'r-xp', 'rw-p') for row in mappings)
                and any(row[1] == 'r-xp' and int(row[0].split('-')[0], 16) <= runtime['callable_address']
                    < int(row[0].split('-')[1], 16) for row in mappings),
                'Actual callable mapping is absent or writable/executable')
        if provider_proof:
            require(report['platform_provider'] == {'path': str(provider_path),
                'sha256': provider_proof['image_sha256'],
                'behavior': 'transparent real SYS_getrandom forwarding; no fabricated return'}
                and runtime['provider_sha256'] == provider_proof['image_sha256']
                and runtime['getrandom_provider'] == str(provider_path) and runtime['symbol'] == 'getrandom'
                and runtime['provider_symbol_address'] == runtime['getrandom_address'],
                'Actual transparent provider loading or symbol resolution differs')
        else:
            require(report['platform_provider'] is None and runtime['provider_sha256'] == runtime['libc_sha256'],
                    'Default actual libc path was replaced with the error-control provider')
        rows = [(0x20, 0, 0, 4), (0x15, 1, 0, 0xc000003e), (6, 0, 0, 0x80000000), (0x20, 0, 0, 0)]
        for number in sorted(observe.NR): rows += [(0x15, 0, 1, number), (6, 0, 0, 0x7fc00000)]
        rows += [(6, 0, 0, 0x7fff0000)]
        require(report['filter_hex'] == b''.join(struct.pack('<HBBI', *row) for row in rows).hex(),
                'Actual owned-child kernel filter differs')
        pids, ids = set(), set()
        for event in report['events']:
            incoming, response = bytes.fromhex(event['request_hex']), bytes.fromhex(event['response_hex'])
            require(len(incoming) == 80 and len(response) == 24, 'Incomplete raw kernel request/response')
            ident, pid, flags, number, arch, ip, *args = struct.unpack('<QIIiIQ6Q', incoming)
            error = event['errno']; pids.add(pid)
            require(ident not in ids and pid > 0 and flags == 0 and arch == 0xc000003e and ip > 0
                    and number in observe.NR and event['number'] == number and event['name'] == observe.NR[number]
                    and event['args'] == args and type(event['phase']) is int and -1 <= event['phase'] <= len(statuses)
                    and type(error) is int and 0 <= error <= 4095
                    and response == struct.pack('<QqiI', ident, 0, -error, 0 if error else 1)
                    and event['continue_actual_io'] == (error == 0),
                    'Raw kernel control fabricated success, altered ABI data or replayed a request')
            ids.add(ident)
            if number == 202:
                require(event['futex_word_before'] >= -1 and args[1] == 129 and args[2] == 0x7fffffff,
                        'Actual fallback publication/wake state differs')
            if number == 7:
                poll = event['pollfd_before']
                require(args[1] == 1 and args[2] & 0xffffffff == 0xffffffff
                        and poll['events'] == 1 and poll['revents'] == 0
                        and poll['actual_fd']['path_hex'] == b'/dev/random'.hex(),
                        'Original actual random-device readiness wait omitted')
        require(len(pids) == 1, 'Kernel observations escaped the owned single-thread child')
        normalized = observe.comparable(report)
        expected = expected_directory(scenario, statuses)
        actual = {}
        for row in normalized['directory']:
            name = bytes.fromhex(row['name_hex']).decode('ascii')
            data = bytes.fromhex(row['data_hex']) if row['data_hex'] is not None else None
            require(data is None or row['bytes'] == len(data), 'Actual final file extent/content differs')
            actual[name] = (row['mode'], data)
        require(actual == expected, 'Actual durable destination/old temporary cleanup differs from original semantics')
        for index, row in enumerate(normalized['fds']):
            expected_fds = []
            fallback = scenario in ('cold-enosys', 'cold-eperm') or scenario.startswith('fallback-')
            if fallback and not (scenario == 'fallback-init-eacces-retry' and index == 0):
                expected_fds.append({'name': b'/dev/urandom'.hex(), 'mode': stat.S_IFCHR, 'bytes': 0})
            if scenario == 'temporary-close-eio':
                expected_fds.append({'name': b'journal0'.hex(), 'mode': stat.S_IFREG, 'bytes': len(b'new-journal-payload-data\n')})
            if scenario == 'parent-close-eio':
                require(len(row['fds']) == 1 and row['fds'][0]['name'] == b'<directory>'.hex()
                        and row['fds'][0]['mode'] == stat.S_IFDIR, 'Suppressed parent close errno lifetime differs')
            else:
                require(row['fds'] == sorted(expected_fds, key=lambda item: json.dumps(item, sort_keys=True)),
                        'Actual cached entropy or temporary descriptor lifetime differs')
        if scenario == 'write-short-efbig':
            writes = [row for row in report['events'] if row['phase'] == 0 and row['number'] == 1
                      and row['fd'] and stat.S_ISREG(row['fd']['mode'])]
            require(len(writes) == 2 and [row['args'][2] for row in writes] == [25, 18]
                    and writes[1]['fd']['size'] == 7 and all(row['continue_actual_io'] for row in writes),
                    'Actual kernel short-write progress/limit refusal was replaced with a fabricated return')
        verify_order(report, scenario)
        pair[backend] = normalized
    require(platforms['original'] == platforms['native'], 'Actual original/native libc platform differs')
    require(pair['original'] == pair['native'], 'Exact ordered original/native kernel behavior differs: ' + scenario)
    return {'name': scenario, 'same_original_result': True, **pair}
