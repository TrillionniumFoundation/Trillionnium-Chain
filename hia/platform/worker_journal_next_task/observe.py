"""Ordinary original/HIA calls with actual private files and bounded evidence.

This observer never substitutes filesystem success, changes executable images,
or writes outside caller-owned buffers. Fault injection is not used here.
"""
from pathlib import Path
import argparse
import ctypes as C
import errno
import fcntl
import hashlib
import json
import os
import stat
import struct
import threading
import time

from hia.platform.worker_journal_next_task.qualification.parser_cases import retained, extended

GUARD = 0x1122334455667788
MAX_ID = (1 << 64) - 1
NEXT_MAGIC = int.from_bytes(b'WJNEXT1\0', 'little')
PARSE_MAGIC = int.from_bytes(b'WJSTATE1', 'little')
REASONS = {
    'EOF while parsing a list': 1, 'EOF while parsing an object': 2,
    'EOF while parsing a string': 3, 'EOF while parsing a value': 4,
    'expected `:`': 5, 'expected `,` or `]`': 6, 'expected `,` or `}`': 7,
    'expected ident': 8, 'expected value': 9, 'invalid escape': 10,
    'invalid number': 11, 'number out of range': 12, 'invalid unicode code point': 13,
    'control character (\\u0000-\\u001F) found while parsing a string': 14,
    'key must be a string': 15, 'lone leading surrogate in hex escape': 16,
    'trailing comma': 17, 'trailing characters': 18, 'unexpected end of hex escape': 19,
    'missing field `last_task_id`': 40, 'duplicate field `last_task_id`': 41,
    'invalid length 0, expected struct WorkerState with 1 element': 42,
}
FILESYSTEM_CASES = (
    'missing', 'missing-nested', 'existing', 'repeated', 'max-then-exhausted',
    'parent-0300-late-open-error', 'parent-no-write', 'parent-no-search',
    'state-no-read', 'state-directory', 'state-fifo', 'state-symlink', 'state-hardlink',
    'state-other-writable-before-capacity', 'state-group-writable',
    'state-owner-executable', 'state-owner-readonly',
    'sidecar-symlink', 'sidecar-hardlink', 'sidecar-directory', 'sidecar-fifo',
    'sidecar-other-writable', 'sidecar-no-write', 'sidecar-before-invalid-state',
    'path-empty', 'path-root', 'path-dot', 'path-parent', 'path-raw-nonutf8',
    'path-unicode', 'path-leading-dot', 'path-double-separator', 'path-parent-components',
    'path-parent-symlink', 'path-nul-basename', 'path-nul-parent',
    'path-trailing-slash-file', 'path-trailing-dot-file', 'path-trailing-dot-missing',
    'path-basename-too-long', 'path-sidecar-expansion-too-long',
    'held-sidecar-deadline', 'held-sidecar-release', 'held-state-file-is-not-sidecar',
    'concurrent-missing', 'concurrent-max-boundary', 'failed-later-work-does-not-reuse',
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + '\n')


def require(value, message):
    if not value:
        raise ValueError(message)


def canonical(value):
    return ('{\n  "last_task_id": ' + str(value) + '\n}\n').encode()


