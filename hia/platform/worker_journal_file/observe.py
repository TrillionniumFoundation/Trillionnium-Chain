"""Observe actual original/native file and lock operations in disposable processes."""
from pathlib import Path
import argparse
import array
import ctypes
import errno
import fcntl
import json
import os
import select
import socket
import stat
import struct
import subprocess
import threading
import time

from hia.platform.worker_journal_file import contract
from hia.platform.worker_journal_file.original import ROOT, digest, require, save

U64 = ctypes.c_uint64
PTR = ctypes.c_void_p
SENTINEL = 0x7162538495A6B7C8
LIBC = ctypes.CDLL(None, use_errno=True)
LIBC.mmap.argtypes = [PTR, ctypes.c_size_t, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_long]
LIBC.mmap.restype = PTR
LIBC.mprotect.argtypes = [PTR, ctypes.c_size_t, ctypes.c_int]
LIBC.munmap.argtypes = [PTR, ctypes.c_size_t]
LIBC.mincore.argtypes = [PTR, ctypes.c_size_t, PTR]
LIBC.syscall.restype = ctypes.c_long
LIBC.prctl.restype = ctypes.c_int

OPEN_CASES = (
    'open-readonly', 'open-readwrite', 'open-create', 'open-readonly-create',
    'open-nul', 'open-nul-readonly-create', 'open-empty', 'open-missing',
    'open-symlink', 'open-hardlink', 'open-directory', 'open-directory-write',
    'open-fifo', 'open-fifo-write', 'open-mode640', 'open-mode644',
    'open-mode660', 'open-mode602', 'open-mode000', 'open-foreign-owner',
    'open-raw-unix-name', 'open-trailing-slash', 'open-overlong-component',
)
NAMED_CASES = (
    'named-unchanged', 'named-replaced-inode', 'named-unlinked', 'named-symlink',
    'named-directory', 'named-mode-changed', 'named-hardlink-added', 'named-size-changed',
    'named-renamed-back',
)
NAMED_AT_CASES = ('named-at-renamed', 'named-at-wrong-inode', 'named-at-missing',
                  'named-at-raw-unix-name', 'named-at-nul', 'named-at-empty')
LOCK_CASES = (
    'lock-exclusive', 'lock-shared', 'lock-exclusive-conflict', 'lock-shared-conflict',
    'lock-shared-coexist', 'lock-conversion-conflict', 'lock-deadline', 'lock-delayed-release',
    'lock-release-authority', 'lock-repeat',
)
FAULT_CASES = (
    'fault-open-eacces', 'fault-open-eio', 'fault-flock-eintr', 'fault-flock-ebadf',
    'fault-flock-eio', 'fault-flock-again', 'fault-cold-statx-eperm',
    'fault-cold-statx-enosys', 'fault-warm-statx-eintr', 'fault-warm-statx-eio',
    'fault-named-statx-eio', 'fault-named-directory-opened-eio',
    'fault-named-missing-opened-eio', 'fault-close-eio',
)
SCENARIOS = (*OPEN_CASES, *NAMED_CASES, *NAMED_AT_CASES, *LOCK_CASES, *FAULT_CASES, 'independent-owners')
TRANSPORT_NOTIFICATIONS = ('stdin-eintr-first', 'stdin-eintr-after-byte', 'stdin-ebadf-first',
                           'stdin-ebadf-after-byte', 'stdout-ebadf', 'stdout-ebadf-newline')


def sealed(raw, label):
    fd = os.memfd_create(label, os.MFD_ALLOW_SEALING)
    offset = 0
    while offset < len(raw):
        count = os.write(fd, raw[offset:])
        require(count > 0, 'Short immutable image capture')
        offset += count
    os.fchmod(fd, 0o500)
    fcntl.fcntl(fd, getattr(fcntl, 'F_ADD_SEALS', 1033), 15)
    require(fcntl.fcntl(fd, getattr(fcntl, 'F_GET_SEALS', 1034)) == 15, 'Image descriptor not sealed')
    return fd


