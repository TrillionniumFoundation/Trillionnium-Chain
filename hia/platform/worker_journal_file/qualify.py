"""Qualify complete journal helper ownership against unchanged original bodies."""
from pathlib import Path
import argparse
import ast
import errno
import fcntl
import json
import os
import shutil
import stat
import struct
import sys

from hia.platform.build import new_output
from hia.platform.worker_journal_file import contract, verification
from hia.platform.worker_journal_file.build import build
from hia.platform.worker_journal_file.observe import SCENARIOS, TRANSPORT_NOTIFICATIONS, notify_transport
from hia.platform.worker_journal_file.original import (
    ROOT, HERE, ORIGINAL, compile_original, digest, execute, identity, require, save,
)
from hia.tools.ml_dsa_original import boundary_inputs, check_environment

FLAGS = ('runtime_host_business_proxy', 'runtime_host_language', 'whole_worker_native',
         'whole_journal_native', 'rust_retired', 'production_activation')
CLOSED_STDIO = {'closed-stdin': (0,), 'closed-stdout-readonly': (1,),
                'closed-stdout-writable': (1,), 'closed-stderr': (2,),
                'closed-stdin-stdout': (0, 1), 'closed-stdin-stderr': (0, 2),
                'closed-stdout-stderr': (1, 2), 'closed-all-standard-fds': (0, 1, 2)}
PROTOCOLS = ('ordinary', 'retry-open', 'live-eof', 'empty', 'unknown', 'partial-header',
             'partial-path', 'bad-boolean', 'bad-create-boolean', 'bad-try-boolean',
             'bad-wait-boolean', 'lock-without-owner', 'duplicate-open', 'unused-argument',
             'readerless-stdout', 'stdout-enospc', 'stdin-directory',
             'open-length-u64max', 'open-length-highbit', 'named-length-u64max',
             'named-length-highbit', *CLOSED_STDIO, *TRANSPORT_NOTIFICATIONS)
MUTATIONS = ('missing-original-binary', 'missing-original-library', 'changed-original-declaration',
             'forged-rust-version', 'missing-native-object', 'changed-native-image',
             'missing-held-compiler', 'missing-emitter-call', 'forged-native-compiler-command',
             'empty-case-roster', 'forged-open-result', 'omitted-owner-unmap',
             'rwx-mapping', 'wrong-observer-command', 'missing-protocol-stream',
             'missing-c-consumer', 'changed-current-source', 'empty-repository-source-roster',
             'missing-linker-argv', 'correlated-compiler-wire', 'correlated-compiler-object',
             'fabricated-transport-success', 'false-retirement')


