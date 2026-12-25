"""Actual immutable read ownership, original boundaries, and kernel-controlled races."""
from pathlib import Path
import argparse
import ctypes
import errno
import fcntl
import functools
import hashlib
import json
import os
import resource
import select
import signal
import socket
import stat
import struct
import threading
import time

from hia.platform.worker_journal_file_aarch64_v1 import observe as file_observe
from hia.platform.worker_journal_read_aarch64_v1 import contract
from hia.platform.worker_journal_read.original import digest, require, save
from hia.platform.worker_journal_read_aarch64_v1.notification import install_filter

U64, PTR, LIBC = ctypes.c_uint64, ctypes.c_void_p, file_observe.LIBC
SENTINEL = file_observe.SENTINEL
DETAIL_SENTINELS = (0x537CA6B148290FED, 0x8D2419CA70EF536B)
BASE_DATA = b'actual-read-data\n'
WHITE_SPACE = tuple(range(9, 14)) + (32, 0x85, 0xA0, 0x1680) + tuple(range(0x2000, 0x200B)) + (0x2028, 0x2029, 0x202F, 0x205F, 0x3000)
EXCLUDED_SPACE = (0, 0x1C, 0x1D, 0x1E, 0x1F, 0x180E, 0x200B, 0xFEFF)
UTF8 = {
    'utf8-continuation-lead': (b'\x80\n', 0, 1),
    'utf8-overlong-two': (b'\xc0\xaf\n', 0, 1),
    'utf8-overlong-three': (b'\xe0\x80\x80\n', 0, 1),
    'utf8-surrogate': (b'\xed\xa0\x80\n', 0, 1),
    'utf8-overlong-four': (b'\xf0\x80\x80\x80\n', 0, 1),
    'utf8-above-unicode': (b'\xf4\x90\x80\x80\n', 0, 1),
    'utf8-invalid-four-lead': (b'\xf5\x80\x80\x80\n', 0, 1),
    'utf8-ff': (b'\xff\n', 0, 1),
    'utf8-two-followed-lf': (b'\xc2\n', 0, 1),
    'utf8-three-followed-lf': (b'\xe1\x80\n', 0, 2),
    'utf8-four-followed-lf': (b'\xf1\x80\x80\n', 0, 3),
    'utf8-four-two-followed-lf': (b'\xf1\x80\n', 0, 2),
    'utf8-second-byte-ascii': (b'\xe1A\x80\n', 0, 1),
    'utf8-after-valid-prefix': (b'ok\n\xff\n', 3, 1),
    'utf8-truncated-two-before-lf-check': (b'\xc2', None, None),
    'utf8-truncated-three-before-lf-check': (b'\xe1\x80', None, None),
    'utf8-truncated-four-before-lf-check': (b'\xf1\x80\x80', None, None),
}
DATA_CASES = ('empty', 'one-line', 'two-lines', 'blank-lines', 'unicode-whitespace',
    'unicode-trim', 'unicode-exclusions', 'crlf', 'bare-cr', 'unicode-separators',
    'valid-utf8-extremes', 'utf8-chunk-boundary', 'rows-at-limit', 'rows-over-limit',
    'blank-rows-at-limit', 'bytes-at-limit', 'metadata-bytes-over-limit',
    'late-invalid-after-records', 'late-incomplete-after-records', 'late-invalid-at-byte-limit')
RAW_CASES = ('raw-valid', 'raw-missing', 'raw-missing-parent', 'raw-empty-path',
    'raw-nul', 'raw-directory', 'raw-symlink', 'raw-fifo', 'raw-hardlink',
    'raw-other-writable', 'raw-raw-unix-name', 'raw-lock-exclusive', 'raw-lock-shared',
    'raw-bytes-at-limit', 'raw-incomplete', 'raw-invalid-utf8', 'raw-rows-over-limit')
FD_CASES = ('borrowed-directory', 'borrowed-pipe', 'borrowed-socket', 'borrowed-writeonly',
    'borrowed-memfd', 'borrowed-null', 'borrowed-zero', 'borrowed-unadmitted', 'locked-result-retained')
RACE_CASES = ('grow-after-metadata', 'shrink-after-metadata', 'grow-over-capacity',
    'raw-replace-before-name', 'raw-replace-after-read', 'raw-unlink-after-read', 'raw-directory-after-read')