class Calls:
    def __init__(self, backend, artifact):
        raw = Path(artifact).read_bytes()
        self.backend = backend
        self.fd = sealed(raw, 'trnm-journal-' + backend)
        self.mapping = None
        if backend == 'native':
            contract.inspect_image(raw)
            self.base = LIBC.mmap(None, len(raw), 3, 2, self.fd, 0)
            require(self.base not in (None, 2**64-1), 'Native image mmap failed')
            require(LIBC.mprotect(self.base, 8192, 5) == 0, 'Native RX mprotect failed')
            mappings = [line for line in Path('/proc/self/maps').read_text().splitlines()
                        if self.base <= int(line.split('-', 1)[0], 16) < self.base + len(raw)]
            require(len(mappings) == 2 and mappings[0].split()[1] == 'r-xp'
                    and mappings[1].split()[1] == 'rw-p', 'Native code/state mapping permission differs')
            self.mapping = {'base': self.base, 'bytes': len(raw), 'maps': mappings, 'seals': 15}
            addresses = {name: self.base + offset for name, offset in contract.ENTRIES.items()}
            self.open = ctypes.CFUNCTYPE(U64, PTR, U64, U64, U64, PTR)(addresses['open'])
            self.try_lock = ctypes.CFUNCTYPE(U64, PTR, U64, PTR)(addresses['try_lock'])
            self.lock_for_io = ctypes.CFUNCTYPE(U64, PTR, U64)(addresses['lock_for_io'])
            self.check_named = ctypes.CFUNCTYPE(U64, PTR)(addresses['check_named'])
            self.check_named_at = ctypes.CFUNCTYPE(U64, PTR, PTR, U64)(addresses['check_named_at'])
            self.snapshot = ctypes.CFUNCTYPE(U64, PTR, PTR)(addresses['snapshot'])
            self.release = ctypes.CFUNCTYPE(U64, PTR)(addresses['release'])
        else:
            self.library = ctypes.CDLL('/proc/' + str(os.getpid()) + '/fd/' + str(self.fd))
            for name, arguments in (
                ('open', [PTR, U64, U64, U64, PTR]), ('try_lock', [PTR, U64, PTR]),
                ('lock_for_io', [PTR, U64]), ('check_named', [PTR]), ('check_named_at', [PTR, PTR, U64]),
                ('snapshot', [PTR, PTR]), ('release', [PTR]),
            ):
                function = getattr(self.library, 'trnm_original_journal_' + name)
                function.argtypes = arguments
                function.restype = U64
                setattr(self, name, function)

    def snap(self, owner):
        output = ctypes.create_string_buffer(b'\xa5' * 128, 128)
        code = self.snapshot(owner, output)
        require(code == 0, 'Live owner snapshot refused')
        return list(struct.unpack('<16Q', output.raw)), output.raw

    def opened(self, path, writable, create):
        output = PTR(SENTINEL)
        value = ctypes.create_string_buffer(path)
        start = time.monotonic_ns()
        code = self.open(value, len(path), writable, create, ctypes.byref(output))
        row = {'call': 'open', 'status': code, 'seconds': (time.monotonic_ns()-start)/1e9,
               'output_untouched_on_failure': code == 0 or output.value == SENTINEL}
        require(row['output_untouched_on_failure'], 'Failed open modified caller owner output')
        if code:
            return None, row
        require(output.value not in (None, SENTINEL), 'Successful open did not return an owned object')
        words, raw = self.snap(output.value)
        actual = os.fstat(words[2])
        facts = [actual.st_dev, actual.st_ino, actual.st_mode, actual.st_nlink, actual.st_uid, actual.st_size]
        require(words[0] == 0x31454c49464a5754 and words[3:6] == [len(path), writable, create]
                and words[7:13] == facts, 'Owned snapshot differs from actual opened descriptor')
        flags, fdflags = fcntl.fcntl(words[2], fcntl.F_GETFL), fcntl.fcntl(words[2], fcntl.F_GETFD)
        require(flags & os.O_NONBLOCK and fdflags & fcntl.FD_CLOEXEC
                and flags & os.O_ACCMODE == (os.O_RDWR if writable else os.O_RDONLY),
                'Actual descriptor flags differ from original open')
        row.update(snapshot_hex=raw.hex(), actual_metadata=facts, status_flags=flags, descriptor_flags=fdflags,
                   owner=output.value)
        return output.value, row

    def finish(self, owner, *, expected_close=True):
        words, raw = self.snap(owner)
        vector = ctypes.create_string_buffer(1)
        before = None
        if self.backend == 'native':
            before = LIBC.mincore(owner, 4096, vector)
            require(before == 0, 'Live native owner mapping is absent')
        code = self.release(owner)
        require(code == 0, 'Actual owner release failed')
        try:
            fcntl.fcntl(words[2], fcntl.F_GETFD)
            fd_closed = False
        except OSError as error:
            require(error.errno == errno.EBADF, 'Unexpected released descriptor observation')
            fd_closed = True
        require(fd_closed == expected_close, 'Release descriptor lifetime differs')
        after = None
        if self.backend == 'native':
            ctypes.set_errno(0)
            result = LIBC.mincore(owner, 4096, vector)
            after = [result, ctypes.get_errno()]
            require(after == [-1, errno.ENOMEM], 'Released native owner mapping remains')
        return {'call': 'release', 'status': code, 'fd_closed': fd_closed, 'snapshot_hex': raw.hex(),
                'native_mapping_before': before, 'native_mapping_after': after}