def diagnostic_result(value):
    """Normalize the real Rust Error's public text/category/position only."""
    if value['ok']:
        return {'status': 0, 'value': value['last_task_id']}
    message = value['message'].rsplit(' at line ', 1)[0]
    code, extra = REASONS.get(message), {}
    if code is None:
        require(message.startswith(('invalid type: ', 'invalid value: ')), 'Unmapped original diagnostic')
        unexpected, expected = message.split(', expected ', 1)
        code = 43 if expected == 'struct WorkerState' else 45 if message.startswith('invalid value: ') else 44
        require(expected in ('struct WorkerState', 'u64'), 'Original expected type changed')
        if 'floating point `' in unexpected:
            extra = {'kind': 5, 'bits': struct.unpack('<Q', struct.pack('<d', float(unexpected.split('`')[1])))[0]}
        elif 'integer `' in unexpected:
            number = int(unexpected.split('`')[1])
            extra = {'kind': 4 if number < 0 else 3, 'bits': number & MAX_ID}
        elif 'boolean `' in unexpected:
            extra = {'kind': 2, 'bits': int('`true`' in unexpected)}
        elif unexpected.endswith('null'):
            extra = {'kind': 1, 'bits': 0}
        elif unexpected.endswith('sequence'):
            extra = {'kind': 7, 'bits': 0}
        elif unexpected.endswith('map'):
            extra = {'kind': 8, 'bits': 0}
        elif 'string ' in unexpected:
            extra = {'kind': 6}
        else:
            raise ValueError('Unmapped original unexpected value: ' + message)
    return {'status': (9 << 32) | code, 'value': 0, 'line': value['line'], 'column': value['column'],
            'category': {'Syntax': 1, 'Data': 2, 'Eof': 3}[value['category']], 'code': code, **extra}


class Calls:
    def __init__(self, backend, artifact):
        require(backend in ('original', 'native'), 'Unknown callable backend')
        self.backend, self.artifact = backend, Path(artifact).resolve(strict=True)
        self.image = self.artifact.read_bytes()
        self.library = C.CDLL(str(self.artifact))
        prefix = 'trnm_original' if backend == 'original' else 'trnm_worker'
        self.next = getattr(self.library, prefix + '_journal_next_task_id_v1')
        self.next.argtypes = [C.c_void_p, C.c_uint64, C.c_void_p]
        self.next.restype = C.c_uint64
        self.parse = getattr(self.library, 'trnm_original_worker_state_parse_v1' if backend == 'original'
                             else 'trnm_worker_state_parse_v1')
        self.parse.argtypes = [C.c_void_p, C.c_uint64, C.c_void_p, C.c_void_p, C.c_uint64]
        self.parse.restype = C.c_uint64
        self.diagnostic = None
        if backend == 'original':
            self.diagnostic = self.library.trnm_original_worker_state_diagnostic_v1
            self.diagnostic.argtypes = [C.c_void_p, C.c_uint64, C.c_void_p, C.c_uint64]
            self.diagnostic.restype = C.c_uint64
        self.maps = [line for line in Path('/proc/self/maps').read_text().splitlines()
                     if str(self.artifact) in line]
        require(self.maps, 'Actual callable image mapping absent')
        self.runtime = {'artifact_sha256': sha(self.image), 'artifact_bytes': len(self.image),
                        'actual_maps': self.maps, 'uid': os.geteuid(),
                        'next_address': C.cast(self.next, C.c_void_p).value,
                        'parse_address': C.cast(self.parse, C.c_void_p).value}

    def finish(self):
        require(self.artifact.read_bytes() == self.image, 'Callable image changed during ordinary observations')

    def call(self, raw, parse=False):
        raw = bytes(raw)
        data = C.create_string_buffer(b'\xc7' + raw + b'\xd9')
        output = (C.c_uint64 * 12)(*([GUARD] * 12))
        scratch = C.create_string_buffer(b'\xb6' * (len(raw) + 2)) if parse else None
        started = time.monotonic()
        if parse:
            status = int(self.parse(C.addressof(data) + 1, len(raw), C.addressof(output) + 8,
                                    C.addressof(scratch) + 1, len(raw)))
        else:
            status = int(self.next(C.addressof(data) + 1, len(raw), C.addressof(output) + 8))
        elapsed = time.monotonic() - started
        words = list(output)[1:11]
        require(output[0] == output[11] == GUARD, 'Callable output guard changed')
        require(data.raw == b'\xc7' + raw + b'\xd9\0', 'Borrowed raw input changed')
        require(words[0] == (PARSE_MAGIC if parse else NEXT_MAGIC), 'Callable result magic differs')
        if status == 0:
            require(words[2:] == [0] * 8, 'Successful typed result contains stale error fields')
        else:
            require(words[1] == 0, 'Refused operation published an identity')
        result = {'status': status, 'words': words, 'result_with_guards_hex': bytes(output).hex(),
                  'input_after_hex': data.raw.hex(), 'seconds': elapsed}
        if parse:
            require(scratch.raw[:1] == scratch.raw[len(raw)+1:len(raw)+2] == b'\xb6'
                    and scratch.raw[-1:] == b'\0', 'Parser scratch guard changed')
            require(0 <= words[8] <= words[9] <= len(raw), 'Native token span lies outside actual input')
            result['scratch_edges_hex'] = (scratch.raw[:1] + scratch.raw[-2:]).hex()
        return result

    def observe_diagnostic(self, raw):
        require(self.diagnostic is not None, 'Diagnostic entry exists only in the original observer')
        data = C.create_string_buffer(raw)
        capacity = len(raw) * 8 + 2048
        output = C.create_string_buffer(b'\xa5' * (capacity + 2))
        count = int(self.diagnostic(data, len(raw), C.addressof(output)+1, capacity))
        require(0 < count <= capacity, 'Original diagnostic output exceeded actual allocated capacity')
        observed = output.raw[1:count+1]
        require(data.raw == raw + b'\0' and output.raw[:1] == b'\xa5'
                and output.raw[count+1:] == b'\xa5' * (capacity+1-count) + b'\0',
                'Original diagnostic observer changed borrowed storage')
        return {'raw_hex': observed.hex(), 'value': json.loads(observed), 'bytes': count,
                'capacity': capacity, 'unused_tail_sha256': sha(output.raw[count+1:])}