FAULT_CASES = ('metadata-eintr', 'metadata-eio', 'seek-eintr', 'seek-eio', 'seek-ebadf',
    'read-eintr', 'read-eio', 'read-ebadf', 'read-eagain', 'raw-open-eacces',
    'raw-open-enoent', 'raw-open-metadata-enoent', 'raw-flock-eintr', 'raw-flock-eio')
SCENARIOS = (*DATA_CASES, *UTF8, *RAW_CASES, *FD_CASES, *RACE_CASES, *FAULT_CASES)


def fixture_bytes(name):
    if name in UTF8:
        return UTF8[name][0]
    if name == 'empty':
        return b''
    if name == 'one-line':
        return b'one\n'
    if name == 'two-lines':
        return b'one\ntwo\n'
    if name == 'blank-lines':
        return b' \t\r\n\n \n'
    if name == 'unicode-whitespace':
        return ''.join(chr(c) + '\n' for c in WHITE_SPACE).encode()
    if name == 'unicode-trim':
        return '\u0085\u1680 value \u3000\u202f\n'.encode()
    if name == 'unicode-exclusions':
        return ''.join(chr(c) + '\n' for c in EXCLUDED_SPACE).encode()
    if name == 'crlf':
        return b'a\r\n\r\n b \r\n'
    if name == 'bare-cr':
        return b'a\rb\n'
    if name == 'unicode-separators':
        return 'a\u2028b\u2029c\n'.encode()
    if name == 'valid-utf8-extremes':
        return '\u007f\u0080\u07ff\u0800\ud7ff\ue000\uffff\U00010000\U0010ffff\n'.encode()
    if name == 'utf8-chunk-boundary':
        return b'a'*65535 + '\U0001f600\n'.encode()
    if name in ('rows-at-limit', 'rows-over-limit', 'raw-rows-over-limit'):
        return b'x\n' * (100000 + (name != 'rows-at-limit'))
    if name == 'blank-rows-at-limit':
        return b' \n'*100001 + b'x\n'*100000
    if name in ('bytes-at-limit', 'raw-bytes-at-limit'):
        return b'a'*(contract.MAX_BYTES-1) + b'\n'
    if name == 'raw-incomplete':
        return b'incomplete'
    if name == 'raw-invalid-utf8':
        return b'\xff\n'
    if name == 'metadata-bytes-over-limit':
        return b'\xff'*(contract.MAX_BYTES+1)
    if name == 'late-invalid-at-byte-limit':
        return b'a'*(contract.MAX_BYTES-2) + b'\xff\n'
    if name == 'late-invalid-after-records':
        return b'x\n'*100001 + b'\xff\n'
    if name == 'late-incomplete-after-records':
        return b'x\n'*100001 + b'last'
    if name in ('grow-after-metadata', 'grow-over-capacity'):
        return b'before\n'
    if name == 'shrink-after-metadata':
        return b'initial-content\n'
    return BASE_DATA


def mutated_bytes(name):
    if name == 'grow-after-metadata':
        return b'actual-grown-journal\n'
    if name == 'shrink-after-metadata':
        return b''
    if name == 'grow-over-capacity':
        return b'\0'*(contract.MAX_BYTES+1)
    return b'replaced-inode\n'