class Filter(ctypes.Structure):
    _fields_ = [('code', ctypes.c_ushort), ('jt', ctypes.c_ubyte), ('jf', ctypes.c_ubyte), ('k', ctypes.c_uint)]


class Program(ctypes.Structure):
    _fields_ = [('length', ctypes.c_ushort), ('filter', ctypes.POINTER(Filter))]


def deny_syscall(number, value, fd=None):
    """Apply real kernel errno refusal only inside this disposable observer."""
    require(number in (3, 73, 257, 332) and 0 < value <= 4095, 'Unexpected syscall fault')
    rows = [(0x20, 0, 0, 0)]
    if fd is None:
        rows += [(0x15, 0, 1, number), (6, 0, 0, 0x50000 | value), (6, 0, 0, 0x7fff0000)]
    else:
        rows += [(0x15, 0, 3, number), (0x20, 0, 0, 16), (0x15, 0, 1, fd),
                 (6, 0, 0, 0x50000 | value), (6, 0, 0, 0x7fff0000)]
    array = (Filter * len(rows))(*(Filter(*row) for row in rows))
    program = Program(len(rows), array)
    require(LIBC.prctl(38, 1, 0, 0, 0) == 0 and LIBC.syscall(317, 1, 0, ctypes.byref(program)) == 0,
            'Owned seccomp fault installation failed')
    return {'syscall': number, 'errno': value, 'fd': fd,
            'filter_hex': b''.join(struct.pack('<HBBI', *row) for row in rows).hex()}