def parser_observations(backend, artifact, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    calls = Calls(backend, artifact)
    rows = []
    corpus = retained() + extended()
    require(len(corpus) == 29546, 'Full ordinary parser input roster differs')
    with (directory / 'rows.jsonl').open('w') as stream:
        for name, raw in corpus:
            row = {'name': name, 'input_hex': raw.hex(), 'call': calls.call(raw, parse=True)}
            if backend == 'original':
                row['diagnostic'] = calls.observe_diagnostic(raw)
                expected = diagnostic_result(row['diagnostic']['value'])
                actual = core_result(row['call'])
                require(all(actual[key] == value for key, value in expected.items()
                            if key not in ('kind', 'bits')), 'Original diagnostic adapter changed the derived result')
            stream.write(json.dumps(row, sort_keys=True, separators=(',', ':')) + '\n')
            stream.flush()
            rows.append(name)
    calls.finish()
    proof = {'schema': 'trnm.worker-journal-next-task-parser-observation.v1', 'status': 'PASS',
             'backend': backend, 'cases': len(rows), 'runtime': calls.runtime,
             'row_roster_sha256': sha(('\n'.join(rows)+'\n').encode()),
             'rows_sha256': sha((directory / 'rows.jsonl').read_bytes()),
             'fault_injection': False, 'illegal_memory_write_probe': False}
    save(directory / 'report.json', proof)
    return proof


def core_result(call):
    words = call['words']
    return dict(zip(('status', 'value', 'line', 'column', 'category', 'code', 'kind', 'bits',
                     'token_begin', 'token_end'), [call['status'], *words[1:]]))


def fact(path):
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return None
    kind = stat.S_IFMT(st.st_mode)
    row = {'kind': kind, 'mode': stat.S_IMODE(st.st_mode), 'uid': st.st_uid, 'gid': st.st_gid,
           'dev': st.st_dev, 'ino': st.st_ino, 'nlink': st.st_nlink, 'size': st.st_size}
    if stat.S_ISREG(st.st_mode):
        try:
            data = Path(os.fsdecode(path)).read_bytes()
            row.update(data_hex=data.hex(), data_sha256=sha(data))
        except PermissionError:
            row['read_errno'] = errno.EACCES
    if stat.S_ISLNK(st.st_mode):
        row['link_hex'] = os.fsencode(os.readlink(path)).hex()
    return row


def tree(root):
    root = os.fsencode(root)
    result = []
    def walk(folder, prefix):
        for name in sorted(os.listdir(folder)):
            path, relative = folder + b'/' + name, prefix + name
            value = fact(path)
            result.append({'path_hex': relative.hex(), **value})
            if value['kind'] == stat.S_IFDIR:
                try:
                    walk(path, relative+b'/')
                except PermissionError:
                    result[-1]['list_errno'] = errno.EACCES
    walk(root, b'')
    return result


def fixture_fds(root):
    prefix = os.fsencode(Path(root).resolve())
    result = []
    for name in os.listdir('/proc/self/fd'):
        path = '/proc/self/fd/' + name
        try:
            target = os.fsencode(os.readlink(path))
            if target.startswith(prefix):
                st = os.stat(path)
                result.append({'fd': int(name), 'path_hex': target.hex(), 'dev': st.st_dev,
                               'ino': st.st_ino, 'kind': stat.S_IFMT(st.st_mode),
                               'flags': fcntl.fcntl(int(name), fcntl.F_GETFL)})
        except FileNotFoundError:
            pass
    return sorted(result, key=lambda row: row['fd'])


def write_file(path, raw, mode=0o600):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, mode)
    try:
        position = 0
        while position < len(raw):
            count = os.write(fd, raw[position:])
            require(count > 0, 'Short ordinary fixture write')
            position += count
        os.fchmod(fd, mode)
    finally:
        os.close(fd)


