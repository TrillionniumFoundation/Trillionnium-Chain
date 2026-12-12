"""Actual original/native atomic replacement, transport, consumers and evidence gate."""
from pathlib import Path
import argparse
import ast
import errno
import json
import os
import shutil
import stat
import struct
import sys

from hia.platform.build import new_output
from hia.platform.worker_journal_file.observe import notify_transport
from hia.platform.worker_journal_file.qualify import kernel_stdout_sink
from hia.platform.worker_journal_write import contract, observe, verification
from hia.platform.worker_journal_write.build import build
from hia.platform.worker_journal_write.original import (
    ROOT, HERE, ORIGINAL, compile_original, digest, execute, identity, require, save,
)
from hia.platform.worker_journal_write.qualification.build_provider import build as build_provider
from hia.tools.ml_dsa_original import boundary_inputs, check_environment

FLAGS = ('runtime_host_language', 'runtime_host_business_proxy', 'whole_worker_native',
         'whole_journal_native', 'rust_retired', 'production_activation',
         'exact_allocator_unwind_parity', 'fabricated_successful_kernel_io')
DEFAULT_CASES = ('success', 'empty-data', 'filename-before-entropy', 'nul-after-entropy')
TRANSPORT = ('stdin-eintr-first', 'stdin-eintr-after-byte', 'stdin-ebadf-first',
             'stdin-ebadf-after-byte', 'stdout-ebadf')
CLOSED = {'closed-stdin': (0,), 'closed-stdout': (1,), 'closed-stderr': (2,),
          'closed-stdin-stdout': (0, 1), 'closed-stdin-stderr': (0, 2),
          'closed-stdout-stderr': (1, 2), 'closed-all': (0, 1, 2)}
PROTOCOLS = ('ordinary', 'empty-data', 'raw-unix-name', 'large-input',
             'filename-empty', 'filename-root', 'filename-dotdot', 'embedded-nul',
             'destination-directory', 'destination-symlink', 'destination-readonly',
             'destination-hardlink', 'trailing-slash', 'trailing-dot',
             'repeated-separator', 'parent-dot-component', 'empty', 'unknown',
             'reserved', 'partial-header', 'partial-path', 'partial-data', 'extra-argument',
             'path-length-u64max', 'path-length-highbit', 'data-length-u64max',
             'data-length-highbit', 'readerless-stdout', 'stdout-enospc', 'stdin-directory',
             *CLOSED, *TRANSPORT)
CALLER_OUTPUT = (b'PASS abi_guards=4 filename=1 nul=1 bytes=67108865 raw_path=1 '
                 b'read_only_input=1 canaries=1 replacement=1 empty=1 closed_stdout=1 '
                 b'signal_unchanged=1\n')
MUTATIONS = ('missing-original-binary', 'missing-original-library', 'changed-original-body',
             'forged-rust-version', 'changed-lock-graph', 'omitted-target-dependency', 'changed-getrandom-backend',
             'missing-native-object', 'changed-native-image', 'missing-held-compiler',
             'missing-emitter-call', 'correlated-compiler-wire', 'correlated-compiler-object',
             'missing-native-link-argument', 'correlated-linked-body', 'correlated-linked-platform-target',
             'changed-platform-library',
             'missing-provider-source', 'forged-provider-business-return',
             'empty-case-roster', 'correlated-wrong-semantic-result',
             'unreached-entropy-control', 'fabricated-successful-kernel-io',
             'changed-close-order', 'missing-protocol-stream', 'missing-c-consumer',
             'changed-current-source', 'empty-repository-source-roster',
             'false-retirement')


def source_paths():
    names = {'hia/platform/worker_journal_write/' + name for name in contract.OWN_FILES}
    names.update('hia/' + name for name in contract.BUILD_INPUTS)
    names.update(contract.ROOT_INPUTS)
    names.update(boundary_inputs(ROOT))
    names.update(('hia/tests/test_worker_journal_write.py', 'hia/components.json',
                  'trillionnium/Cargo.lock', 'tests/fuzz/Cargo.lock',
                  'rust-toolchain.toml', ORIGINAL.relative_to(ROOT).as_posix()))
    visited = set()
    while True:
        pending = sorted(name for name in names - visited if name.endswith('.py'))
        if not pending:
            return tuple(sorted(names))
        for name in pending:
            visited.add(name)
            for node in ast.walk(ast.parse((ROOT / name).read_bytes())):
                modules = ([item.name for item in node.names] if isinstance(node, ast.Import) else
                    [node.module, *(node.module + '.' + item.name for item in node.names)]
                    if isinstance(node, ast.ImportFrom) and node.module and node.level == 0 else [])
                for module in modules:
                    if module.startswith('hia.'):
                        for relative in (module.replace('.', '/') + '.py',
                                         module.replace('.', '/') + '/__init__.py'):
                            if (ROOT / relative).is_file():
                                names.add(relative)


def sources():
    return {name: identity(ROOT / name) for name in source_paths()}