@functools.lru_cache(maxsize=None)
def expected(name):
    require(name in SCENARIOS, 'Unknown journal read scenario')
    data = fixture_bytes(name)
    status, detail, rows = 0, list(DETAIL_SENTINELS), 1
    if name in UTF8:
        if UTF8[name][1] is None:
            status = 3 << 32 | 9
        else:
            status, detail = 6 << 32, list(UTF8[name][1:])
    if name in ('empty', 'blank-lines', 'unicode-whitespace'):
        rows = 0
    if name in ('two-lines', 'crlf'):
        rows = 2
    if name == 'unicode-exclusions':
        rows = len(EXCLUDED_SPACE)
    if name in ('rows-at-limit', 'blank-rows-at-limit'):
        rows = 100000
    if name in ('rows-over-limit', 'raw-rows-over-limit'):
        status = 3 << 32 | 10
    if name == 'raw-incomplete':
        status = 3 << 32 | 9
    if name == 'raw-invalid-utf8':
        status, detail = 6 << 32, [0, 1]
    if name in ('metadata-bytes-over-limit', 'grow-over-capacity', 'borrowed-zero'):
        status = 3 << 32 | 8
    if name == 'late-invalid-after-records':
        status, detail = 6 << 32, [200002, 1]
    if name == 'late-invalid-at-byte-limit':
        status, detail = 6 << 32, [contract.MAX_BYTES-2, 1]
    if name == 'late-incomplete-after-records':
        status = 3 << 32 | 9
    if name in ('raw-missing', 'raw-missing-parent', 'raw-empty-path', 'raw-open-enoent',
                'raw-open-metadata-enoent', 'borrowed-null', 'shrink-after-metadata'):
        data, rows = b'', 0
    if name == 'grow-after-metadata':
        data = mutated_bytes(name)
    refusals = {'raw-nul': (3, 6), 'raw-directory': (3, 1), 'raw-symlink': (1, errno.ELOOP),
        'raw-fifo': (3, 1), 'raw-hardlink': (3, 2), 'raw-other-writable': (3, 2),
        'raw-lock-exclusive': (3, 5), 'borrowed-directory': (1, errno.EISDIR),
        'borrowed-pipe': (1, errno.ESPIPE), 'borrowed-socket': (1, errno.ESPIPE),
        'borrowed-writeonly': (1, errno.EBADF), 'raw-replace-before-name': (3, 4),
        'raw-replace-after-read': (3, 4), 'raw-unlink-after-read': (1, errno.ENOENT),
        'raw-directory-after-read': (3, 3), 'metadata-eintr': (1, errno.EINTR),
        'metadata-eio': (1, errno.EIO), 'seek-eintr': (1, errno.EINTR),
        'seek-eio': (1, errno.EIO), 'seek-ebadf': (1, errno.EBADF),
        'read-eio': (1, errno.EIO), 'read-ebadf': (1, errno.EBADF),
        'read-eagain': (1, errno.EAGAIN), 'raw-open-eacces': (1, errno.EACCES),
        'raw-flock-eintr': (2, errno.EINTR), 'raw-flock-eio': (2, errno.EIO)}
    if name in refusals:
        category, number = refusals[name]
        status = category << 32 | number
    return {'status': status, 'utf8_detail': detail,
            'result': None if status else {'bytes': len(data), 'sha256': digest(data), 'rows': rows},
            'initial_fixture': {'bytes': len(fixture_bytes(name)), 'sha256': digest(fixture_bytes(name))}}