def notify_transport(artifact, payload, name, directory, stem):
    """One real stream errno refusal; every other notification continues I/O."""
    from hia.platform.worker_subreaper_shared.controls import install_filter
    require(name in TRANSPORT_NOTIFICATIONS, 'Unknown actual standard-stream notification')
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / (stem + '.stdin.raw')).write_bytes(payload)
    number, selected_fd = (1, 1) if name.startswith('stdout') else (0, 0)
    rows = [(0x20, 0, 0, 0), (0x15, 0, 3, number), (0x20, 0, 0, 16),
            (0x15, 0, 1, selected_fd), (6, 0, 0, 0x7fc00000), (6, 0, 0, 0x7fff0000)]
    filter_raw = b''.join(struct.pack('<HBBI', *row) for row in rows)
    left, right = socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM)
    def setup():
        listener, actual_filter = install_filter(rows, 8)
        right.sendmsg([b'L' + actual_filter],
                      [(socket.SOL_SOCKET, socket.SCM_RIGHTS, array.array('i', [listener]))])
        os.close(listener)
        right.close()
    started = time.monotonic()
    process = subprocess.Popen([str(artifact)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, restore_signals=True, preexec_fn=setup,
        pass_fds=(right.fileno(),), env={'PATH': ''}, cwd=ROOT)
    right.close()
    listener = None
    events = []
    partial = name.endswith('after-byte')
    writes = [payload[:1], payload[1:]] if partial else [payload]
    tail_delivery = 'not-applicable'
    timed_out = False
    try:
        left.settimeout(5)
        message, ancillary, _, _ = left.recvmsg(1 + len(filter_raw), socket.CMSG_SPACE(4))
        require(message == b'L' + filter_raw and len(ancillary) == 1
                and ancillary[0][:2] == (socket.SOL_SOCKET, socket.SCM_RIGHTS),
                'Actual child notification filter/listener missing')
        descriptors = array.array('i')
        descriptors.frombytes(ancillary[0][2][:4])
        require(len(descriptors) == 1, 'Ambiguous actual child notification listener')
        listener = descriptors[0]
        process.stdin.write(writes[0])
        process.stdin.flush()
        if not partial:
            process.stdin.close()
            process.stdin = None
        deadline = started + 10
        while process.poll() is None and time.monotonic() < deadline:
            if not select.select([listener], [], [], .02)[0]:
                continue
            if process.poll() is not None:
                break
            incoming = bytearray(80)
            try:
                fcntl.ioctl(listener, 0xc0502100, incoming, True)
            except OSError as error:
                if error.errno in (errno.ENOENT, errno.EINTR):
                    continue
                raise
            identifier, pid, flags, nr, arch, ip, *arguments = struct.unpack('<QIIiIQ6Q', incoming)
            require(pid == process.pid and flags == 0 and nr == number and arch == 0xc000003e
                    and arguments[0] == selected_fd, 'Notification is not the owned standard-stream syscall')
            ordinal = len(events) + 1
            inject = ordinal == (2 if partial else 1)
            error = (errno.EINTR if 'eintr' in name else errno.EBADF) if inject else 0
            response = struct.pack('<QqiI', identifier, 0, -error, 0 if error else 1)
            fcntl.ioctl(listener, 0xc0182101, response)
            events.append({'request_hex': incoming.hex(), 'response_hex': response.hex(),
                           'ordinal': ordinal, 'errno': error, 'continue_actual_io': not bool(error),
                           'syscall': nr, 'requested_bytes': arguments[2]})
            if partial and ordinal == 2:
                tail_delivery = 'written'
                try:
                    process.stdin.write(writes[1])
                    process.stdin.flush()
                except BrokenPipeError:
                    tail_delivery = 'reader-exited'
                try:
                    process.stdin.close()
                except BrokenPipeError:
                    tail_delivery = 'reader-exited'
                process.stdin = None
        if process.poll() is None:
            timed_out = True
            process.kill()
        stdout, stderr = process.communicate(timeout=2)
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=2)
        if listener is not None:
            os.close(listener)
        left.close()
    for label, raw in (('stdout', stdout), ('stderr', stderr)):
        (directory / (stem + '.' + label + '.raw')).write_bytes(raw)
    receipt = {'argv': [str(artifact)], 'cwd': str(ROOT), 'timeout_seconds': 10,
        'seconds': time.monotonic()-started, 'exit_code': process.returncode, 'timed_out': timed_out,
        **{label + '_sha256': digest(raw) for label, raw in (('stdin', payload), ('stdout', stdout), ('stderr', stderr))},
        'environment': {'PATH': ''}, 'restore_signals': True,
        'notification_control': {'name': name, 'pid': process.pid, 'filter_hex': filter_raw.hex(),
            'events': events, 'stdin_writes_hex': [raw.hex() for raw in writes],
            'tail_delivery': tail_delivery, 'successful_io_fabricated': False}}
    save(directory / (stem + '.command.json'), receipt)
    return receipt, stdout, stderr