def retained(directory):
    rows = {}
    for path in sorted(Path(directory).rglob('*')):
        name = path.relative_to(directory).as_posix()
        parts = Path(name).parts
        if name == 'qualification.json' or parts[0] == 'negative-controls':
            continue
        if 'fixture' in parts or 'actual-owned-fixtures' in parts:
            continue
        require(not path.is_symlink(), 'Evidence may not follow a mutable symlink: ' + name)
        if path.is_file():
            rows[name] = identity(path)
    return rows


def response(status=0):
    return b'WJWRITE1' + struct.pack('<3Q', status, 0, 0)


def protocol_spec(name, directory):
    root = os.fsencode(Path(directory) / 'fixture')
    leaf = b'raw-\xff-journal' if name == 'raw-unix-name' else b'journal'
    path = root + b'/' + leaf
    old, new = b'original-destination\n', b'new-durable-journal\n'
    contents = bytes((index * 37 + 11) & 255 for index in range(65537)) if name == 'large-input' else new
    if name == 'empty-data': contents = b''
    def frame(p, data, op=1, reserved=0):
        return struct.pack('<4Q', op, len(p), len(data), reserved) + p + data
    payload, code, stdout = frame(path, contents), 0, response()
    changed = True
    if name == 'ordinary':
        payload += frame(path, b'last-durable-value\n')
        contents = b'last-durable-value\n'
        stdout += response()
    if name in ('filename-empty', 'filename-root', 'filename-dotdot'):
        selected = {'filename-empty': b'', 'filename-root': b'/', 'filename-dotdot': b'..'}[name]
        payload, stdout, changed = frame(selected, contents), response(3 << 32 | 11), False
    elif name == 'embedded-nul':
        payload, stdout, changed = frame(path + b'\0bad', contents), response(3 << 32 | 6), False
    elif name == 'destination-directory':
        stdout, changed = response(1 << 32 | errno.EISDIR), False
    elif name in ('trailing-slash', 'trailing-dot'):
        payload = frame(path + (b'/' if name == 'trailing-slash' else b'/.'), contents)
        stdout, changed = response(1 << 32 | errno.ENOTDIR), False
    elif name in ('repeated-separator', 'parent-dot-component'):
        payload = frame(root + (b'//' if name == 'repeated-separator' else b'/./') + leaf, contents)
    elif name == 'empty':
        payload, stdout, changed = b'', b'', False
    elif name in ('unknown', 'reserved', 'partial-header', 'partial-path', 'partial-data', 'extra-argument'):
        payload = (frame(path, contents, op=2) if name == 'unknown' else
                   frame(path, contents, reserved=1) if name == 'reserved' else
                   payload[:31] if name == 'partial-header' else
                   payload[:32 + len(path) - 1] if name == 'partial-path' else
                   payload[:-1] if name == 'partial-data' else payload)
        code, stdout, changed = 64, b'', False
    elif name.startswith(('path-length-', 'data-length-')):
        huge = (1 << 64) - 1 if name.endswith('u64max') else 1 << 63
        payload = (struct.pack('<4Q', 1, huge, 0, 0) if name.startswith('path-') else
                   struct.pack('<4Q', 1, len(path), huge, 0) + path)
        code, stdout, changed = 71, b'', False
    elif name in ('readerless-stdout', 'stdout-enospc'):
        code, stdout = 71, b''
    elif name == 'stdin-directory':
        payload, code, stdout, changed = b'', 64, b'', False
    elif name in CLOSED:
        changed = 0 not in CLOSED[name]
        stdout = response() if changed and 1 not in CLOSED[name] else b''
    elif name in TRANSPORT:
        if name in ('stdin-eintr-first', 'stdin-ebadf-after-byte'):
            code, stdout, changed = 64, b'', False
        elif name == 'stdin-ebadf-first':
            stdout, changed = b'', False
        elif name == 'stdout-ebadf':
            stdout = b''
    file = lambda data, mode=0o600, links=1: {'kind': 'file', 'mode': mode, 'links': links, 'data_hex': data.hex()}
    before = {leaf.hex(): file(old, 0o444 if name == 'destination-readonly' else 0o600)}
    if name == 'destination-directory':
        before[leaf.hex()] = {'kind': 'directory', 'mode': 0o700}
    elif name == 'destination-symlink':
        before = {leaf.hex(): {'kind': 'symlink', 'target_hex': b'target'.hex()}, b'target'.hex(): file(old)}
    elif name == 'destination-hardlink':
        before = {leaf.hex(): file(old, links=2), b'other-link'.hex(): file(old, links=2)}
    after = dict(before)
    if changed:
        after[leaf.hex()] = file(contents)
        if name == 'destination-hardlink': after[b'other-link'.hex()] = file(old)
    return {'payload': payload, 'exit_code': code, 'stdout': stdout, 'before': before,
            'after': after, 'argv_tail': ['unexpected'] if name == 'extra-argument' else []}