def source_paths():
    """Bind transitive in-repository Python imports and explicit non-Python inputs."""
    names = {'hia/platform/worker_journal_file/' + name for name in contract.OWN_FILES}
    names.update('hia/' + name for name in contract.BUILD_INPUTS)
    names.update(contract.ROOT_INPUTS)
    names.update(boundary_inputs(ROOT))
    names.update(('hia/tests/test_worker_journal_file.py', 'hia/components.json',
                  'trillionnium/Cargo.lock', 'rust-toolchain.toml', ORIGINAL.relative_to(ROOT).as_posix()))
    inspected = set()
    while True:
        pending = sorted(name for name in names - inspected if name.endswith('.py'))
        if not pending:
            break
        for name in pending:
            inspected.add(name)
            for node in ast.walk(ast.parse((ROOT / name).read_bytes())):
                modules = []
                if isinstance(node, ast.Import):
                    modules = [item.name for item in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                    modules = [node.module, *(node.module + '.' + item.name for item in node.names)]
                for module in modules:
                    if module.startswith('hia.'):
                        relative = module.replace('.', '/') + '.py'
                        if (ROOT / relative).is_file():
                            names.add(relative)
                        package = module.replace('.', '/') + '/__init__.py'
                        if (ROOT / package).is_file():
                            names.add(package)
    return tuple(sorted(names))


def sources():
    return {name: identity(ROOT / name) for name in source_paths()}


def retained(directory):
    rows = {}
    for path in sorted(Path(directory).rglob('*')):
        name = path.relative_to(directory).as_posix()
        if name == 'qualification.json' or name.startswith('negative-controls/'):
            continue
        # FIFO, symlink, unreadable and replaced names are live test fixtures,
        # never retrospective evidence. Only the separately written report and
        # bounded command streams belong to an observer's retained record.
        parts = Path(name).parts
        if parts[0] == 'cases' and len(parts) >= 4 and parts[2] in ('original', 'native'):
            if parts[3:] != ('report.json',):
                continue
        if path.is_file():
            rows[name] = identity(path)
    return rows


def protocol_spec(name, directory):
    path = os.fsencode(Path(directory) / 'journal')
    def request(command, a=0, b=0, selected=b''):
        return struct.pack('<4Q', command, a, b, len(selected)) + selected
    opened = request(1, selected=path)
    absent = (1 << 32 | errno.ENOENT, 2**64-1, 0)
    live = (0, 2**64-1, 1)
    if name == 'ordinary':
        return (opened + request(2) + request(4) + request(3, 1) + request(5)
                + request(7, selected=path) + request(6), 0,
                [live, (0, 1, 1), live, live, live, live, (0, 2**64-1, 0)])
    if name == 'retry-open':
        return request(1, selected=path + b'.missing') + opened + request(6), 0, [absent, live, (0, 2**64-1, 0)]
    if name == 'live-eof':
        return opened, 0, [live]
    if name == 'empty':
        return b'', 0, []
    if name == 'unknown':
        return request(99), 64, []
    if name == 'partial-header':
        return b'\x01'*31, 64, []
    if name == 'partial-path':
        return struct.pack('<4Q', 1, 0, 0, 4)+b'abc', 64, []
    if name == 'bad-boolean':
        return request(1, 2, selected=path), 64, []
    if name == 'bad-create-boolean':
        return request(1, 0, 2, selected=path), 64, []
    if name == 'bad-try-boolean':
        return opened + request(2, 2), 64, [live]
    if name == 'bad-wait-boolean':
        return opened + request(3, 2), 64, [live]
    if name == 'lock-without-owner':
        return request(2, 1), 64, []
    if name == 'duplicate-open':
        return opened + opened, 64, [live]
    if name == 'unused-argument':
        return opened + request(4, 1), 64, [live]
    if name in ('readerless-stdout', 'stdout-enospc'):
        return opened, 71, []
    if name == 'stdin-directory':
        return b'', 64, []
    if name in ('open-length-u64max', 'open-length-highbit',
                'named-length-u64max', 'named-length-highbit'):
        named = name.startswith('named-')
        length = 2**64-1 if name.endswith('u64max') else 2**63
        return (opened if named else b'') + struct.pack('<4Q', 7 if named else 1, 0, 0, length), 71, [live] if named else []
    if name in CLOSED_STDIO:
        return request(1, int(name != 'closed-stdout-readonly'), selected=path), 0, [live] if name == 'closed-stderr' else []
    if name in TRANSPORT_NOTIFICATIONS:
        if name == 'stdout-ebadf-newline':
            return opened, 0, []
        return request(1), 64 if name in ('stdin-eintr-first', 'stdin-ebadf-after-byte') else 0, [absent] if name == 'stdin-eintr-after-byte' else []
    raise ValueError('Unknown protocol control')


def protocol_fixture(name):
    return b'123456789\n' if name == 'stdout-ebadf-newline' else b'ordinary-journal-bytes\n'


def protocol_output(name, raw):
    if name == 'stdout-ebadf-newline':
        # Rust's one write_all+flush transaction first writes through the last
        # LF at byte 128 (the real ten-byte file size), then the 31-byte tail.
        # Only the first actual write receives EBADF; the real tail must remain.
        require(raw == b'\0'*31, 'One-shot stdout EBADF lost the actual post-newline tail')
        return []
    return protocol_projection(raw)


def verify_notification(name, receipt, payload):
    detail = receipt['notification_control']
    number, selected_fd = (1, 1) if name.startswith('stdout') else (0, 0)
    rows = [(0x20, 0, 0, 0), (0x15, 0, 3, number), (0x20, 0, 0, 16),
            (0x15, 0, 1, selected_fd), (6, 0, 0, 0x7fc00000), (6, 0, 0, 0x7fff0000)]
    profiles = {'stdin-eintr-first': [(errno.EINTR, 8192)],
                'stdin-eintr-after-byte': [(0, 8192), (errno.EINTR, 8192), (0, 8192), (0, 8192)],
                'stdin-ebadf-first': [(errno.EBADF, 8192)],
                'stdin-ebadf-after-byte': [(0, 8192), (errno.EBADF, 8192)],
                'stdout-ebadf': [(errno.EBADF, 160)],
                'stdout-ebadf-newline': [(errno.EBADF, 129), (0, 31)]}
    partial = name.endswith('after-byte')
    require(detail['name'] == name and type(detail['pid']) is int and detail['pid'] > 0
            and detail['filter_hex'] == b''.join(struct.pack('<HBBI', *row) for row in rows).hex()
            and detail['successful_io_fabricated'] is False
            and detail['stdin_writes_hex'] == [part.hex() for part in
                ([payload[:1], payload[1:]] if partial else [payload])]
            and detail['tail_delivery'] in (('written', 'reader-exited') if partial else ('not-applicable',))
            and receipt['environment'] == {'PATH': ''} and receipt['restore_signals'] is True
            and receipt['timeout_seconds'] == 10
            and len(detail['events']) == len(profiles[name]),
            'Actual standard-stream notification controller differs: ' + name)
    for ordinal, (event, (error, count)) in enumerate(zip(detail['events'], profiles[name]), 1):
        incoming, response = bytes.fromhex(event['request_hex']), bytes.fromhex(event['response_hex'])
        require(len(incoming) == 80 and len(response) == 24, 'Incomplete raw syscall notification')
        identifier, pid, flags, nr, arch, ip, *arguments = struct.unpack('<QIIiIQ6Q', incoming)
        require(pid == detail['pid'] and flags == 0 and nr == number and arch == 0xc000003e
                and ip > 0 and arguments[0] == selected_fd and arguments[1] > 0 and arguments[2] == count
                and response == struct.pack('<QqiI', identifier, 0, -error, 0 if error else 1)
                and event == {'request_hex': incoming.hex(), 'response_hex': response.hex(),
                    'ordinal': ordinal, 'errno': error, 'continue_actual_io': not bool(error),
                    'syscall': number, 'requested_bytes': count},
                'Notification fabricated successful I/O or altered the actual refusal: ' + name)
    return profiles[name]


def kernel_stdout_sink(name):
    if name == 'readerless-stdout':
        reader, writer = os.pipe()
        os.close(reader)
        try:
            fcntl.fcntl(reader, fcntl.F_GETFD)
        except OSError as error:
            require(error.errno == errno.EBADF, 'Unexpected removed pipe reader observation')
        else:
            raise ValueError('Pipe reader remains open before execution')
        require(stat.S_ISFIFO(os.fstat(writer).st_mode), 'Output is not an actual kernel pipe')
        detail = {'kind': 'actual-readerless-pipe', 'reader_closed_before_exec': True,
                  'kernel_type': 'FIFO', 'access_mode': fcntl.fcntl(writer, fcntl.F_GETFL) & os.O_ACCMODE}
    elif name == 'stdout-enospc':
        writer = os.open('/dev/full', os.O_WRONLY | os.O_CLOEXEC)
        actual = os.fstat(writer)
        require(stat.S_ISCHR(actual.st_mode) and (os.major(actual.st_rdev), os.minor(actual.st_rdev)) == (1, 7),
                'Actual Linux full-device refusal fixture differs')
        detail = {'kind': 'actual-linux-full-device', 'path': '/dev/full', 'device': [1, 7],
                  'kernel_type': 'CHAR', 'access_mode': fcntl.fcntl(writer, fcntl.F_GETFL) & os.O_ACCMODE}
    else:
        raise ValueError('Unknown kernel stdout sink')
    return writer, detail


def protocol_projection(raw):
    require(len(raw) % 160 == 0, 'Partial ordinary response')
    rows = []
    for offset in range(0, len(raw), 160):
        unit = raw[offset:offset+160]
        require(unit[:8] == b'WJFILE01', 'Ordinary response magic differs')
        words = struct.unpack('<19Q', unit[8:])
        require(words[2] in (0, 1), 'Ordinary owner presence differs')
        if words[2]:
            require(words[3] == contract.MAGIC, 'Ordinary live owner snapshot absent')
        else:
            require(words[3:] == (0,)*16, 'Absent ordinary owner exposes old snapshot')
        # Arena, descriptor and diagnostic internal retry count differ in the
        # two implementations; all public results and common observations agree.
        rows.append(list(words[:3]) + [words[3+i] for i in (0, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 15)])
    return rows


def run_protocols(directory, original, native):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    rows = []
    for name in PROTOCOLS:
        at = directory / name
        at.mkdir()
        fixture = protocol_fixture(name)
        (at / 'journal').write_bytes(fixture)
        (at / 'journal').chmod(0o600)
        payload, code, expected = protocol_spec(name, at)
        pair = {}
        for backend, artifact in (('original', original), ('native', native)):
            writer, detail = kernel_stdout_sink(name) if name in ('readerless-stdout', 'stdout-enospc') else (None, None)
            reader, source = None, None
            if name == 'stdin-directory':
                reader = os.open(at, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
                require(stat.S_ISDIR(os.fstat(reader).st_mode), 'Input refusal fixture is not an actual directory')
                source = {'kind': 'actual-directory-descriptor', 'kernel_type': 'DIRECTORY',
                          'access_mode': fcntl.fcntl(reader, fcntl.F_GETFL) & os.O_ACCMODE}
            before = (at / 'journal').read_bytes()
            try:
                if name in TRANSPORT_NOTIFICATIONS:
                    receipt, stdout, stderr = notify_transport(artifact, payload, name, at, backend)
                    verify_notification(name, receipt, payload)
                else:
                    receipt, stdout, stderr = execute([artifact], at, backend, stdin=payload,
                        timeout=10, env={'PATH': ''}, stdout_fd=writer, stdout_sink=detail,
                        stdin_fd=reader, stdin_source=source, closed_standard_fds=CLOSED_STDIO.get(name, ()))
            finally:
                if writer is not None:
                    os.close(writer)
                if reader is not None:
                    os.close(reader)
            after = (at / 'journal').read_bytes()
            save(at / (backend + '.fixture.json'), {'before_hex': before.hex(), 'after_hex': after.hex()})
            require(before == after == fixture, 'Ordinary transport corrupted the actual journal: ' + name)
            require(receipt['exit_code'] == code and not receipt['timed_out'] and not stderr,
                    'Ordinary executable control failed: ' + name + ':' + backend)
            projected = protocol_output(name, stdout)
            require([tuple(row[:3]) for row in projected] == expected, 'Ordinary executable outcome differs')
            pair[backend] = projected
        require(pair['original'] == pair['native'], 'Ordinary original/native snapshots differ: ' + name)
        rows.append({'name': name, 'exit_code': code, 'responses': len(expected),
                     'partial_output_bytes': 31 if name == 'stdout-ebadf-newline' else 0,
                     'journal_bytes_unchanged': True, 'same_original_result': True})
    proof = {'status': 'PASS', 'controls': len(rows), 'rows': rows}
    save(directory / 'report.json', proof)
    return proof


def verify_protocols(directory, proof, executed, artifacts):
    require(proof == json.loads((directory / 'report.json').read_text()) and proof['status'] == 'PASS'
            and proof['controls'] == len(PROTOCOLS) and [r['name'] for r in proof['rows']] == list(PROTOCOLS),
            'Complete ordinary protocol roster omitted')
    for row in proof['rows']:
        name = row['name']
        payload, code, expected = protocol_spec(name, executed / name)
        fixture = protocol_fixture(name)
        require((directory / name / 'journal').read_bytes() == fixture, 'Retained ordinary journal fixture differs')
        pair = {}
        for backend in ('original', 'native'):
            receipt, streams = verification.command(directory / name, backend, [artifacts[backend]], code)
            require(streams['stdin'] == payload and not streams['stderr'], 'Exact ordinary wire input differs')
            require(json.loads((directory / name / (backend + '.fixture.json')).read_text()) == {
                'before_hex': fixture.hex(), 'after_hex': fixture.hex()}, 'Actual before/after journal bytes differ')
            if name in ('readerless-stdout', 'stdout-enospc'):
                sink = ({'kind': 'actual-readerless-pipe', 'reader_closed_before_exec': True,
                         'kernel_type': 'FIFO', 'access_mode': os.O_WRONLY} if name == 'readerless-stdout' else
                        {'kind': 'actual-linux-full-device', 'path': '/dev/full', 'device': [1, 7],
                         'kernel_type': 'CHAR', 'access_mode': os.O_WRONLY})
                require(receipt['stdout_sink'] == sink and receipt['restore_signals'] is True
                        and receipt['stdout_was_captured'] is False
                        and receipt['empty_stdout_raw_is_capture_placeholder'] is True
                        and not streams['stdout'], 'Actual output refusal/signal policy observation omitted')
            else:
                require('stdout_sink' not in receipt, 'Ordinary output was redirected instead of captured')
            if name == 'stdin-directory':
                require(receipt['stdin_source'] == {'kind': 'actual-directory-descriptor',
                    'kernel_type': 'DIRECTORY', 'access_mode': os.O_RDONLY}
                    and receipt['empty_stdin_raw_is_capture_placeholder'] is True and not streams['stdin'],
                    'Actual directory stdin refusal observation omitted')
            else:
                require('stdin_source' not in receipt, 'Ordinary input was redirected instead of supplied')
            if name in CLOSED_STDIO:
                require(receipt['closed_standard_fds_before_exec'] == list(CLOSED_STDIO[name])
                        and receipt['restore_signals'] is True, 'Actual closed-standard-descriptor control omitted')
            else:
                require('closed_standard_fds_before_exec' not in receipt, 'Unexpected standard descriptor closure')
            if name in TRANSPORT_NOTIFICATIONS:
                verify_notification(name, receipt, payload)
            else:
                require('notification_control' not in receipt, 'Unexpected syscall notification injection')
            pair[backend] = protocol_output(name, streams['stdout'])
            require([tuple(item[:3]) for item in pair[backend]] == expected, 'Actual ordinary response omitted')
        require(pair['original'] == pair['native'] and row == {
            'name': name, 'exit_code': code, 'responses': len(expected),
            'partial_output_bytes': 31 if name == 'stdout-ebadf-newline' else 0,
            'journal_bytes_unchanged': True, 'same_original_result': True},
            'Original/native ordinary outcomes differ')


def expanded_caller():
    source = CALLER_SOURCE
    for marker, entry in (('OPEN', 'open'), ('TRY', 'try_lock'), ('LOCK', 'lock_for_io'),
                         ('NAMED', 'check_named'), ('NAMED_AT', 'check_named_at'),
                         ('SNAPSHOT', 'snapshot'), ('RELEASE', 'release')):
        source = source.replace('@' + marker + '@', str(contract.ENTRIES[entry]))
    require('@' not in source, 'Unexpanded native caller entry')
    return source.encode()


def verify_callers(directory, proof, executed, artifact):
    require(proof == json.loads((directory / 'report.json').read_text()) and proof['status'] == 'PASS'
            and proof['artifact'] == {'bytes': contract.IMAGE_BYTES, 'sha256': contract.IMAGE_SHA256}
            and [r['language'] for r in proof['callers']] == ['c11', 'c++17'],
            'Complete actual C/C++ caller roster omitted')
    require((directory / 'caller.c').read_bytes() == expanded_caller()
            and (directory / 'worker_journal_file.h').read_bytes() == (HERE / 'worker_journal_file.h').read_bytes(),
            'Callable source/header differs')
    for row in proof['callers']:
        language = row['language']
        leaf = 'c11' if language == 'c11' else 'cpp17'
        at, actual = directory / leaf, executed / leaf
        compiler = row['compiler']['path']
        require(identity(at / 'compiler-retained') == {k: row['compiler'][k] for k in ('bytes', 'sha256')}
                and identity(at / 'caller') == row['binary']
                and identity(directory / 'caller.c') == row['source'] == proof['source']
                and identity(directory / 'worker_journal_file.h') == row['header'] == proof['header'],
                'Actual callable compiler/source/artifact binding differs')
        command = [compiler, '-x', 'c' if language == 'c11' else 'c++', '-std=' + language,
                   '-O2', '-Wall', '-Wextra', '-Werror', '-pedantic',
                   '-DTRNM_CALLER_LANGUAGE="' + language + '"', '-I', str(executed),
                   str(executed / 'caller.c'), '-o', str(actual / 'caller')]
        for stem, argv, label in (('compiler-version', [compiler, '--version'], 'version'),
                                  ('compile', command, 'build'),
                                  ('run', [actual / 'caller', artifact, actual / 'actual-owned-fixtures'], 'run')):
            receipt, streams = verification.command(at, stem, argv)
            require(receipt == row[label] and not streams['stdin'] and not streams['stderr'],
                    'Actual C/C++ command differs')
            if stem == 'compile':
                require(not streams['stdout'], 'Unexpected callable compiler output')
            if stem == 'run':
                require(json.loads(streams['stdout']) == row['observed'] and row['observed'] == {
                    'status': 'PASS', 'language': language, 'snapshot_bytes': 128, 'image_bytes': 12288,
                    **{key: True for key in ('raw_paths', 'copied_input', 'shared_coexistence',
                      'conversion_contention', 'bounded_lock', 'alternate_name', 'fd_closed',
                      'mapping_released', 'file_bytes_unchanged', 'mode0600')}},
                    'Actual callable ownership result differs')


def validate(directory, *, negatives=True):
    out = Path(directory)
    proof = json.loads((out / 'qualification.json').read_text())
    require(proof['schema'] == 'trnm.worker-journal-file-qualification.v1' and proof['status'] == 'PASS'
            and all(proof[name] is False for name in FLAGS), 'Qualification scope/result differs')
    require(proof['source_before'] == proof['source_after'] == sources(), 'Complete current source capture differs')
    for name, row in proof['source_before'].items():
        require(identity(out / 'source' / name) == row, 'Retained source differs: ' + name)
    require(proof['retained_files'] == retained(out), 'Complete retained evidence file roster differs')
    executed = Path(proof['executed_directory'])
    require(executed.is_absolute(), 'Missing exact executed directory')
    interpreter = proof['interpreter']
    require(identity(out / 'python-retained') == {k: interpreter[k] for k in ('bytes', 'sha256')},
            'Actual observer interpreter omitted')
    _, streams = verification.command(out, 'python-version', [interpreter['path'], '--version'])
    require(streams['stdout'].decode().strip() == interpreter['version'] and not streams['stderr'],
            'Actual observer interpreter version differs')
    original = json.loads((out / 'original/original-build.json').read_text())
    native = json.loads((out / 'native/build.json').read_text())
    require(proof['original'] == original and proof['native'] == native, 'Build summary differs from raw evidence')
    verification.original(out / 'original', original, executed / 'original')
    verification.native(out / 'native', native, proof['source_before'], executed / 'native')
    artifacts = {'original': str(executed / 'original/journal-reference.so'),
                 'original_sha256': original['artifacts']['cdylib']['sha256'],
                 'native': str(executed / 'native/owner.elf')}
    require([row['name'] for row in proof['cases']] == list(SCENARIOS), 'Complete original/native case roster differs')
    for row in proof['cases']:
        case = verification.case(out / 'cases' / row['name'], row['name'],
                                 executed / 'cases' / row['name'], interpreter['path'], artifacts)
        require(row == case, 'Retained operation/effect comparison differs: ' + row['name'])
    verify_protocols(out / 'protocol', proof['protocol_controls'], executed / 'protocol',
                     {'original': str(executed / 'original/journal-reference'), 'native': artifacts['native']})
    verify_callers(out / 'c-callers', proof['c_callers'], executed / 'c-callers', artifacts['native'])
    if negatives:
        controls = json.loads((out / 'readback-controls.json').read_text())
        require(proof['readback_controls'] == controls and controls['status'] == 'PASS'
                and controls['controls'] == len(MUTATIONS) and controls['baseline_unchanged'] is True
                and [r['name'] for r in controls['rows']] == list(MUTATIONS)
                and all(r['refused'] and r['exception'] in ('ValueError', 'FileNotFoundError', 'KeyError')
                        and r['message'] for r in controls['rows']), 'Complete readback refusal controls omitted')
        control_root = out / 'negative-controls'
        require(control_root.is_dir() and {p.name for p in control_root.iterdir()} == set(MUTATIONS),
                'Actual retained mutation directories omitted')
        for row in controls['rows']:
            try:
                validate(control_root / row['name'], negatives=False)
            except (ValueError, FileNotFoundError, KeyError) as error:
                require(type(error).__name__ == row['exception'], 'Retained negative refusal changed')
            else:
                raise ValueError('Retained negative unexpectedly passes: ' + row['name'])
    return proof


def mutation_controls(directory):
    out = Path(directory)
    baseline = retained(out)
    proof_raw = (out / 'qualification.json').read_bytes()
    rows = []
    for name in MUTATIONS:
        at = out / 'negative-controls' / name
        at.mkdir(parents=True)
        for filename in baseline:
            target = at / filename
            target.parent.mkdir(parents=True, exist_ok=True)
            os.link(out / filename, target)
        proof = json.loads(proof_raw)
        def replace(filename, raw):
            path = at / filename
            path.unlink()
            path.write_bytes(raw)
        def document(filename, change):
            value = json.loads((at / filename).read_text())
            change(value)
            replace(filename, (json.dumps(value, sort_keys=True, indent=2)+'\n').encode())
        if name == 'missing-original-binary':
            (at / 'original/journal-reference').unlink()
        elif name == 'missing-original-library':
            filename = next(k for k in proof['original']['retained_dependency_inputs'] if '/libanyhow-' in k)
            (at / 'original' / filename).unlink()
        elif name == 'changed-original-declaration':
            filename = 'original/journal-reference.rs'
            replace(filename, (at / filename).read_bytes().replace(b'fn open_regular', b'fn old_regular', 1))
        elif name == 'forged-rust-version':
            document('original/original-build.json', lambda value: value.update(rustc_version='rustc 1.96.0 fabricated'))
            proof['original'] = json.loads((at / 'original/original-build.json').read_text())
        elif name == 'missing-native-object':
            (at / 'native/emitter.o').unlink()
        elif name == 'changed-native-image':
            raw = bytearray((at / 'native/owner.elf').read_bytes()); raw[contract.ENTRY] ^= 1
            replace('native/owner.elf', bytes(raw))
        elif name == 'missing-held-compiler':
            (at / 'native/native-compiler.elf').unlink()
        elif name == 'missing-emitter-call':
            (at / 'native/emitter-calls/exact/output.after.raw').unlink()
        elif name == 'forged-native-compiler-command':
            document('native/compiler-invocation.receipt.json', lambda value: value.update(argv=['python3', 'model.py']))
            proof['native']['compiler_invocation'] = json.loads((at / 'native/compiler-invocation.receipt.json').read_text())
            document('native/build.json', lambda value: value.update(compiler_invocation=proof['native']['compiler_invocation']))
        elif name == 'empty-case-roster':
            proof['cases'] = []
        elif name in ('forged-open-result', 'omitted-owner-unmap', 'rwx-mapping'):
            case_name = 'open-missing' if name == 'forged-open-result' else 'open-readonly'
            row = next(row for row in proof['cases'] if row['name'] == case_name)
            for backend in ('original', 'native') if name == 'forged-open-result' else ('native',):
                filename = 'cases/' + case_name + '/' + backend + '/report.json'
                value = json.loads((at / filename).read_text())
                if name == 'forged-open-result':
                    value['steps'][0]['status'] = 0
                elif name == 'omitted-owner-unmap':
                    value['steps'][-1]['native_mapping_after'] = [0, 0]
                else:
                    value['mapping']['maps'][0] = value['mapping']['maps'][0].replace('r-xp', 'rwxp')
                row[backend] = value
                replace(filename, (json.dumps(value, sort_keys=True, indent=2)+'\n').encode())
        elif name == 'wrong-observer-command':
            document('cases/open-readonly/native.command.json', lambda value: value.update(argv=['true']))
        elif name == 'missing-protocol-stream':
            (at / 'protocol/ordinary/native.stdout.raw').unlink()
        elif name == 'missing-c-consumer':
            (at / 'c-callers/cpp17/caller').unlink()
        elif name == 'changed-current-source':
            filename = 'source/hia/platform/worker_journal_file/observe.py'
            replace(filename, (at / filename).read_bytes() + b'\n# changed source\n')
        elif name == 'empty-repository-source-roster':
            proof['native']['repository_source_inputs'] = {}
            proof['native']['repository_source_after'] = {}
            document('native/build.json', lambda value: value.update(
                repository_source_inputs={}, repository_source_after={}))
        elif name == 'missing-linker-argv':
            proof['native']['emitter_link_receipt'].pop('argv')
            document('native/build.json', lambda value: value.update(
                emitter_link_receipt=proof['native']['emitter_link_receipt']))
            document('native/emitter-link.receipt.json', lambda value: value.pop('argv'))
        elif name in ('correlated-compiler-wire', 'correlated-compiler-object'):
            wire = name == 'correlated-compiler-wire'
            filename = 'emitter.wire' if wire else 'emitter.o'
            stream = 'stdin' if wire else 'stdout'
            raw = bytearray((at / 'native' / filename).read_bytes())
            raw[-1] ^= 1
            raw = bytes(raw)
            for target in ('native/' + filename, 'native/compiler-invocation.' + stream + '.raw'):
                replace(target, raw)
            proof['native']['compiler_invocation'][stream + '_sha256'] = digest(raw)
            document('native/compiler-invocation.receipt.json', lambda value: value.update(
                {stream + '_sha256': digest(raw)}))
            for receipt in (proof['native']['emitter'], proof['native']['emitter_object_receipt']):
                if wire:
                    receipt['compiler_wire_sha256'] = digest(raw)
                else:
                    receipt['object_sha256'] = digest(raw)
            if not wire:
                proof['native']['emitter_object_receipt']['artifact_sha256'] = digest(raw)
            document('native/emitter-object.receipt.json', lambda value: value.update(
                proof['native']['emitter_object_receipt']))
            document('native/build.json', lambda value: value.update(proof['native']))
        elif name == 'fabricated-transport-success':
            for backend in ('original', 'native'):
                filename = 'protocol/stdout-ebadf-newline/' + backend + '.command.json'
                def invent_success(value):
                    event = value['notification_control']['events'][1]
                    identifier = struct.unpack_from('<Q', bytes.fromhex(event['request_hex']))[0]
                    event['response_hex'] = struct.pack('<QqiI', identifier, 31, 0, 0).hex()
                    event['continue_actual_io'] = False
                document(filename, invent_success)
        elif name == 'false-retirement':
            proof['rust_retired'] = True
        proof['retained_files'] = retained(at)
        save(at / 'qualification.json', proof)
        try:
            validate(at, negatives=False)
        except (ValueError, FileNotFoundError, KeyError) as error:
            rows.append({'name': name, 'refused': True, 'exception': type(error).__name__, 'message': str(error)})
        else:
            raise ValueError('Readback accepted manipulated evidence: ' + name)
    require(retained(out) == baseline and (out / 'qualification.json').read_bytes() == proof_raw,
            'Readback mutation altered baseline evidence')
    return {'status': 'PASS', 'controls': len(rows), 'baseline_unchanged': True, 'rows': rows}


def qualify(directory):
    check_environment(ROOT, os.environ)
    out = new_output(Path(directory))
    proof = {'schema': 'trnm.worker-journal-file-qualification.v1', 'status': 'RUNNING',
             'executed_directory': str(out), 'source_before': sources(), **{name: False for name in FLAGS}}
    save(out / 'qualification.json', proof)
    try:
        for name in proof['source_before']:
            target = out / 'source' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
        interpreter = Path(sys.executable).resolve(strict=True)
        (out / 'python-retained').write_bytes(interpreter.read_bytes())
        receipt, stdout, stderr = execute([interpreter, '--version'], out, 'python-version', timeout=10)
        require(receipt['exit_code'] == 0 and not receipt['timed_out'] and stdout and not stderr,
                'Actual observer interpreter identification failed')
        proof['interpreter'] = {'path': str(interpreter), 'version': stdout.decode().strip(), **identity(interpreter)}
        native_path, proof['native'] = build(out / 'native')
        originals, proof['original'] = compile_original(out / 'original')
        artifacts = {'original': str(originals['cdylib']), 'native': str(native_path),
                     'original_sha256': proof['original']['artifacts']['cdylib']['sha256']}
        rows = []
        for name in SCENARIOS:
            at = out / 'cases' / name
            for backend in ('original', 'native'):
                command = [interpreter, '-B', '-m', 'hia.platform.worker_journal_file.observe',
                           '--backend', backend, '--artifact', artifacts[backend], '--scenario', name,
                           '--output', at / backend]
                receipt, _, stderr = execute(command, at, backend, timeout=15)
                require(receipt['exit_code'] == 0 and not receipt['timed_out'] and not stderr,
                        'Actual bounded journal observation failed: ' + name + ':' + backend)
            rows.append(verification.case(at, name, at, str(interpreter), artifacts))
        proof['cases'] = rows
        proof['protocol_controls'] = run_protocols(out / 'protocol', originals['bin'], native_path)
        proof['c_callers'] = run_c_callers(out / 'c-callers', native_path)
        proof['source_after'] = sources()
        require(proof['source_before'] == proof['source_after'], 'Qualification source changed during execution')
        proof['status'] = 'PASS'
        proof['retained_files'] = retained(out)
        save(out / 'qualification.json', proof)
        validate(out, negatives=False)
        proof['readback_controls'] = mutation_controls(out)
        save(out / 'readback-controls.json', proof['readback_controls'])
        proof['retained_files'] = retained(out)
        save(out / 'qualification.json', proof)
        validate(out)
        return proof
    except BaseException as error:
        proof.update(status='FAIL', error={'type': type(error).__name__, 'message': str(error)})
        save(out / 'qualification.json', proof)
        raise


CALLER_SOURCE = r'''
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "worker_journal_file.h"
#include <errno.h>
#include <fcntl.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#ifdef __cplusplus
#define STATIC_ASSERT(c,m) static_assert(c,m)
#else
#define STATIC_ASSERT(c,m) _Static_assert(c,m)
#endif
STATIC_ASSERT(sizeof(trnm_worker_journal_file_snapshot)==128,"snapshot extent");
STATIC_ASSERT(offsetof(trnm_worker_journal_file_snapshot,fd)==16,"descriptor offset");
STATIC_ASSERT(offsetof(trnm_worker_journal_file_snapshot,open_dev)==56,"metadata offset");
STATIC_ASSERT(offsetof(trnm_worker_journal_file_snapshot,named_check_successes)==120,"counter offset");
static void need(int yes,const char *what) {
    if(!yes) { fprintf(stderr,"callable consumer refusal: %s errno=%d\n",what,errno); exit(2); }
}
#define BIND(name,type,offset) type name; do { \
    uintptr_t a=(uintptr_t)image+(offset); \
    STATIC_ASSERT(sizeof(name)==sizeof(a),"native callable pointer width"); \
    memcpy(&(name),&a,sizeof(name)); \
} while(0)
static size_t owned_path(char *out,size_t capacity,const char *root,const char *leaf,int byte) {
    int n=snprintf(out,capacity,"%s/%s",root,leaf);
    need(n>=0 && (size_t)n+2<capacity,"owned path extent");
    out[n]=(char)byte;out[n+1]='\0';return (size_t)n+1;
}
int main(int argc,char **argv) {
    need(argc==3,"image and owned directory arguments");
    int image_fd=open(argv[1],O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
    need(image_fd>=0,"open actual image");
    struct stat image_stat;
    need(fstat(image_fd,&image_stat)==0 && image_stat.st_size==12288,"complete image extent");
    unsigned char *image=(unsigned char *)mmap(NULL,12288,PROT_READ|PROT_WRITE,MAP_PRIVATE,image_fd,0);
    need(image!=MAP_FAILED,"private image mapping");
    need(memcmp(image,"\177ELF\2\1\1",7)==0,"ELF image");
    need(mprotect(image,8192,PROT_READ|PROT_EXEC)==0,"code RX protection");
    BIND(owner_open,trnm_worker_journal_file_open_fn,@OPEN@);
    BIND(owner_try,trnm_worker_journal_file_try_lock_fn,@TRY@);
    BIND(owner_lock,trnm_worker_journal_file_lock_for_io_fn,@LOCK@);
    BIND(owner_named,trnm_worker_journal_file_check_named_fn,@NAMED@);
    BIND(owner_named_at,trnm_worker_journal_file_check_named_at_fn,@NAMED_AT@);
    BIND(owner_snapshot,trnm_worker_journal_file_snapshot_fn,@SNAPSHOT@);
    BIND(owner_release,trnm_worker_journal_file_release_fn,@RELEASE@);
    char path[4096],saved[4096],destination[4096],created[4096];
    size_t path_size=owned_path(path,sizeof(path),argv[2],"journal-",255);
    memcpy(saved,path,path_size+1);
    int initial=open(path,O_RDWR|O_CREAT|O_EXCL|O_CLOEXEC,0600);
    need(initial>=0,"create private fixture");
    const char payload[]="retained-journal-bytes\n";
    need(write(initial,payload,sizeof(payload)-1)==(ssize_t)sizeof(payload)-1,"fixture bytes");
    need(close(initial)==0,"fixture close");
    trnm_worker_journal_file_owner *first=NULL,*second=NULL;
    need(owner_open((const uint8_t *)path,path_size,1,0,&first)==0 && first!=NULL,"open native owner");
    memset(path,0x7e,path_size);
    need(owner_named(first)==0,"independent copied raw Unix path");
    trnm_worker_journal_file_snapshot snapshot;
    need(owner_snapshot(first,&snapshot)==0 && snapshot.magic==UINT64_C(0x31454c49464a5754),"actual owner snapshot");
    need(snapshot.path_length==path_size && snapshot.writable==1 && snapshot.create==0,"input ownership");
    int owned_fd=(int)snapshot.fd;
    struct stat actual;
    need(fstat(owned_fd,&actual)==0,"actual held descriptor");
    need(snapshot.open_dev==(uint64_t)actual.st_dev && snapshot.open_ino==(uint64_t)actual.st_ino
         && snapshot.open_mode==(uint64_t)actual.st_mode && snapshot.open_uid==(uint64_t)actual.st_uid
         && snapshot.open_nlink==(uint64_t)actual.st_nlink && snapshot.open_size==(uint64_t)actual.st_size,
         "snapshot binds actual original file");
    int flags=fcntl(owned_fd,F_GETFL),fdflags=fcntl(owned_fd,F_GETFD);
    need(flags>=0 && (flags&O_ACCMODE)==O_RDWR && (flags&O_NONBLOCK)!=0
         && fdflags>=0 && (fdflags&FD_CLOEXEC)!=0,"actual original descriptor flags");
    uint64_t got=UINT64_C(0xabcdef);
    need(owner_try(first,0,&got)==0 && got==1,"first shared lock");
    need(owner_open((const uint8_t *)saved,path_size,0,0,&second)==0 && second!=NULL,"second actual owner");
    need(owner_try(second,0,&got)==0 && got==1,"shared lock coexistence");
    got=UINT64_C(0xabcdef);
    need(owner_try(first,1,&got)==0 && got==0,"exclusive conversion contention");
    need(owner_release(second)==0,"release second lock");
    need(owner_lock(first,1)==0,"bounded exclusive acquisition after release");
    size_t destination_size=owned_path(destination,sizeof(destination),argv[2],"renamed-",254);
    need(rename(saved,destination)==0,"actual rename");
    need(owner_named(first)==(UINT64_C(1)<<32|ENOENT),"old name no longer exists");
    need(owner_named_at(first,(const uint8_t *)destination,destination_size)==0,"same File under alternate raw name");
    need(owner_snapshot(first,&snapshot)==0 && snapshot.named_check_successes==2
         && snapshot.lock_for_io_calls==1 && snapshot.try_lock_calls>=3,"complete callable counters");
    unsigned char resident=0;
    need(mincore((void *)first,4096,&resident)==0,"actual live native owner mapping");
    need(owner_release(first)==0,"actual owner release");
    errno=0;
    need(fcntl(owned_fd,F_GETFD)==-1 && errno==EBADF,"actual descriptor closed");
    errno=0;
    need(mincore((void *)first,4096,&resident)==-1 && errno==ENOMEM,"actual owner mapping removed");
    int retained=open(destination,O_RDONLY|O_CLOEXEC);
    need(retained>=0,"retained file observation");
    char observed[sizeof(payload)]={0};
    need(read(retained,observed,sizeof(observed))==(ssize_t)sizeof(payload)-1
         && memcmp(observed,payload,sizeof(payload)-1)==0,"journal bytes untouched");
    need(close(retained)==0,"retained observation close");
    size_t created_size=owned_path(created,sizeof(created),argv[2],"created-",253);
    mode_t old_umask=umask(0027);
    trnm_worker_journal_file_owner *new_owner=NULL;
    uint64_t create_status=owner_open((const uint8_t *)created,created_size,1,1,&new_owner);
    umask(old_umask);
    need(create_status==0 && new_owner!=NULL,"native create");
    need(owner_snapshot(new_owner,&snapshot)==0 && (snapshot.open_mode&0777)==0600,"actual mode0600 creation");
    need(owner_release(new_owner)==0,"created owner release");
    need(unlink(created)==0 && unlink(destination)==0,"private fixture cleanup");
    need(munmap(image,12288)==0 && close(image_fd)==0,"image cleanup");
    printf("{\"status\":\"PASS\",\"language\":\"%s\",\"snapshot_bytes\":128,"
           "\"image_bytes\":12288,\"raw_paths\":true,\"copied_input\":true,"
           "\"shared_coexistence\":true,\"conversion_contention\":true,"
           "\"bounded_lock\":true,\"alternate_name\":true,\"fd_closed\":true,"
           "\"mapping_released\":true,\"file_bytes_unchanged\":true,\"mode0600\":true}\n",
           TRNM_CALLER_LANGUAGE);
    return 0;
}
'''


def run_c_callers(directory, artifact):
    import json
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    artifact = Path(artifact).resolve(strict=True)
    contract.inspect_image(artifact.read_bytes())
    here = Path(contract.__file__).resolve().parent
    header = here / 'worker_journal_file.h'
    original_header = identity(header)
    copied_header = directory / header.name
    copied_header.write_bytes(header.read_bytes())
    source = CALLER_SOURCE
    for marker, entry in (('OPEN', 'open'), ('TRY', 'try_lock'), ('LOCK', 'lock_for_io'),
                          ('NAMED', 'check_named'), ('NAMED_AT', 'check_named_at'),
                          ('SNAPSHOT', 'snapshot'), ('RELEASE', 'release')):
        source = source.replace('@' + marker + '@', str(contract.ENTRIES[entry]))
    require('@' not in source, 'Unexpanded native caller entry')
    source_path = directory / 'caller.c'
    source_path.write_text(source)
    records = []
    for language, executable, standard in (('c11', 'cc', 'c11'), ('c++17', 'c++', 'c++17')):
        compiler = Path(shutil.which(executable) or executable).resolve(strict=True)
        unit = directory / ('c11' if language == 'c11' else 'cpp17')
        unit.mkdir()
        retained = unit / 'compiler-retained'
        retained.write_bytes(compiler.read_bytes())
        version, stdout, stderr = execute([compiler, '--version'], unit, 'compiler-version', timeout=10)
        require(version['exit_code'] == 0 and not version['timed_out'] and stdout and not stderr,
                'Native caller compiler identification failed')
        binary = unit / 'caller'
        command = [compiler, '-x', 'c' if language == 'c11' else 'c++', '-std=' + standard,
                   '-O2', '-Wall', '-Wextra', '-Werror', '-pedantic',
                   '-DTRNM_CALLER_LANGUAGE="' + language + '"', '-I', directory, source_path, '-o', binary]
        build, stdout, stderr = execute(command, unit, 'compile', timeout=30)
        require(build['exit_code'] == 0 and not build['timed_out'] and not stdout and not stderr,
                'Source-bound callable consumer did not compile: ' + language)
        working = unit / 'actual-owned-fixtures'
        working.mkdir(mode=0o700)
        run, stdout, stderr = execute([binary, artifact, working], unit, 'run', timeout=10)
        require(run['exit_code'] == 0 and not run['timed_out'] and stdout and not stderr,
                'Actual callable consumer failed: ' + language)
        observed = json.loads(stdout)
        require(observed == {'status': 'PASS', 'language': language, 'snapshot_bytes': 128,
            'image_bytes': 12288, 'raw_paths': True, 'copied_input': True, 'shared_coexistence': True,
            'conversion_contention': True, 'bounded_lock': True, 'alternate_name': True,
            'fd_closed': True, 'mapping_released': True, 'file_bytes_unchanged': True, 'mode0600': True},
            'Complete callable consumer result differs')
        require(identity(compiler) == identity(retained), 'Callable compiler changed during execution')
        records.append({'language': language, 'compiler': {'path': str(compiler), **identity(compiler)},
            'version': version, 'source': identity(source_path), 'header': original_header,
            'build': build, 'binary': identity(binary), 'run': run, 'observed': observed})
    require(identity(header) == original_header and identity(copied_header) == original_header,
            'Callable C header changed during execution')
    report = {'status': 'PASS', 'artifact': identity(artifact), 'source': identity(source_path),
              'header': original_header, 'callers': records}
    save(directory / 'report.json', report)
    return report



if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--read-only', action='store_true')
    args = parser.parse_args()
    proof = validate(args.output) if args.read_only else qualify(args.output)
    print(json.dumps({'status': proof['status'], 'cases': len(proof['cases']),
                      'protocol_controls': proof['protocol_controls']['controls'],
                      'c_callers': len(proof['c_callers']['callers']),
                      'readback_controls': proof['readback_controls']['controls']}, sort_keys=True))