class Calls(file_observe.Calls):
    def __init__(self, backend, artifact):
        if backend == 'original':
            super().__init__(backend, artifact)
        else:
            self.backend = backend
            raw = Path(artifact).read_bytes()
            contract.inspect_image(raw)
            self.fd = file_observe.sealed(raw, 'trnm-journal-read-' + backend)
            self.base = LIBC.mmap(None, len(raw), 3, 2, self.fd, 0)
            require(self.base not in (None, 2**64-1), 'Native read image mmap failed')
            require(LIBC.mprotect(self.base, contract.RX_BYTES, 5) == 0, 'Read image RX mprotect failed')
            mappings = [line for line in Path('/proc/self/maps').read_text().splitlines()
                        if self.base <= int(line.split('-', 1)[0], 16) < self.base + len(raw)]
            require(len(mappings) == 2 and mappings[0].split()[1] == 'r-xp'
                    and mappings[1].split()[1] == 'rw-p', 'Native read image permissions differ')
            self.mapping = {'base': self.base, 'bytes': len(raw), 'maps': mappings, 'seals': 15}
            for name, arguments in (
                ('open', [PTR, U64, U64, U64, PTR]), ('try_lock', [PTR, U64, PTR]),
                ('lock_for_io', [PTR, U64]), ('check_named', [PTR]), ('check_named_at', [PTR, PTR, U64]),
                ('snapshot', [PTR, PTR]), ('release', [PTR]),
            ):
                setattr(self, name, ctypes.CFUNCTYPE(U64, *arguments)(self.base + contract.FILE_ENTRIES[name]))
        for name, arguments in (
            ('read_raw', [PTR, U64, PTR, PTR]), ('read_locked', [PTR, PTR, PTR]),
            ('read_fd', [ctypes.c_int64, PTR, PTR]), ('snapshot', [PTR, PTR]),
            ('view', [PTR, PTR, PTR]), ('copy_chunk', [PTR, U64, PTR, U64, PTR]), ('release', [PTR]),
        ):
            attribute = 'result_' + name if name in ('snapshot', 'release') else name
            if backend == 'native':
                function = ctypes.CFUNCTYPE(U64, *arguments)(self.base + contract.ENTRIES[name])
            else:
                symbol = name.removeprefix('read_')
                function = getattr(self.library, 'trnm_original_journal_read_' + symbol)
                function.argtypes, function.restype = arguments, U64
            setattr(self, attribute, function)

    def result_observation(self, owner, directory, *, probe_write=True):
        target = ctypes.create_string_buffer(b'\xa5'*128, 128)
        require(self.result_snapshot(owner, target) == 0, 'Live read result snapshot refused')
        words = list(struct.unpack('<16Q', target.raw))
        data, length = PTR(SENTINEL), U64(SENTINEL)
        require(self.view(owner, ctypes.byref(data), ctypes.byref(length)) == 0
                and words[0] == contract.MAGIC and words[3] == length.value
                and words[10:12] == [contract.MAX_BYTES, contract.MAX_RECORDS]
                and words[13:] == [0, 0, 0], 'Read result view/snapshot differs')
        chunks, offset, hasher = [], 0, hashlib.sha256()
        with (directory / 'result.data.raw').open('xb') as stream:
            while offset < length.value:
                output = ctypes.create_string_buffer(b'\xa5'*(65536+17), 65536+17)
                written = U64(SENTINEL)
                require(self.copy_chunk(owner, offset, output, 65536, ctypes.byref(written)) == 0,
                        'Actual bounded result chunk refused')
                count = min(65536, length.value-offset)
                require(written.value == count and output.raw[count:] == b'\xa5'*(65536+17-count),
                        'Result chunk modified bytes outside its actual span')
                raw = output.raw[:count]
                require(raw == ctypes.string_at(data.value+offset, count), 'Chunk differs from actual immutable view')
                stream.write(raw); hasher.update(raw)
                chunks.append({'offset': offset, 'bytes': count, 'sha256': digest(raw), 'canary_unchanged': True})
                offset += count
        written = U64(SENTINEL)
        require(self.copy_chunk(owner, length.value, None, 0, ctypes.byref(written)) == 0 and written.value == 0,
                'Zero-capacity end-of-result copy differs')
        refused = ctypes.create_string_buffer(b'\xa5'*17, 17)
        written.value = SENTINEL
        require(self.copy_chunk(owner, length.value+1, refused, 17, ctypes.byref(written)) == 4 << 32
                and written.value == SENTINEL and refused.raw == b'\xa5'*17,
                'Out-of-range chunk refusal changed caller output')
        permissions, protection = None, None
        if self.backend == 'native':
            require(words[1] in (contract.RESULT_BYTES, contract.EMPTY_RESULT_BYTES)
                    and words[2] == contract.DATA_AT and data.value == owner+contract.DATA_AT
                    and words[6] == words[3] and words[8] in (0, 1) and words[9] == 1,
                    'Actual native result allocation/observation differs')
            permissions = []
            for line in Path('/proc/self/maps').read_text().splitlines():
                left, right = (int(value, 16) for value in line.split()[0].split('-'))
                if left < owner+words[1] and right > owner:
                    require(line.split()[1] == 'r--p', 'Returned native result remains writable')
                    permissions.append(line)
            require(permissions, 'Native result mapping is absent')
            if probe_write:
                child = os.fork()
                if child == 0:
                    ctypes.memset(data.value, 0, 1)
                    os._exit(90)
                waited, status = os.waitpid(child, 0)
                require(waited == child and os.WIFSIGNALED(status) and os.WTERMSIG(status) == signal.SIGSEGV,
                        'Actual immutable result write did not fault in the owned child')
                protection = {'pid': child, 'waited_pid': waited, 'wait_status': status, 'signal': signal.SIGSEGV,
                              'core_limit_bytes': 0, 'attempted_pointer': data.value}
        vector = ctypes.create_string_buffer(1)
        before = LIBC.mincore(owner, 4096, vector) if self.backend == 'native' else None
        code = self.result_release(owner)
        require(code == 0, 'Actual read result release failed')
        after = None
        if self.backend == 'native':
            ctypes.set_errno(0)
            after = [LIBC.mincore(owner, 4096, vector), ctypes.get_errno()]
            require(before == 0 and after == [-1, errno.ENOMEM], 'Result mapping lifetime differs')
        return {'snapshot_hex': target.raw.hex(), 'owner': owner, 'view_pointer': data.value,
                'data': {'bytes': length.value, 'sha256': hasher.hexdigest()}, 'chunks': chunks,
                'zero_capacity_at_end': True, 'invalid_offset_atomic': True,
                'readonly_maps': permissions, 'actual_write_protection': protection,
                'fork_probe_omitted_for_active_notifier': self.backend == 'native' and not probe_write,
                'release': {'status': code, 'native_mapping_before': before, 'native_mapping_after': after}}