def fixture_create(directory, facts):
    directory.mkdir(mode=0o700)
    for name, row in facts.items():
        path = os.fsencode(directory) + b'/' + bytes.fromhex(name)
        if row['kind'] == 'directory': os.mkdir(path, row['mode'])
        elif row['kind'] == 'symlink': os.symlink(bytes.fromhex(row['target_hex']), path)
        elif bytes.fromhex(name) == b'other-link':
            os.link(os.fsencode(directory) + b'/journal', path)
        else:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, row['mode'])
            try:
                # The private fixture owns its admission mode. A host umask
                # must not silently replace the intended read-only control.
                os.fchmod(fd, row['mode'])
                raw = bytes.fromhex(row['data_hex'])
                require(os.write(fd, raw) == len(raw), 'Short private fixture initialization')
            finally: os.close(fd)


def fixture_facts(directory):
    result = {}
    for path in sorted(directory.iterdir()):
        value = path.lstat()
        if stat.S_ISLNK(value.st_mode):
            row = {'kind': 'symlink', 'target_hex': os.readlink(os.fsencode(path)).hex()}
        elif stat.S_ISDIR(value.st_mode):
            row = {'kind': 'directory', 'mode': stat.S_IMODE(value.st_mode)}
        else:
            require(stat.S_ISREG(value.st_mode), 'Unexpected transport fixture type')
            row = {'kind': 'file', 'mode': stat.S_IMODE(value.st_mode), 'links': value.st_nlink,
                   'data_hex': path.read_bytes().hex()}
        result[os.fsencode(path.name).hex()] = row
    return result


def verify_transport(name, receipt, payload):
    detail = receipt['notification_control']
    nr, fd = (1, 1) if name.startswith('stdout') else (0, 0)
    rows = [(0x20, 0, 0, 0), (0x15, 0, 3, nr), (0x20, 0, 0, 16),
            (0x15, 0, 1, fd), (6, 0, 0, 0x7fc00000), (6, 0, 0, 0x7fff0000)]
    profiles = {'stdin-eintr-first': [(errno.EINTR, 8192)],
        'stdin-eintr-after-byte': [(0, 8192), (errno.EINTR, 8192), (0, 8192), (0, 8192)],
        'stdin-ebadf-first': [(errno.EBADF, 8192)],
        'stdin-ebadf-after-byte': [(0, 8192), (errno.EBADF, 8192)],
        'stdout-ebadf': [(errno.EBADF, 32)]}
    partial = name.endswith('after-byte')
    require(detail['name'] == name and detail['successful_io_fabricated'] is False
            and detail['filter_hex'] == b''.join(struct.pack('<HBBI', *row) for row in rows).hex()
            and detail['stdin_writes_hex'] == [part.hex() for part in
                 ([payload[:1], payload[1:]] if partial else [payload])]
            and detail['tail_delivery'] in (('written', 'reader-exited') if partial else ('not-applicable',))
            and receipt['environment'] == {'PATH': ''} and receipt['restore_signals'] is True
            and len(detail['events']) == len(profiles[name]), 'Actual ordinary notification profile differs')
    for index, (event, (error, count)) in enumerate(zip(detail['events'], profiles[name]), 1):
        incoming = bytes.fromhex(event['request_hex'])
        require(len(incoming) == 80, 'Incomplete raw transport notification')
        ident, pid, flags, number, arch, ip, *args = struct.unpack('<QIIiIQ6Q', incoming)
        require(pid == detail['pid'] and pid > 0 and flags == 0 and number == nr
                and arch == 0xc000003e and ip > 0 and args[0] == fd and args[1] > 0 and args[2] == count
                and bytes.fromhex(event['response_hex']) == struct.pack('<QqiI', ident, 0, -error, 0 if error else 1)
                and event == {'request_hex': incoming.hex(),
                    'response_hex': struct.pack('<QqiI', ident, 0, -error, 0 if error else 1).hex(),
                    'ordinal': index, 'errno': error, 'continue_actual_io': not bool(error),
                    'syscall': nr, 'requested_bytes': count},
                'Transport control fabricated success or changed the original request')