def observe(backend, artifact, scenario, directory):
    require(scenario in SCENARIOS and backend in ('original', 'native'), 'Unknown observation scenario')
    require(os.geteuid() != 0, 'Actual unprivileged metadata/permission controls require non-root')
    directory = Path(directory).absolute()
    directory.mkdir(parents=True, exist_ok=False)
    report_fd = os.open(directory / 'report.json', os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
    artifact_digest = digest(Path(artifact).read_bytes())
    calls = Calls(backend, artifact)
    path = os.fsencode(directory / 'journal')
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
    os.write(fd, b'actual-journal-bytes\n')
    os.close(fd)
    initial = Path(os.fsdecode(path)).read_bytes()
    steps, owners, competitors, threads = [], [], [], []
    fault = None
    writable, create = 0, 0
    if scenario in ('open-readwrite', 'open-directory-write', 'open-fifo-write'):
        writable = 1
    if scenario == 'open-create':
        os.unlink(path)
        writable = create = 1
    if scenario in ('open-readonly-create', 'open-nul-readonly-create'):
        create = 1
    if scenario.startswith('open-mode'):
        os.chmod(path, int(scenario.removeprefix('open-mode'), 8))
    if scenario == 'open-foreign-owner':
        path = os.fsencode(Path('/usr/bin/true').resolve(strict=True))
        require(os.stat(path).st_uid != os.geteuid(), 'Foreign-owner fixture unavailable')
    if scenario in ('open-directory', 'open-directory-write', 'open-fifo', 'open-fifo-write', 'open-missing'):
        os.unlink(path)
        if 'directory' in scenario:
            os.mkdir(path, 0o700)
        elif 'fifo' in scenario:
            os.mkfifo(path, 0o600)
    if scenario == 'open-hardlink':
        os.link(path, path + b'.link')
    if scenario == 'open-symlink':
        os.rename(path, path + b'.original')
        os.symlink(path + b'.original', path)
    if scenario in ('open-nul', 'open-nul-readonly-create'):
        path += b'\0tail'
    if scenario == 'open-empty':
        path = b''
    if scenario == 'open-trailing-slash':
        path += b'/'
    if scenario == 'open-overlong-component':
        path += b'a' * 256
    if scenario == 'open-raw-unix-name':
        rawpath = path + b'\xff\n'
        os.rename(path, rawpath)
        path = rawpath
    if scenario.startswith('fault-warm-statx'):
        warm, event = calls.opened(path, 0, 0)
        require(warm is not None, 'Actual statx warmup failed')
        steps += [dict(event, warmup=True), dict(calls.finish(warm), warmup=True)]
    if scenario in ('fault-open-eacces', 'fault-open-eio'):
        fault = deny_syscall(257, errno.EACCES if scenario.endswith('eacces') else errno.EIO)
    if scenario.startswith(('fault-cold-statx', 'fault-warm-statx')):
        value = {'eperm': errno.EPERM, 'enosys': errno.ENOSYS, 'eintr': errno.EINTR, 'eio': errno.EIO}[scenario.rsplit('-', 1)[1]]
        fault = deny_syscall(332, value)
    owner, event = calls.opened(path, writable, create)
    steps.append(event)
    if owner is not None:
        owners.append(owner)
        if scenario in NAMED_CASES:
            if scenario == 'named-replaced-inode':
                os.rename(path, path + b'.retained')
                with open(path, 'wb') as stream:
                    stream.write(b'other-inode')
            elif scenario == 'named-unlinked':
                os.unlink(path)
            elif scenario == 'named-symlink':
                os.rename(path, path + b'.retained')
                os.symlink(path + b'.retained', path)
            elif scenario == 'named-directory':
                os.rename(path, path + b'.retained')
                os.mkdir(path)
            elif scenario == 'named-mode-changed':
                os.chmod(path, 0o666)
            elif scenario == 'named-hardlink-added':
                os.link(path, path + b'.link')
            elif scenario == 'named-size-changed':
                with open(path, 'ab') as stream:
                    stream.write(b'more-bytes')
            elif scenario == 'named-renamed-back':
                os.rename(path, path + b'.retained')
                os.rename(path + b'.retained', path)
            steps.append({'call': 'check_named', 'status': calls.check_named(owner)})
        if scenario in NAMED_AT_CASES:
            selected = path + b'.destination'
            if scenario in ('named-at-renamed', 'named-at-raw-unix-name'):
                if scenario == 'named-at-raw-unix-name':
                    selected += b'\xff\n'
                os.rename(path, selected)
            elif scenario == 'named-at-wrong-inode':
                with open(selected, 'wb') as stream:
                    stream.write(b'other-file')
            elif scenario == 'named-at-nul':
                selected += b'\0tail'
            elif scenario == 'named-at-empty':
                selected = b''
            buffer = ctypes.create_string_buffer(selected)
            steps.append({'call': 'check_named_at', 'status': calls.check_named_at(owner, buffer, len(selected))})
        if scenario in LOCK_CASES or scenario.startswith('fault-flock'):
            if scenario in ('lock-exclusive-conflict', 'lock-shared-conflict', 'lock-shared-coexist',
                            'lock-conversion-conflict', 'lock-deadline', 'lock-delayed-release'):
                competitor = os.open(path, os.O_RDONLY | os.O_CLOEXEC)
                competitors.append(competitor)
                mode = fcntl.LOCK_SH if scenario in ('lock-shared-coexist', 'lock-conversion-conflict') else fcntl.LOCK_EX
                fcntl.flock(competitor, mode | fcntl.LOCK_NB)
                steps.append({'call': 'actual_competitor_lock', 'mode': mode})
            if scenario.startswith('fault-flock'):
                value = {'eintr': errno.EINTR, 'ebadf': errno.EBADF, 'eio': errno.EIO, 'again': errno.EAGAIN}[scenario.rsplit('-', 1)[1]]
                fault = deny_syscall(73, value)
            def attempt(exclusive):
                acquired = U64(SENTINEL)
                code = calls.try_lock(owner, exclusive, ctypes.byref(acquired))
                require(code == 0 or acquired.value == SENTINEL, 'Failed flock modified acquisition output')
                steps.append({'call': 'try_lock', 'exclusive': exclusive, 'status': code,
                              'acquired': acquired.value, 'output_untouched_on_failure': code == 0 or acquired.value == SENTINEL})
            if scenario in ('lock-deadline', 'lock-delayed-release'):
                if scenario == 'lock-delayed-release':
                    def release_competitor():
                        time.sleep(0.04)
                        fcntl.flock(competitors[0], fcntl.LOCK_UN)
                    thread = threading.Thread(target=release_competitor)
                    thread.start()
                    threads.append(thread)
                begin = time.monotonic_ns()
                code = calls.lock_for_io(owner, 1)
                steps.append({'call': 'lock_for_io', 'exclusive': 1, 'status': code,
                              'seconds': (time.monotonic_ns() - begin)/1e9})
            elif scenario == 'lock-conversion-conflict':
                attempt(0)
                attempt(1)
                fcntl.flock(competitors[0], fcntl.LOCK_UN)
                third = os.open(path, os.O_RDONLY | os.O_CLOEXEC)
                competitors.append(third)
                try:
                    fcntl.flock(third, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    available = True
                except BlockingIOError:
                    available = False
                steps.append({'call': 'actual_conversion_lock_probe', 'exclusive_available': available})
            else:
                attempt(0 if scenario in ('lock-shared', 'lock-shared-conflict', 'lock-shared-coexist') else 1)
                if scenario == 'lock-repeat':
                    attempt(1)
                    attempt(0)
        if scenario == 'fault-named-statx-eio':
            fault = deny_syscall(332, errno.EIO)
            steps.append({'call': 'check_named', 'status': calls.check_named(owner)})
        if scenario in ('fault-named-directory-opened-eio', 'fault-named-missing-opened-eio'):
            os.rename(path, path + b'.retained')
            if scenario == 'fault-named-directory-opened-eio':
                os.mkdir(path)
            words, _ = calls.snap(owner)
            fault = deny_syscall(332, errno.EIO, words[2])
            steps.append({'call': 'check_named', 'status': calls.check_named(owner)})
        if scenario == 'fault-close-eio':
            words, _ = calls.snap(owner)
            fault = deny_syscall(3, errno.EIO, words[2])
        steps.append(calls.finish(owner, expected_close=scenario != 'fault-close-eio'))
        owners.remove(owner)
        if scenario == 'lock-release-authority':
            competitor = os.open(path, os.O_RDONLY | os.O_CLOEXEC)
            competitors.append(competitor)
            fcntl.flock(competitor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            steps.append({'call': 'actual_post_release_lock', 'acquired': True})
    for thread in threads:
        thread.join(2)
        require(not thread.is_alive(), 'Owned unlock thread did not finish')
    for fd in competitors:
        os.close(fd)
    if scenario == 'independent-owners':
        barrier = threading.Barrier(8)
        outputs, errors = [None]*8, []
        def independent(index):
            try:
                pointer, opened = calls.opened(path, 0, 0)
                require(pointer is not None, 'Concurrent owner open refused')
                barrier.wait(timeout=3)
                acquired = U64(SENTINEL)
                code = calls.try_lock(pointer, 0, ctypes.byref(acquired))
                require(code == 0 and acquired.value == 1 and calls.check_named(pointer) == 0,
                        'Concurrent independent shared owner failed')
                outputs[index] = {'open': opened, 'release': calls.finish(pointer)}
            except BaseException as error:
                errors.append(type(error).__name__ + ': ' + str(error))
        workers = [threading.Thread(target=independent, args=(i,)) for i in range(8)]
        for thread in workers:
            thread.start()
        for thread in workers:
            thread.join(5)
        require(not errors and all(not thread.is_alive() for thread in workers) and all(outputs),
                'Independent actual threaded owners failed: ' + repr(errors))
        require(len({row['open']['owner'] for row in outputs}) == 8, 'Concurrent owners alias')
        steps.append({'call': 'independent_owners', 'rows': outputs})
    report = {'status': 'PASS', 'backend': backend, 'scenario': scenario, 'artifact_sha256': artifact_digest,
              'uid': os.geteuid(), 'steps': steps, 'fault': fault, 'mapping': calls.mapping,
              'fixture_initial_hex': initial.hex(), 'runtime_host_business_proxy': False}
    raw_report = (json.dumps(report, sort_keys=True, indent=2) + '\n').encode()
    position = 0
    while position < len(raw_report):
        count = os.write(report_fd, raw_report[position:])
        require(count > 0, 'Short actual observation publication')
        position += count
    os.close(report_fd)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend', choices=('original', 'native'), required=True)
    parser.add_argument('--artifact', type=Path, required=True)
    parser.add_argument('--scenario', choices=SCENARIOS, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = observe(args.backend, args.artifact, args.scenario, args.output)
    print(json.dumps({'status': result['status'], 'scenario': result['scenario'], 'steps': len(result['steps'])}, sort_keys=True))