class ActualControl:
    """A pre-existing unfiltered thread pauses actual calls; successes CONTINUE."""
    NUMBERS = (63, 62, 32, 56, 291)

    def __init__(self, name, path, fd, directory):
        self.name, self.path, self.target_fd, self.directory = name, path, fd, directory
        self.ready, self.done = threading.Event(), threading.Event()
        self.active, self.acted, self.named_calls = True, False, 0
        self.errors, self.events = [], []
        self.listener = None
        self.tid = threading.get_native_id()
        self.thread = threading.Thread(target=self.control, name='owned-journal-read-controller')
        self.thread.start()

    def attach(self):
        count = len(self.NUMBERS)
        self.rows = [(0x20, 0, 0, 0)] + [(0x15, count-index, 0, number)
                     for index, number in enumerate(self.NUMBERS)] + [
                     (6, 0, 0, 0x7fff0000), (6, 0, 0, 0x7fc00000)]
        self.listener, self.filter_raw = install_filter(self.rows, 8)
        self.ready.set()

    def choose(self, nr, args):
        name = self.name
        named = nr == 291 and ctypes.c_int32(args[0]).value == -100
        selected = self.target_fd is None or args[0] == self.target_fd
        if named:
            require(ctypes.string_at(args[1]) == os.fsencode(self.path), 'Named notification path differs')
            self.named_calls += 1
        if self.acted:
            return 0, None
        if name in ('grow-after-metadata', 'shrink-after-metadata', 'grow-over-capacity') and nr == 62 and selected:
            before = self.path.read_bytes()
            changed = mutated_bytes(name)
            self.path.write_bytes(changed)
            after = self.path.read_bytes()
            require(after == changed, 'Actual paused file mutation failed')
            (self.directory / 'mutation.before.raw').write_bytes(before)
            (self.directory / 'mutation.after.raw').write_bytes(after)
            self.acted = True
            return 0, {'kind': 'actual-inode-content-mutation-before-seek',
                       'before': {'bytes': len(before), 'sha256': digest(before)},
                       'after': {'bytes': len(after), 'sha256': digest(after)}}
        if name.startswith('raw-') and name in RACE_CASES and named:
            ordinal = 1 if name == 'raw-replace-before-name' else 2
            if self.named_calls == ordinal:
                before = os.stat(self.path)
                self.path.rename(self.path.with_name(self.path.name+'.retained-inode'))
                if name == 'raw-directory-after-read':
                    self.path.mkdir(mode=0o700)
                elif name != 'raw-unlink-after-read':
                    self.path.write_bytes(mutated_bytes(name));self.path.chmod(0o600)
                after = os.lstat(self.path) if self.path.exists() else None
                self.acted = True
                return 0, {'kind': 'actual-named-inode-change', 'named_check_ordinal': ordinal,
                    'before': [before.st_dev, before.st_ino, before.st_mode],
                    'after': None if after is None else [after.st_dev, after.st_ino, after.st_mode]}
        faults = {'metadata-eintr': (291, errno.EINTR), 'metadata-eio': (291, errno.EIO),
            'seek-eintr': (62, errno.EINTR), 'seek-eio': (62, errno.EIO), 'seek-ebadf': (62, errno.EBADF),
            'read-eintr': (63, errno.EINTR), 'read-eio': (63, errno.EIO), 'read-ebadf': (63, errno.EBADF),
            'read-eagain': (63, errno.EAGAIN), 'raw-open-eacces': (56, errno.EACCES),
            'raw-open-enoent': (56, errno.ENOENT), 'raw-open-metadata-enoent': (291, errno.ENOENT),
            'raw-flock-eintr': (32, errno.EINTR), 'raw-flock-eio': (32, errno.EIO)}
        if name in faults:
            number, error = faults[name]
            if nr == number and selected and not named:
                if nr == 56:
                    require(ctypes.string_at(args[1]) == os.fsencode(self.path), 'Controlled open path differs')
                if nr == 291 and args[0] < 3:
                    return 0, None
                self.acted = True
                return error, {'kind': 'actual-kernel-errno-once', 'errno': error}
        return 0, None

    def control(self):
        pending = None
        incoming = None
        try:
            require(self.ready.wait(5), 'Read syscall listener was not installed')
            while not self.done.is_set():
                if not select.select([self.listener], [], [], .02)[0]:
                    continue
                incoming = bytearray(80)
                try:
                    fcntl.ioctl(self.listener, 0xc0502100, incoming, True)
                except OSError as error:
                    if error.errno in (errno.EINTR, errno.ENOENT):
                        continue
                    raise
                identifier, tid, flags, nr, arch, ip, *args = struct.unpack('<QIIiIQ6Q', incoming)
                pending = identifier
                require(tid == self.tid and flags == 0 and nr in self.NUMBERS and arch == 0xc00000b7,
                        'Notification escaped the owned read thread')
                active = self.active
                error, action = self.choose(nr, args) if active else (0, None)
                response = struct.pack('<QqiI', identifier, 0, -error, 0 if error else 1)
                selected_path = None
                if nr == 56 or (nr == 291 and ctypes.c_int32(args[0]).value == -100):
                    selected_path = ctypes.string_at(args[1]).hex()
                event = {'request_hex': incoming.hex(), 'response_hex': response.hex(),
                         'syscall': nr, 'arguments': args, 'errno': error,
                         'continue_actual_io': not bool(error), 'action': action,
                         'observed_path_hex': selected_path}
                if active:
                    self.events.append(event)
                fcntl.ioctl(self.listener, 0xc0182101, response)
                pending = None
        except BaseException as error:
            self.errors.append(type(error).__name__ + ': ' + str(error))
            save(self.directory / 'controller-failure.json', {'errors': self.errors,
                 'request_hex': None if incoming is None else incoming.hex(), 'events': self.events})
            if pending is not None:
                try:
                    fcntl.ioctl(self.listener, 0xc0182101, struct.pack('<QqiI', pending, 0, -errno.EIO, 0))
                except OSError:
                    pass
            if self.listener is not None:
                os.close(self.listener)
                self.listener = None

    def close(self):
        self.active = False
        self.done.set();self.thread.join(5)
        require(not self.thread.is_alive(), 'Owned read syscall controller did not stop')
        if self.listener is not None:
            os.close(self.listener)
        require(not self.errors and self.acted, 'Actual read syscall control failed: ' + repr(self.errors))
        return {'name': self.name, 'tid': self.tid, 'filter_hex': self.filter_raw.hex(),
                'events': self.events, 'actual_action_count': sum(event['action'] is not None for event in self.events),
                'successful_io_fabricated': False}