def run_protocols(directory, artifacts):
    directory.mkdir(parents=True)
    rows = []
    for name in PROTOCOLS:
        for backend in ('original', 'native'):
            at = directory / name / backend
            at.mkdir(parents=True)
            spec = protocol_spec(name, at)
            fixture_create(at / 'fixture', spec['before'])
            before = fixture_facts(at / 'fixture')
            require(before == spec['before'], 'Actual private protocol fixture does not match its declared control')
            writer, sink = kernel_stdout_sink(name) if name in ('readerless-stdout', 'stdout-enospc') else (None, None)
            reader, source = None, None
            if name == 'stdin-directory':
                reader = os.open(at / 'fixture', os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
                require(stat.S_ISDIR(os.fstat(reader).st_mode), 'Real directory stdin control absent')
                source = {'kind': 'actual-directory-descriptor', 'kernel_type': 'DIRECTORY', 'access_mode': os.O_RDONLY}
            try:
                if name in TRANSPORT:
                    receipt, stdout, stderr = notify_transport(artifacts[backend], spec['payload'], name, at, 'run')
                    verify_transport(name, receipt, spec['payload'])
                else:
                    receipt, stdout, stderr = execute([artifacts[backend], *spec['argv_tail']], at, 'run',
                        stdin=spec['payload'], timeout=10, env={'PATH': ''}, stdout_fd=writer,
                        stdout_sink=sink, stdin_fd=reader, stdin_source=source,
                        closed_standard_fds=CLOSED.get(name, ()))
            finally:
                if reader is not None: os.close(reader)
                if writer is not None: os.close(writer)
            after = fixture_facts(at / 'fixture')
            save(at / 'fixture.json', {'before': before, 'after': after})
            require(after == spec['after'],
                    'Ordinary process changed actual filesystem behavior: ' + name + ':' + backend)
            require(receipt['exit_code'] == spec['exit_code'] and not receipt['timed_out']
                    and stdout == spec['stdout'] and not stderr,
                    'Original/native ordinary process outcome differs: ' + name + ':' + backend)
        rows.append({'name': name, 'exit_code': spec['exit_code'], 'stdout_hex': spec['stdout'].hex(),
                     'same_original_result': True, 'actual_filesystem_checked': True})
    proof = {'status': 'PASS', 'controls': len(rows), 'rows': rows}
    save(directory / 'report.json', proof)
    return proof


def verify_protocols(directory, proof, executed, artifacts):
    require(proof == json.loads((directory / 'report.json').read_text()) and proof['status'] == 'PASS'
            and proof['controls'] == len(PROTOCOLS) and [row['name'] for row in proof['rows']] == list(PROTOCOLS),
            'Complete ordinary process controls omitted')
    for summary in proof['rows']:
        name = summary['name']
        for backend in ('original', 'native'):
            at = directory / name / backend
            spec = protocol_spec(name, executed / name / backend)
            row, streams = verification.command(at, 'run', [artifacts[backend], *spec['argv_tail']], spec['exit_code'])
            require(streams == {'stdin': spec['payload'], 'stdout': spec['stdout'], 'stderr': b''}
                    and json.loads((at / 'fixture.json').read_text()) == {'before': spec['before'], 'after': spec['after']},
                    'Exact original/native transport or filesystem effects omitted')
            require(row.get('closed_standard_fds_before_exec', []) == list(CLOSED.get(name, ())),
                    'Actual standard-FD closure differs')
            if name in CLOSED: require(row['restore_signals'] is True, 'Original exec signal restoration omitted')
            if name in ('readerless-stdout', 'stdout-enospc'):
                expected = ({'kind': 'actual-readerless-pipe', 'reader_closed_before_exec': True,
                    'kernel_type': 'FIFO', 'access_mode': os.O_WRONLY} if name == 'readerless-stdout' else
                    {'kind': 'actual-linux-full-device', 'path': '/dev/full', 'device': [1, 7],
                     'kernel_type': 'CHAR', 'access_mode': os.O_WRONLY})
                require(row['stdout_sink'] == expected and row['restore_signals'] is True
                        and row['stdout_was_captured'] is False
                        and row['empty_stdout_raw_is_capture_placeholder'] is True,
                        'Real kernel output refusal omitted')
            else: require('stdout_sink' not in row, 'Unexpected output redirection')
            if name == 'stdin-directory':
                require(row['stdin_source'] == {'kind': 'actual-directory-descriptor',
                    'kernel_type': 'DIRECTORY', 'access_mode': os.O_RDONLY}
                    and row['empty_stdin_raw_is_capture_placeholder'] is True,
                    'Real directory stdin error omitted')
            else: require('stdin_source' not in row, 'Unexpected input redirection')
            if name in TRANSPORT: verify_transport(name, row, spec['payload'])
            else: require('notification_control' not in row, 'Unexpected syscall error injection')
        require(summary == {'name': name, 'exit_code': spec['exit_code'], 'stdout_hex': spec['stdout'].hex(),
                'same_original_result': True, 'actual_filesystem_checked': True}, 'Protocol summary differs')


def run_callers(directory, artifacts):
    directory.mkdir(parents=True)
    for name in ('worker_journal_write.h', 'qualification/caller.c'):
        (directory / Path(name).name).write_bytes((HERE / name).read_bytes())
    rows = []
    for language, name, standard in (('c11', 'cc', 'c11'), ('cpp17', 'c++', 'c++17')):
        at = directory / language
        at.mkdir()
        compiler = Path(shutil.which(name) or name).resolve(strict=True)
        (at / 'compiler-retained').write_bytes(compiler.read_bytes())
        version, stdout, stderr = execute([compiler, '--version'], at, 'compiler-version', timeout=10)
        require(version['exit_code'] == 0 and not version['timed_out'] and stdout and not stderr,
                'Actual C/C++ compiler identification failed')
        argv = [compiler, '-x', 'c' if language == 'c11' else 'c++', '-std=' + standard,
                '-O2', '-Wall', '-Wextra', '-Werror', '-pedantic', '-I', directory,
                directory / 'caller.c', '-ldl', '-o', at / 'caller']
        compiled, stdout, stderr = execute(argv, at, 'compile')
        require(compiled['exit_code'] == 0 and not compiled['timed_out'] and not stdout and not stderr,
                'Strict C/C++ callable consumer failed to compile')
        for backend in ('original', 'native'):
            working = at / backend / 'actual-owned-fixtures'
            working.mkdir(mode=0o700, parents=True)
            symbol = 'trnm_original_journal_atomic_write_v1' if backend == 'original' else contract.ENTRY
            called, stdout, stderr = execute([at / 'caller', artifacts[backend], working, symbol],
                                            at / backend, 'run', timeout=30)
            require(called['exit_code'] == 0 and not called['timed_out'] and stdout == CALLER_OUTPUT
                    and not stderr and not list(working.iterdir()), 'Actual C/C++ large-span consumer failed')
        require(identity(compiler) == identity(at / 'compiler-retained'), 'Caller compiler changed')
        rows.append({'language': language, 'compiler': {'path': str(compiler), **identity(compiler)},
                     'artifact': identity(at / 'caller'), 'backends': ['original', 'native'],
                     'bytes_per_backend': 67108865, 'same_original_result': True})
    proof = {'status': 'PASS', 'callers': rows, 'actual_executions': 4}
    save(directory / 'report.json', proof)
    return proof


def verify_callers(directory, proof, executed, artifacts):
    require(proof == json.loads((directory / 'report.json').read_text()) and proof['status'] == 'PASS'
            and proof['actual_executions'] == 4 and [row['language'] for row in proof['callers']] == ['c11', 'cpp17'],
            'Both actual C11/C++17 original/native consumers are required')
    require((directory / 'caller.c').read_bytes() == (HERE / 'qualification/caller.c').read_bytes()
            and (directory / 'worker_journal_write.h').read_bytes() == (HERE / 'worker_journal_write.h').read_bytes(),
            'Source-owned external caller or ABI header differs')
    for row in proof['callers']:
        language = row['language']; at = directory / language; ran = executed / language
        require(identity(at / 'compiler-retained') == {key: row['compiler'][key] for key in ('bytes', 'sha256')}
                and identity(at / 'caller') == row['artifact'] and row['backends'] == ['original', 'native']
                and row['bytes_per_backend'] == 67108865 and row['same_original_result'] is True,
                'Actual caller/tool identity or complete span differs')
        _, streams = verification.command(at, 'compiler-version', [row['compiler']['path'], '--version'])
        require(streams['stdout'] and not streams['stdin'] and not streams['stderr'], 'Caller compiler version omitted')
        argv = [row['compiler']['path'], '-x', 'c' if language == 'c11' else 'c++',
                '-std=' + ('c11' if language == 'c11' else 'c++17'), '-O2', '-Wall', '-Wextra',
                '-Werror', '-pedantic', '-I', str(executed), str(executed / 'caller.c'),
                '-ldl', '-o', str(ran / 'caller')]
        _, streams = verification.command(at, 'compile', argv)
        require(not any(streams.values()), 'Strict consumer compilation produced diagnostics')
        for backend in ('original', 'native'):
            symbol = 'trnm_original_journal_atomic_write_v1' if backend == 'original' else contract.ENTRY
            argv = [ran / 'caller', artifacts[backend], ran / backend / 'actual-owned-fixtures', symbol]
            _, streams = verification.command(at / backend, 'run', argv)
            require(streams == {'stdin': b'', 'stdout': CALLER_OUTPUT, 'stderr': b''},
                    'Full large-span callable checks omitted: ' + language + ':' + backend)


def validate(directory, *, negatives=True):
    directory = Path(directory)
    proof = json.loads((directory / 'qualification.json').read_text())
    require(proof['schema'] == 'trnm.worker-journal-write-qualification.v2' and proof['status'] == 'PASS'
            and all(proof[name] is False for name in FLAGS), 'Atomic writer qualification scope/result differs')
    require(proof['source_before'] == proof['source_after'] == sources(), 'Complete current source closure differs')
    for name, value in proof['source_before'].items():
        require(identity(directory / 'source' / name) == value, 'Retained writer source differs: ' + name)
    require(proof['retained_files'] == retained(directory), 'Complete retained writer evidence roster differs')
    executed = Path(proof['executed_directory'])
    require(executed.is_absolute(), 'Exact executed source directory absent')
    interpreter = proof['interpreter']
    require(identity(directory / 'python-retained') == {key: interpreter[key] for key in ('bytes', 'sha256')},
            'Actual observer interpreter bytes absent')
    _, streams = verification.command(directory, 'python-version', [interpreter['path'], '--version'])
    require(streams['stdout'].decode().strip() == interpreter['version'] and not streams['stderr'],
            'Actual observer interpreter identification differs')
    native = json.loads((directory / 'native/build.json').read_text())
    original = json.loads((directory / 'original/original-build.json').read_text())
    provider = json.loads((directory / 'provider/build.json').read_text())
    require((proof['native'], proof['original'], proof['provider']) == (native, original, provider),
            'Qualification/build receipts disagree')
    verification.native(directory / 'native', native, proof['source_before'], executed / 'native')
    verification.original(directory / 'original', original, executed / 'original')
    verification.provider(directory / 'provider', provider, executed / 'provider')
    artifacts = {'native': str(executed / 'native/owner.so'),
                 'original': str(executed / 'original/journal-reference.so')}
    hashes = {'native': native['artifacts']['shared']['sha256'], 'original': original['artifacts']['cdylib']['sha256']}
    for group, roster, forwarder in (('cases', observe.SCENARIOS, provider), ('default-libc', DEFAULT_CASES, None)):
        require([row['name'] for row in proof[group]] == list(roster), 'Complete real kernel case roster differs')
        for row in proof[group]:
            observed = verification.case(directory / group / row['name'], row['name'],
                executed / group / row['name'], interpreter['path'], artifacts, hashes,
                native, forwarder, executed / 'provider/entropy-provider.so')
            require(row == observed, 'Real original/native filesystem comparison differs: ' + row['name'])
    verify_protocols(directory / 'protocol', proof['protocol_controls'], executed / 'protocol',
        {'native': str(executed / 'native/owner.elf'), 'original': str(executed / 'original/journal-reference')})
    verify_callers(directory / 'c-callers', proof['c_callers'], executed / 'c-callers', artifacts)
    if negatives:
        controls = json.loads((directory / 'readback-controls.json').read_text())
        require(controls == proof['readback_controls'] and controls['status'] == 'PASS'
                and controls['controls'] == len(MUTATIONS) and controls['baseline_unchanged'] is True
                and [row['name'] for row in controls['rows']] == list(MUTATIONS),
                'Complete retained readback refusals absent')
        base = directory / 'negative-controls'
        require({path.name for path in base.iterdir()} == set(MUTATIONS), 'Negative evidence directories absent')
        for row in controls['rows']:
            try: validate(base / row['name'], negatives=False)
            except (ValueError, FileNotFoundError, KeyError) as error:
                require(row['refused'] is True and row['exception'] == type(error).__name__ and row['message'],
                        'Retained refusal outcome changed')
            else: raise ValueError('Retained negative control unexpectedly passed: ' + row['name'])
    return proof


def mutation_controls(directory):
    baseline = retained(directory)
    root = directory / 'negative-controls'; root.mkdir()
    rows = []
    for name in MUTATIONS:
        target = root / name
        shutil.copytree(directory, target, copy_function=os.link,
                        ignore=lambda path, names: ['negative-controls'] if Path(path) == directory else [])
        def replace(relative, raw):
            at = target / relative
            if at.exists(): at.unlink()
            at.write_bytes(raw)
        def alter(relative, update):
            value = json.loads((target / relative).read_text()); update(value)
            replace(relative, (json.dumps(value, sort_keys=True, indent=2) + '\n').encode())
        q = json.loads((target / 'qualification.json').read_text())
        if name == 'missing-original-binary': (target / 'original/journal-reference').unlink()
        elif name == 'missing-original-library': (target / 'original/journal-reference.so').unlink()
        elif name == 'changed-original-body': replace('original/journal-reference.rs', (target / 'original/journal-reference.rs').read_bytes() + b'// changed\n')
        elif name == 'forged-rust-version':
            raw = (target / 'original/rustc-version.stdout.raw').read_bytes().replace(b'1.95.0', b'1.94.0')
            replace('original/rustc-version.stdout.raw', raw)
            alter('original/rustc-version.command.json', lambda r: r.update(stdout_sha256=digest(raw)))
        elif name == 'changed-lock-graph': replace('original/dependencies/Cargo.lock', (target / 'original/dependencies/Cargo.lock').read_bytes().replace(b'0.4.2', b'0.4.1'))
        elif name == 'omitted-target-dependency':
            metadata = json.loads((target / 'original/cargo-metadata.stdout.raw').read_text())
            removed = next(row['id'] for row in metadata['packages'] if row['name'] == 'libc')
            metadata['packages'] = [row for row in metadata['packages'] if row['id'] != removed]
            metadata['resolve']['nodes'] = [row for row in metadata['resolve']['nodes'] if row['id'] != removed]
            for row in metadata['resolve']['nodes']:
                row['dependencies'] = [value for value in row['dependencies'] if value != removed]
                row['deps'] = [value for value in row['deps'] if value['pkg'] != removed]
            raw = (json.dumps(metadata, sort_keys=True) + '\n').encode()
            replace('original/cargo-metadata.stdout.raw', raw)
            alter('original/cargo-metadata.command.json', lambda r: r.update(stdout_sha256=digest(raw)))
            q['original']['dependency_commands'][0]['stdout_sha256'] = digest(raw)
            replace('original/original-build.json', (json.dumps(q['original'], sort_keys=True, indent=2) + '\n').encode())
        elif name == 'changed-getrandom-backend': replace('original/getrandom-source/src/utils/lazy_ptr.rs', b'// omitted relaxed pointer cache\n')
        elif name == 'missing-native-object': (target / 'native/owner.o').unlink()
        elif name == 'changed-native-image':
            raw = bytearray((target / 'native/owner.so').read_bytes()); raw[4096] ^= 1
            replace('native/owner.so', bytes(raw))
        elif name == 'missing-held-compiler': (target / 'native/native-compiler.elf').unlink()
        elif name == 'missing-emitter-call': (target / 'native/emitter-calls/exact/output.after.raw').unlink()
        elif name in ('correlated-compiler-wire', 'correlated-compiler-object'):
            wire = name.endswith('wire'); relative = 'emitter.wire' if wire else 'emitter.o'
            raw = (target / 'native' / relative).read_bytes() + b'forged-correlation'
            replace('native/' + relative, raw)
            replace('native/compiler.' + ('stdin' if wire else 'stdout') + '.raw', raw)
            key = 'stdin_sha256' if wire else 'stdout_sha256'
            alter('native/compiler.receipt.json', lambda r: r.update({key: digest(raw)}))
            b = q['native']; b['compiler_invocation'][key] = digest(raw)
            for receipt in (b['emitter'], b['emitter_object_receipt']):
                receipt['compiler_wire_sha256' if wire else 'object_sha256'] = digest(raw)
            if not wire:
                b['emitter_object_receipt'].update(artifact_sha256=digest(raw), artifact_bytes=len(raw))
            replace('native/emitter-object.receipt.json', (json.dumps(b['emitter_object_receipt'], sort_keys=True, indent=2) + '\n').encode())
            replace('native/build.json', (json.dumps(b, sort_keys=True, indent=2) + '\n').encode())
        elif name == 'missing-native-link-argument':
            q['native']['native_links']['shared']['argv'].remove('-T')
            alter('native/shared-link.receipt.json', lambda r: r['argv'].remove('-T'))
            replace('native/build.json', (json.dumps(q['native'], sort_keys=True, indent=2) + '\n').encode())
        elif name in ('correlated-linked-body', 'correlated-linked-platform-target'):
            raw = bytearray((target / 'native/owner.so').read_bytes())
            _, sections, _, _ = contract.elf(raw)
            if name == 'correlated-linked-body':
                raw[sections['.text']['offset'] + 2] ^= 1
            else:
                _, source, symbols, _ = contract.elf((target / 'native/owner.o').read_bytes())
                symbols = symbols('.symtab')
                offset = next(offset for offset, info, addend in struct.iter_unpack('<QQq', source['.rela.text']['data'])
                              if symbols[info >> 32]['name'] == 'dlsym')
                at = sections['.text']['offset'] + offset
                struct.pack_into('<i', raw, at, struct.unpack_from('<i', raw, at)[0] + 16)
            replace('native/owner.so', bytes(raw))
            q['native']['artifacts']['shared']['sha256'] = digest(raw)
            replace('native/build.json', (json.dumps(q['native'], sort_keys=True, indent=2) + '\n').encode())
            # Reseal every downstream identity too. Refusal must depend on the
            # independently relocated source object, not a stale receipt hash.
            for group in ('cases', 'default-libc'):
                for item in q[group]:
                    base = group + '/' + item['name'] + '/native/'
                    output = json.loads((target / base / 'stdout.raw').read_text())
                    output['runtime']['image_sha256'] = digest(raw)
                    stream = (json.dumps(output, sort_keys=True) + '\n').encode()
                    replace(base + 'stdout.raw', stream)
                    alter(base + 'config.json', lambda r: r.update(artifact_sha256=digest(raw)))
                    alter(base + 'report.json', lambda r: r.update(artifact_sha256=digest(raw), stdout_sha256=digest(stream)))
        elif name == 'changed-platform-library':
            value = next(iter(q['native']['platform_inputs'].values()))
            replace('native/' + value['retained'], b'forged-platform')
        elif name == 'missing-provider-source': (target / 'provider/entropy_provider.c').unlink()
        elif name == 'forged-provider-business-return':
            raw = b'int getrandom(void *p,unsigned long n,unsigned f){return 16;}\n'
            replace('provider/entropy_provider.c', raw)
            q['provider']['source_sha256'] = digest(raw)
            replace('provider/build.json', (json.dumps(q['provider'], sort_keys=True, indent=2) + '\n').encode())
        elif name == 'empty-case-roster': q['cases'] = []
        elif name in ('correlated-wrong-semantic-result', 'unreached-entropy-control',
                      'fabricated-successful-kernel-io', 'changed-close-order'):
            scenario = ('success' if name in ('correlated-wrong-semantic-result', 'changed-close-order')
                        else 'cold-enosys')
            for backend in ('original', 'native'):
                base = 'cases/' + scenario + '/' + backend + '/'
                r = json.loads((target / base / 'report.json').read_text())
                if name == 'correlated-wrong-semantic-result':
                    r['ended_calls'][0]['status'] = 3 << 32 | 11
                    output = json.loads((target / base / 'stdout.raw').read_text()); output['statuses'][0] = 3 << 32 | 11
                    raw = (json.dumps(output, sort_keys=True) + '\n').encode(); replace(base + 'stdout.raw', raw)
                    r['stdout_sha256'] = digest(raw)
                elif name == 'unreached-entropy-control': r['injections'] = {}
                elif name == 'fabricated-successful-kernel-io':
                    e = next(e for e in r['events'] if e['number'] == 318)
                    ident = struct.unpack_from('<Q', bytes.fromhex(e['request_hex']))[0]
                    e.update(response_hex=struct.pack('<QqiI', ident, 16, 0, 0).hex(), errno=0, continue_actual_io=True)
                else:
                    e = next(e for e in r['events'] if e['number'] == 3 and e['fd'] and stat.S_ISDIR(e['fd']['mode']))
                    r['events'].remove(e); r['events'].insert(0, e)
                replace(base + 'report.json', (json.dumps(r, sort_keys=True, indent=2) + '\n').encode())
                next(row for row in q['cases'] if row['name'] == scenario)[backend] = observe.comparable(r)
        elif name == 'missing-protocol-stream': (target / 'protocol/ordinary/native/run.stdout.raw').unlink()
        elif name == 'missing-c-consumer': (target / 'c-callers/cpp17/native/run.stdout.raw').unlink()
        elif name == 'changed-current-source':
            key = 'hia/platform/worker_journal_write/owner_sections.ld'; q['source_before'].pop(key); q['source_after'].pop(key)
        elif name == 'empty-repository-source-roster':
            q['native']['repository_source_inputs'] = {}; q['native']['repository_source_after'] = {}
            replace('native/build.json', (json.dumps(q['native'], sort_keys=True, indent=2) + '\n').encode())
        elif name == 'false-retirement': q['rust_retired'] = True
        else: raise ValueError('Unknown evidence mutation')
        q['retained_files'] = retained(target)
        replace('qualification.json', (json.dumps(q, sort_keys=True, indent=2) + '\n').encode())
        try: validate(target, negatives=False)
        except (ValueError, FileNotFoundError, KeyError) as error:
            if name in ('correlated-linked-body', 'correlated-linked-platform-target'):
                require('independently relocated object' in str(error),
                        'Correlated linked-image refusal did not reach independent instruction verification')
            rows.append({'name': name, 'refused': True, 'exception': type(error).__name__, 'message': str(error)})
        else: raise ValueError('Evidence mutation unexpectedly admitted: ' + name)
    require(retained(directory) == baseline, 'Negative readback controls changed the baseline')
    return {'status': 'PASS', 'controls': len(rows), 'baseline_unchanged': True, 'rows': rows}


def qualify(directory):
    check_environment(ROOT, os.environ)
    directory = new_output(Path(directory))
    proof = {'schema': 'trnm.worker-journal-write-qualification.v2', 'status': 'RUNNING',
             'executed_directory': str(directory), 'source_before': sources(), **{key: False for key in FLAGS}}
    save(directory / 'qualification.json', proof)
    try:
        for name in proof['source_before']:
            at = directory / 'source' / name; at.parent.mkdir(parents=True, exist_ok=True)
            at.write_bytes((ROOT / name).read_bytes())
        interpreter = Path(sys.executable).resolve(strict=True)
        (directory / 'python-retained').write_bytes(interpreter.read_bytes())
        row, stdout, stderr = execute([interpreter, '--version'], directory, 'python-version', timeout=10)
        require(row['exit_code'] == 0 and not row['timed_out'] and stdout and not stderr,
                'Actual observer interpreter version failed')
        proof['interpreter'] = {'path': str(interpreter), 'version': stdout.decode().strip(), **identity(interpreter)}
        _, proof['native'] = build(directory / 'native')
        original, proof['original'] = compile_original(directory / 'original')
        forwarder, proof['provider'] = build_provider(HERE / 'qualification/entropy_provider.c', directory / 'provider')
        artifacts = {'native': directory / 'native/owner.so', 'original': original['cdylib']}
        hashes = {backend: identity(path)['sha256'] for backend, path in artifacts.items()}
        for group, roster, provider in (('cases', observe.SCENARIOS, forwarder), ('default-libc', DEFAULT_CASES, None)):
            proof[group] = []
            for name in roster:
                at = directory / group / name
                for backend in ('original', 'native'):
                    observe.run_one(artifacts[backend], backend, name, at / backend, provider)
                record = verification.case(at, name, at, str(interpreter), artifacts, hashes,
                    proof['native'], proof['provider'] if provider else None, forwarder)
                proof[group].append(record)
        proof['protocol_controls'] = run_protocols(directory / 'protocol',
            {'original': original['bin'], 'native': directory / 'native/owner.elf'})
        proof['c_callers'] = run_callers(directory / 'c-callers', artifacts)
        proof['source_after'] = sources()
        require(proof['source_before'] == proof['source_after'], 'Writer qualification source changed during execution')
        proof['status'] = 'PASS'; proof['retained_files'] = retained(directory)
        save(directory / 'qualification.json', proof)
        validate(directory, negatives=False)
        proof['readback_controls'] = mutation_controls(directory)
        save(directory / 'readback-controls.json', proof['readback_controls'])
        proof['retained_files'] = retained(directory)
        save(directory / 'qualification.json', proof)
        validate(directory)
        return proof
    except BaseException as error:
        proof.update(status='FAIL', error={'type': type(error).__name__, 'message': str(error)})
        save(directory / 'qualification.json', proof)
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--validate', action='store_true')
    args = parser.parse_args()
    result = validate(args.output) if args.validate else qualify(args.output)
    print(json.dumps({'status': result['status'], 'output': str(args.output)}, sort_keys=True))