def transaction_observations(backend, artifact, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    require(os.geteuid() != 0, 'Ordinary ownership/permission cases require a non-root actual user')
    calls = Calls(backend, artifact)
    old_cwd = os.getcwd()
    rows = []
    evidence = (directory / 'rows.jsonl').open('w', buffering=1)
    def record(row):
        evidence.write(json.dumps(row, sort_keys=True, separators=(',', ':')) + '\n')
        rows.append(row)
    try:
        for name, raw in retained():
            folder = directory / 'fixtures' / name
            folder.mkdir(parents=True, mode=0o700)
            os.chdir(folder)
            write_file(b'state', raw)
            before = tree(folder)
            call = calls.call(b'state')
            after = tree(folder)
            require(not fixture_fds(folder), 'Completed transaction retained an actual fixture descriptor')
            record({'name': name, 'raw_path_hex': b'state'.hex(), 'calls': [call],
                         'before': before, 'after': after, 'fixture_fds_after': []})
        for scenario in FILESYSTEM_CASES:
            folder = directory / 'fixtures' / scenario
            folder.mkdir(parents=True, mode=0o700)
            os.chdir(folder)
            path, state = b'state', b'{"last_task_id":41}'
            if scenario in ('missing', 'missing-nested', 'concurrent-missing'):
                state = None
            if scenario == 'missing-nested':
                path = b'a/b/state'
            if scenario == 'max-then-exhausted' or scenario == 'concurrent-max-boundary':
                state = b'{"last_task_id":18446744073709551614}'
            if scenario == 'path-raw-nonutf8':
                path = b'state-\xff-\xfe'
            if scenario == 'path-unicode':
                path = '目录-λ-状态'.encode()
            if scenario == 'path-leading-dot':
                os.mkdir(b'a', 0o700)
                path = b'./a/state'
            if scenario == 'path-double-separator':
                os.mkdir(b'a', 0o700)
                path = b'a///state'
            if scenario == 'path-parent-components':
                os.mkdir(b'a', 0o700)
                os.mkdir(b'a/b', 0o700)
                path = b'a/b/../state'
            if scenario == 'path-parent-symlink':
                os.mkdir(b'real', 0o700)
                os.symlink(b'real', b'alias')
                path = b'alias/state'
            if scenario.startswith('parent-'):
                os.mkdir(b'parent', 0o700)
                path = b'parent/state'
            if scenario.startswith('path-') and scenario in ('path-empty', 'path-root', 'path-dot', 'path-parent',
                    'path-nul-basename', 'path-nul-parent', 'path-basename-too-long',
                    'path-sidecar-expansion-too-long', 'path-trailing-dot-missing'):
                state = None
                path = {'path-empty': b'', 'path-root': b'/', 'path-dot': b'.', 'path-parent': b'..',
                        'path-nul-basename': b'state\0bad', 'path-nul-parent': b'a\0b/state',
                        'path-basename-too-long': b's'*256, 'path-sidecar-expansion-too-long': b's'*250,
                        'path-trailing-dot-missing': b'state/.'}[scenario]
            if state is not None:
                write_file(path, state)
            if scenario == 'state-directory':
                os.unlink(path)
                os.mkdir(path, 0o700)
            if scenario == 'state-fifo':
                os.unlink(path)
                os.mkfifo(path, 0o600)
            if scenario == 'state-symlink':
                os.rename(path, b'actual-state')
                os.symlink(b'actual-state', path)
            if scenario == 'state-hardlink':
                os.link(path, b'other-state-link')
            if scenario == 'state-other-writable-before-capacity':
                os.unlink(path)
                write_file(path, b'x'*4097, 0o666)
            if scenario == 'state-group-writable':
                os.chmod(path, 0o620)
            if scenario == 'state-owner-executable':
                os.chmod(path, 0o700)
            if scenario == 'state-owner-readonly':
                os.chmod(path, 0o400)
            if scenario == 'state-no-read':
                os.chmod(path, 0o200)
            sidecar = (os.path.dirname(path) + b'/' if os.path.dirname(path) else b'') + b'.' + os.path.basename(path) + b'.snapshot.lock'
            held = None
            held_evidence = None
            if scenario.startswith('sidecar-') or scenario in ('held-sidecar-deadline', 'held-sidecar-release',
                                                              'parent-0300-late-open-error'):
                write_file(sidecar, b'')
            if scenario == 'sidecar-symlink':
                os.rename(sidecar, b'actual-lock')
                os.symlink(b'actual-lock', sidecar)
            if scenario == 'sidecar-hardlink':
                os.link(sidecar, b'other-lock-link')
            if scenario == 'sidecar-directory':
                os.unlink(sidecar)
                os.mkdir(sidecar, 0o700)
            if scenario == 'sidecar-fifo':
                os.unlink(sidecar)
                os.mkfifo(sidecar, 0o600)
            if scenario == 'sidecar-other-writable':
                os.chmod(sidecar, 0o666)
            if scenario == 'sidecar-no-write':
                os.chmod(sidecar, 0o400)
            if scenario == 'sidecar-before-invalid-state':
                os.chmod(sidecar, 0o666)
                Path('state').write_bytes(b'invalid')
            if scenario in ('held-sidecar-deadline', 'held-sidecar-release', 'held-state-file-is-not-sidecar'):
                held_path = path if scenario == 'held-state-file-is-not-sidecar' else sidecar
                held = os.open(held_path, os.O_RDWR | os.O_CLOEXEC)
                fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
                probe = os.open(held_path, os.O_RDWR | os.O_CLOEXEC)
                try:
                    try:
                        fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except BlockingIOError as error:
                        st = os.fstat(held)
                        held_evidence = {'path_hex': held_path.hex(), 'fd': held, 'probe_errno': error.errno,
                                         'dev': st.st_dev, 'ino': st.st_ino, 'mode': st.st_mode}
                    else:
                        raise ValueError('Independent actual descriptor did not observe the held lock')
                finally:
                    os.close(probe)
            if scenario == 'path-trailing-slash-file':
                path += b'/'
            if scenario == 'path-trailing-dot-file':
                path += b'/.'
            before = tree(folder)
            modes = {'parent-0300-late-open-error': 0o300, 'parent-no-write': 0o500, 'parent-no-search': 0o600}
            permission = modes.get(scenario)
            if permission is not None:
                os.chmod(b'parent', permission)
            row = {'name': scenario, 'raw_path_hex': path.hex(), 'before': before, 'calls': [],
                   'actual_parent_mode_during_call': permission, 'held_lock': held_evidence}
            try:
                if scenario == 'held-sidecar-release':
                    def release_later():
                        time.sleep(0.075)
                        fcntl.flock(held, fcntl.LOCK_UN)
                    waiter = threading.Thread(target=release_later)
                    waiter.start()
                    row['calls'].append(calls.call(path))
                    waiter.join(timeout=2)
                    require(not waiter.is_alive(), 'Ordinary lock release thread did not finish')
                elif scenario.startswith('concurrent-'):
                    barrier = threading.Barrier(3)
                    results, failures = [], []
                    def simultaneous():
                        try:
                            barrier.wait(timeout=2)
                            results.append(calls.call(path))
                        except BaseException as error:
                            failures.append(repr(error))
                    threads = [threading.Thread(target=simultaneous) for _ in range(2)]
                    for thread in threads:
                        thread.start()
                    barrier.wait(timeout=2)
                    for thread in threads:
                        thread.join(timeout=3)
                    require(not failures and all(not t.is_alive() for t in threads) and len(results) == 2,
                            'Ordinary competing calls failed or remained active')
                    row['calls'] = sorted(results, key=lambda value: (value['status'], value['words'][1]))
                else:
                    row['calls'].append(calls.call(path))
                if scenario in ('repeated', 'max-then-exhausted', 'failed-later-work-does-not-reuse'):
                    row['between_visible_state'] = fact(path)
                    if scenario == 'failed-later-work-does-not-reuse':
                        try:
                            os.open(b'missing-unrelated-followup', os.O_RDONLY | os.O_CLOEXEC)
                        except OSError as error:
                            row['actual_unrelated_followup_errno'] = error.errno
                        else:
                            raise ValueError('Ordinary failed followup unexpectedly succeeded')
                    row['calls'].append(calls.call(path))
                if scenario == 'parent-0300-late-open-error':
                    row['between_visible_state'] = fact(path)
                    os.chmod(b'parent', 0o700)
                    row['calls'].append(calls.call(path))
            finally:
                if permission is not None:
                    os.chmod(b'parent', 0o700)
                if held is not None:
                    os.close(held)
            row['after'] = tree(folder)
            row['fixture_fds_after'] = fixture_fds(folder)
            require(not row['fixture_fds_after'], 'Returned transaction leaked an actual fixture descriptor')
            record(row)
            save(directory / 'partial.json', {'backend': backend, 'completed': len(rows), 'last': row})
    finally:
        evidence.close()
        os.chdir(old_cwd)
    calls.finish()
    proof = {'schema': 'trnm.worker-journal-next-task-transaction-observation.v1', 'status': 'PASS',
             'backend': backend, 'cases': len(rows), 'runtime': calls.runtime, 'rows': rows,
             'fault_injection': False, 'illegal_memory_write_probe': False,
             'runtime_host_business_proxy': False, 'power_loss_durability_claimed': False}
    save(directory / 'report.json', proof)
    return proof


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend', choices=('original', 'native'), required=True)
    parser.add_argument('--artifact', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--kind', choices=('parser', 'transactions'), required=True)
    args = parser.parse_args()
    observe = parser_observations if args.kind == 'parser' else transaction_observations
    proof = observe(args.backend, args.artifact, args.output)
    print(json.dumps({'status': proof['status'], 'cases': proof['cases'], 'backend': proof['backend']}, sort_keys=True))