def offset(fd):
    try:
        return {'value': os.lseek(fd, 0, os.SEEK_CUR), 'errno': 0}
    except OSError as error:
        return {'value': None, 'errno': error.errno}


def descriptors(exclude=()):
    result = {}
    for path in Path('/proc/self/fd').iterdir():
        if int(path.name) in exclude:
            continue
        try:
            result[path.name] = os.readlink(path)
        except FileNotFoundError:
            pass
    return result


def observe(backend, artifact, name, directory):
    require(backend in ('original', 'native') and name in SCENARIOS, 'Unknown actual read observation')
    require(os.geteuid() != 0, 'Original/native journal controls require an unprivileged executor')
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    directory = Path(directory).absolute()
    directory.mkdir(parents=True, exist_ok=False)
    report_fd = os.open(directory / 'report.json', os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
    calls = Calls(backend, artifact)
    held_bytes = os.fstat(calls.fd).st_size
    artifact_hash = digest(os.pread(calls.fd, held_bytes, 0))
    require(artifact_hash == digest(Path(artifact).read_bytes())
            and fcntl.fcntl(calls.fd, getattr(fcntl, 'F_GET_SEALS', 1034)) == 15,
            'Actual held original/native read artifact differs')
    path = directory / ('journal-\udcff' if name == 'raw-raw-unix-name' else 'journal')
    initial = fixture_bytes(name)
    path.write_bytes(initial);path.chmod(0o600)
    (directory / 'input.before.raw').write_bytes(path.read_bytes())
    selected = os.fsencode(path)
    raw = name.startswith('raw-')
    borrowed = None
    owned_file = None
    file_open = None
    file_release = None
    competitors, sockets, extra_fds = [], [], []
    if name in ('raw-directory', 'raw-fifo', 'borrowed-directory'):
        path.unlink()
        if 'directory' in name:
            path.mkdir(mode=0o700)
        else:
            os.mkfifo(path, 0o600)
    if name == 'raw-symlink':
        target = path.with_name('symlink-target')
        path.rename(target);path.symlink_to(target.name)
    if name in ('raw-hardlink', 'borrowed-unadmitted'):
        os.link(path, path.with_name('second-name'))
    if name in ('raw-other-writable', 'borrowed-unadmitted'):
        path.chmod(0o666)
    if name == 'raw-nul':
        selected += b'\0tail'
    if name == 'raw-empty-path':
        selected = b''
    if name == 'raw-missing':
        selected += b'.missing'
    if name == 'raw-missing-parent':
        selected = os.fsencode(directory / 'absent-parent' / 'journal')
    if name in ('raw-lock-exclusive', 'raw-lock-shared'):
        competitor = os.open(path, os.O_RDONLY | os.O_CLOEXEC)
        fcntl.flock(competitor, fcntl.LOCK_EX if name.endswith('exclusive') else fcntl.LOCK_SH)
        competitors.append(competitor)
    if name == 'locked-result-retained':
        owned_file, file_open = calls.opened(selected, 0, 0)
        require(owned_file is not None, 'Actual retained file owner open failed')
        borrowed = calls.snap(owned_file)[0][2]
    elif not raw:
        if name == 'borrowed-pipe':
            borrowed, writer = os.pipe()
            os.write(writer, BASE_DATA)
            extra_fds.append(writer)
        elif name == 'borrowed-socket':
            left, right = socket.socketpair()
            sockets.extend((left, right));borrowed = left.fileno()
            right.sendall(BASE_DATA)
        elif name == 'borrowed-memfd':
            borrowed = os.memfd_create('owned-journal-read-input', os.MFD_CLOEXEC)
            os.write(borrowed, initial)
        elif name in ('borrowed-null', 'borrowed-zero'):
            borrowed = os.open('/dev/null' if name.endswith('null') else '/dev/zero', os.O_RDONLY | os.O_CLOEXEC)
        else:
            borrowed = os.open(path, (os.O_WRONLY if name == 'borrowed-writeonly' else os.O_RDONLY) | os.O_CLOEXEC)
    metadata = None
    if borrowed is not None:
        actual = os.fstat(borrowed)
        metadata = [actual.st_dev, actual.st_ino, actual.st_mode, actual.st_nlink, actual.st_uid, actual.st_size]
        try:
            os.lseek(borrowed, 7, os.SEEK_SET)
        except OSError as error:
            require(error.errno == errno.ESPIPE, 'Unexpected initial borrowed offset failure')
    before_offset = offset(borrowed) if borrowed is not None else None
    owner, detail = PTR(SENTINEL), (U64*2)(*DETAIL_SENTINELS)
    path_buffer = ctypes.create_string_buffer(selected)
    control = None
    fds_before = descriptors()
    if name in (*RACE_CASES, *FAULT_CASES):
        control = ActualControl(name, path, borrowed, directory)
        control.attach()
    started = time.monotonic_ns()
    if raw:
        code = calls.read_raw(path_buffer, len(selected), ctypes.byref(owner), detail)
    elif owned_file is not None:
        code = calls.read_locked(owned_file, ctypes.byref(owner), detail)
    else:
        code = calls.read_fd(borrowed, ctypes.byref(owner), detail)
    seconds = (time.monotonic_ns()-started)/1e9
    if control is not None:
        control.active = False
    fds_after = descriptors(() if control is None else (control.listener,))
    require(fds_after == fds_before, 'Read call leaked or closed a descriptor outside its result owner')
    result = expected(name)
    require(code == result['status'] and list(detail) == result['utf8_detail'], 'Original/native read outcome differs: ' + name)
    require(code == 0 or owner.value == SENTINEL, 'Failed read changed caller result owner output')
    after_offset = offset(borrowed) if borrowed is not None else None
    borrowed_live = fcntl.fcntl(borrowed, fcntl.F_GETFD) >= 0 if borrowed is not None else None
    require(borrowed_live is not False, 'Read operation closed the borrowed descriptor')
    retained_after_file_release = None
    if owned_file is not None:
        file_release = calls.finish(owned_file)
        path.unlink()
        retained_after_file_release = True
    result_observation = None
    raw_source_closed = None
    if code == 0:
        require(owner.value not in (None, SENTINEL), 'Successful read omitted independent result ownership')
        if raw and backend == 'native':
            snapshot = (U64*16)()
            require(calls.result_snapshot(owner.value, snapshot) == 0, 'Native raw result snapshot refused')
            if snapshot[12] != 2**64-1:
                try:
                    fcntl.fcntl(snapshot[12], fcntl.F_GETFD)
                except OSError as error:
                    require(error.errno == errno.EBADF, 'Unexpected internal raw descriptor observation')
                    raw_source_closed = True
                else:
                    raise ValueError('Raw read retained its source descriptor')
            else:
                raw_source_closed = True
        result_observation = calls.result_observation(owner.value, directory, probe_write=control is None)
        words = struct.unpack('<16Q', bytes.fromhex(result_observation['snapshot_hex']))
        require(result_observation['data'] == {k: result['result'][k] for k in ('bytes', 'sha256')}
                and words[4] == result['result']['rows'], 'Actual returned bytes/rows differ from original case')
        if backend == 'native' and metadata is not None:
            require(words[7] == metadata[5] and words[12] == borrowed, 'Native initial metadata/source FD differs')
    for fd in competitors + extra_fds:
        os.close(fd)
    for selected_socket in sockets:
        selected_socket.close()
    if borrowed is not None and owned_file is None and not sockets:
        os.close(borrowed)
    controller = control.close() if control is not None else None
    report = {'schema': 'trnm.worker-journal-read-observation.v1', 'status': 'PASS',
        'backend': backend, 'scenario': name, 'artifact_sha256': artifact_hash, 'mapping': calls.mapping,
        'uid': os.geteuid(), 'runtime_host_business_proxy': False,
        'held_artifact': {'bytes': held_bytes, 'sha256': artifact_hash, 'seals': 15},
        'call': 'read_raw' if raw else ('read_locked' if owned_file is not None else 'read_fd'),
        'input_path_hex': selected.hex(), 'initial_fixture': result['initial_fixture'],
        'actual_borrowed_metadata': metadata, 'borrowed_fd': borrowed,
        'offset_before': before_offset, 'offset_after': after_offset, 'borrowed_fd_still_live': borrowed_live,
        'descriptors_before': fds_before, 'descriptors_after': fds_after,
        'read': {'status': code, 'utf8_detail': list(detail), 'seconds': seconds,
                 'owner_output_untouched_on_failure': code == 0 or owner.value == SENTINEL},
        'file_open': file_open, 'file_release': file_release,
        'result_retained_after_file_release_and_unlink': retained_after_file_release,
        'raw_native_source_closed_before_result_use': raw_source_closed,
        'result': result_observation, 'kernel_control': controller,
        'successful_io_fabricated': False, 'original_operation_bodies_unchanged': backend == 'original'}
    encoded = (json.dumps(report, sort_keys=True, indent=2)+'\n').encode()
    written = 0
    while written < len(encoded):
        count = os.write(report_fd, encoded[written:]);require(count > 0, 'Short read observation record')
        written += count
    os.close(report_fd)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--backend', required=True, choices=('original', 'native'))
    parser.add_argument('--artifact', required=True)
    parser.add_argument('--scenario', required=True, choices=SCENARIOS)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    observe(args.backend, args.artifact, args.scenario, args.output)


if __name__ == '__main__':
    main()
