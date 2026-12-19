"""Retain real original/native path-lock construction and independent readback."""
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
from hia.platform.worker_journal_lock import contract, verification
from hia.platform.worker_journal_lock.build import build
from hia.platform.worker_journal_lock.observe import SCENARIOS, tree, seed_file
from hia.platform.worker_journal_lock.original import (
    ROOT, HERE, ORIGINAL, compile_original, digest, execute, identity, require, save,
)
from hia.tools.ml_dsa_original import boundary_inputs, check_environment

FLAGS = ('runtime_host_business_proxy', 'runtime_host_language', 'whole_worker_native',
         'whole_journal_native', 'rust_retired', 'production_activation',
         'fault_injection', 'memory_write_fault_probe', 'allocator_failure_parity')
CLOSED_STDIO = {'closed-stdin': (0,), 'closed-stdout': (1,), 'closed-stderr': (2,),
                'closed-stdin-stdout': (0, 1), 'closed-stdin-stderr': (0, 2),
                'closed-stdout-stderr': (1, 2), 'closed-all-standard-fds': (0, 1, 2)}
PROTOCOLS = ('ordinary-try', 'ordinary-snapshot', 'retry-path', 'live-eof', 'empty',
             'unknown', 'partial-header', 'partial-path', 'unused-arg0', 'unused-arg1',
             'observe-without-owner', 'release-without-owner', 'duplicate-try',
             'duplicate-snapshot', 'observe-with-length', 'release-with-length',
             'invalid-args', 'readerless-stdout', 'stdout-enospc', 'stdin-directory',
             'try-length-u64max', 'try-length-highbit', 'snapshot-length-u64max',
             'snapshot-length-highbit', *CLOSED_STDIO)
MUTATIONS = ('missing-original-binary', 'missing-original-library', 'changed-original-declaration',
             'forged-rust-version', 'missing-native-object', 'changed-native-image',
             'missing-held-compiler', 'missing-emitter-call', 'forged-native-compiler-command',
             'empty-case-roster', 'correlated-wrong-errno', 'omitted-owner-unmap',
             'rwx-mapping', 'wrong-observer-command', 'missing-protocol-stream',
             'missing-c-consumer', 'changed-current-source', 'empty-repository-source-roster',
             'missing-linker-argv', 'correlated-compiler-wire', 'correlated-compiler-object',
             'missing-directory-std-source', 'correlated-missing-parent-creation',
             'false-retirement')

def source_paths():
    """Bind transitive in-repository Python imports and explicit non-Python inputs."""
    names = {'hia/platform/worker_journal_lock/' + name for name in contract.OWN_FILES}
    names.update('hia/' + name for name in contract.BUILD_INPUTS)
    names.update(contract.ROOT_INPUTS)
    names.update(boundary_inputs(ROOT))
    names.update(('hia/tests/test_worker_journal_lock.py', 'hia/components.json',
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
            if parts[3:] != ('observation.json',):
                continue
        if any(part == 'fixture' or part.endswith('-fixture') for part in parts) or (
                len(parts) >= 3 and parts[0] == 'c-callers' and parts[2] == 'work'):
            continue
        if path.is_file():
            rows[name] = identity(path)
    return rows


MAX64 = (1 << 64) - 1


def frame(command, path=b'', *, a=0, b=0, length=None):
    return struct.pack('<QQQQ', command, a, b, len(path) if length is None else length) + path


def protocol_spec(name):
    opened = frame(1, b'journal')
    close = frame(4)
    expected = [(0, 1, 1), (0, MAX64, 0)]
    payload, code, arguments = opened + close, 0, []
    if name == 'ordinary-try':
        payload = opened + frame(3) + close + opened + close
        expected = [(0, 1, 1), (0, MAX64, 1), (0, MAX64, 0), (0, 1, 1), (0, MAX64, 0)]
    elif name == 'ordinary-snapshot':
        opened_snapshot = frame(2, b'snapshot')
        payload = opened_snapshot + frame(3) + close + opened_snapshot + close
        expected = [(0, MAX64, present) for present in (1, 1, 0, 1, 0)]
    elif name == 'retry-path':
        payload = frame(1, b'bad\0path') + opened + close
        expected = [(3 << 32 | 6, MAX64, 0), (0, 1, 1), (0, MAX64, 0)]
    elif name == 'live-eof':
        payload, expected = opened, [(0, 1, 1)]
    elif name == 'empty':
        payload, expected = b'', []
    elif name == 'unknown':
        payload, code, expected = frame(9), 64, []
    elif name == 'partial-header':
        payload, code, expected = b'\x01' * 31, 64, []
    elif name == 'partial-path':
        payload, code, expected = frame(1, b'x', length=5), 64, []
    elif name in ('unused-arg0', 'unused-arg1'):
        payload, code, expected = frame(1, a=int(name.endswith('0')), b=int(name.endswith('1'))), 64, []
    elif name in ('observe-without-owner', 'release-without-owner'):
        payload, code, expected = frame(3 if name.startswith('observe') else 4), 64, []
    elif name in ('duplicate-try', 'duplicate-snapshot'):
        payload = opened + frame(1 if name.endswith('try') else 2, b'journal')
        code, expected = 64, [(0, 1, 1)]
    elif name in ('observe-with-length', 'release-with-length'):
        payload = opened + frame(3 if name.startswith('observe') else 4, b'x')
        code, expected = 64, [(0, 1, 1)]
    elif name == 'invalid-args':
        arguments, code, expected = ['unexpected'], 64, []
    elif name in ('readerless-stdout', 'stdout-enospc'):
        code, expected = 71, []
    elif name == 'stdin-directory':
        payload, code, expected = b'', 64, []
    elif '-length-' in name:
        length = MAX64 if name.endswith('u64max') else 1 << 63
        payload, code, expected = frame(1 if name.startswith('try') else 2, length=length), 71, []
    elif name in CLOSED_STDIO:
        if 0 in CLOSED_STDIO[name] or 1 in CLOSED_STDIO[name]:
            expected = []
    else:
        raise ValueError('Unknown ordinary path-lock control: ' + name)
    return payload, code, expected, arguments


def protocol_projection(raw):
    require(len(raw) % 128 == 0, 'Truncated ordinary native/original response')
    rows = []
    for offset in range(0, len(raw), 128):
        part = raw[offset:offset + 128]
        require(part[:8] == b'WJLOCK01', 'Ordinary response identity differs')
        words = list(struct.unpack('<16Q', part))
        require(words[3] in (0, 1), 'Invalid ordinary owner presence')
        if words[3]:
            require(words[4] == contract.MAGIC and stat.S_ISREG(words[9]) and words[10] == 1
                    and words[13:] == [1, 1, 2], 'Ordinary output omitted actual locked descriptor metadata')
        else:
            require(words[4:] == [0] * 12, 'Absent ordinary owner leaked a snapshot')
        rows.append([word for index, word in enumerate(words) if index not in (5, 7, 8)])
    return rows


def protocol_fixtures(directory):
    directory.mkdir(mode=0o700)
    for name, value in ((b'journal', b'protocol-lock-retained\n'),
                        (b'.snapshot.snapshot.lock', b'protocol-lock-retained\n'),
                        (b'snapshot', b'snapshot-destination-retained\n')):
        seed_file(os.fsencode(directory) + b'/' + name, value)


def run_protocols(directory, original, native):
    directory = Path(directory)
    rows = []
    for name in PROTOCOLS:
        at = directory / name
        at.mkdir(parents=True)
        payload, expected_code, expected_frames, arguments = protocol_spec(name)
        pair = {}
        for backend, artifact in (('original', original), ('native', native)):
            fixture = at / (backend + '-fixture')
            protocol_fixtures(fixture)
            before = tree(fixture)
            redirected = {}
            descriptor = None
            try:
                if name == 'readerless-stdout':
                    reader, descriptor = os.pipe()
                    os.close(reader)
                    redirected = {'stdout_fd': descriptor, 'stdout_sink': 'readerless-pipe'}
                elif name == 'stdout-enospc':
                    descriptor = os.open('/dev/full', os.O_WRONLY)
                    redirected = {'stdout_fd': descriptor, 'stdout_sink': '/dev/full'}
                elif name == 'stdin-directory':
                    descriptor = os.open(fixture, os.O_RDONLY | os.O_DIRECTORY)
                    redirected = {'stdin_fd': descriptor, 'stdin_source': 'private-directory'}
                receipt, stdout, stderr = execute([artifact, *arguments], at, backend,
                    stdin=payload, cwd=fixture, timeout=10, **redirected,
                    closed_standard_fds=CLOSED_STDIO.get(name, ()))
            finally:
                if descriptor is not None:
                    os.close(descriptor)
            after = tree(fixture)
            observation = {'before': before, 'after': after, 'projection': protocol_projection(stdout)}
            save(at / (backend + '-observation.json'), observation)
            require(receipt['exit_code'] == expected_code and not receipt['timed_out'] and not stderr
                    and before == after, 'Actual ordinary protocol behavior changed: ' + name + ':' + backend)
            frames = [list(struct.unpack_from('<QQQ', stdout, offset + 8)) for offset in range(0, len(stdout), 128)]
            require(frames == [list(item) for item in expected_frames], 'Ordinary response roster differs: ' + name)
            pair[backend] = observation
        require(pair['original'] == pair['native'], 'Ordinary executable effects differ: ' + name)
        rows.append({'name': name, 'same_original_result': True, 'frames': len(expected_frames),
                     'exit_code': expected_code})
    return {'status': 'PASS', 'controls': len(rows), 'fault_injection': False, 'rows': rows}


def verify_protocols(directory, proof, executed, artifacts):
    directory, executed = Path(directory), Path(executed)
    require(proof['status'] == 'PASS' and proof['controls'] == len(PROTOCOLS)
            and proof['fault_injection'] is False and [r['name'] for r in proof['rows']] == list(PROTOCOLS),
            'Complete ordinary protocol control roster omitted')
    for summary in proof['rows']:
        name = summary['name']
        payload, code, expected, arguments = protocol_spec(name)
        pair = {}
        for backend in ('original', 'native'):
            receipt, streams = verification.command(directory / name, backend,
                [artifacts[backend], *arguments], expected_code=code)
            require(receipt['cwd'] == str(executed / name / (backend + '-fixture'))
                    and receipt['timeout_seconds'] == 10 and streams['stdin'] == payload
                    and not streams['stderr'], 'Ordinary actual command/transport differs')
            if name in CLOSED_STDIO:
                require(receipt['closed_standard_fds_before_exec'] == list(CLOSED_STDIO[name])
                        and receipt['restore_signals'] is True, 'Actual closed standard FD control omitted')
            if name in ('readerless-stdout', 'stdout-enospc'):
                require(receipt['stdout_sink'] == ('readerless-pipe' if name == 'readerless-stdout' else '/dev/full')
                        and receipt['restore_signals'] is True and receipt['stdout_was_captured'] is False
                        and receipt['empty_stdout_raw_is_capture_placeholder'] is True,
                        'Actual kernel output sink evidence omitted')
            if name == 'stdin-directory':
                require(receipt['stdin_source'] == 'private-directory'
                        and receipt['empty_stdin_raw_is_capture_placeholder'] is True,
                        'Actual directory-input descriptor evidence omitted')
            raw = streams['stdout']
            projection = protocol_projection(raw)
            frames = [list(struct.unpack_from('<QQQ', raw, offset + 8)) for offset in range(0, len(raw), 128)]
            require(frames == [list(item) for item in expected], 'Ordinary exact operation response differs')
            observed = json.loads((directory / name / (backend + '-observation.json')).read_text())
            require(observed['projection'] == projection and observed['before'] == observed['after'],
                    'Normal execution altered the lock/destination bytes')
            require({bytes.fromhex(row['path_hex']): bytes.fromhex(row['data_hex'])
                     for row in observed['after']} == {
                        b'journal': b'protocol-lock-retained\n',
                        b'.snapshot.snapshot.lock': b'protocol-lock-retained\n',
                        b'snapshot': b'snapshot-destination-retained\n'},
                    'Actual ordinary private fixture bytes were omitted or fabricated')
            pair[backend] = observed
        require(pair['original'] == pair['native'] and summary == {
            'name': name, 'same_original_result': True, 'frames': len(expected), 'exit_code': code},
            'Original/native ordinary behavior differs')


CALLER_SOURCE = r'''
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "worker_journal_lock.h"
#include <errno.h>
#include <fcntl.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
#if defined(__cplusplus)
#define CHECK_LAYOUT static_assert
#else
#define CHECK_LAYOUT _Static_assert
#endif
CHECK_LAYOUT(sizeof(trnm_worker_journal_lock_snapshot) == 96, "snapshot size");
CHECK_LAYOUT(offsetof(trnm_worker_journal_lock_snapshot, fd) == 8, "fd offset");
CHECK_LAYOUT(offsetof(trnm_worker_journal_lock_snapshot, path_length) == 16, "path offset");
CHECK_LAYOUT(offsetof(trnm_worker_journal_lock_snapshot, size) == 64, "size offset");
CHECK_LAYOUT(offsetof(trnm_worker_journal_lock_snapshot, last_successful_lock_mode) == 88, "lock offset");
CHECK_LAYOUT(sizeof(trnm_worker_journal_try_lock_path_fn) == sizeof(uintptr_t), "function pointer ABI");
static void need(int okay, const char *message) {
    if (!okay) { fprintf(stderr, "%s errno=%d\n", message, errno); exit(2); }
}
static uint64_t clock_ns(void) {
    struct timespec now; need(clock_gettime(CLOCK_MONOTONIC, &now) == 0, "clock");
    return (uint64_t)now.tv_sec * UINT64_C(1000000000) + (uint64_t)now.tv_nsec;
}
static void released(trnm_worker_journal_lock_release_fn release,
                     trnm_worker_journal_lock_owner *owner, int fd) {
    need(release(owner) == 0, "release");
    errno = 0;
    need(fcntl(fd, F_GETFD) == -1 && errno == EBADF, "descriptor lifetime");
}
static trnm_worker_journal_lock_snapshot observe(trnm_worker_journal_lock_observe_fn query,
                                                trnm_worker_journal_lock_owner *owner) {
    struct { trnm_worker_journal_lock_snapshot value; unsigned char canary[17]; } output;
    struct stat actual; size_t index;
    memset(&output, 0xa5, sizeof(output));
    need(query(owner, &output.value) == 0, "query");
    for (index = 0; index < sizeof(output.canary); ++index)
        need(output.canary[index] == 0xa5, "snapshot canary");
    need(output.value.magic == UINT64_C(0x314b434f4c4a5754), "snapshot magic");
    need(fstat((int)output.value.fd, &actual) == 0, "real metadata");
    need(output.value.dev == (uint64_t)actual.st_dev && output.value.ino == (uint64_t)actual.st_ino
         && output.value.mode == (uint64_t)actual.st_mode && output.value.nlink == (uint64_t)actual.st_nlink
         && output.value.uid == (uint64_t)actual.st_uid && output.value.size == (uint64_t)actual.st_size,
         "actual metadata equality");
    need(S_ISREG(actual.st_mode) && actual.st_nlink == 1 && (actual.st_mode & 0022) == 0, "file policy");
    need(output.value.writable == 1 && output.value.create == 1
         && output.value.last_successful_lock_mode == 2, "owner lock state");
    { int flags = fcntl((int)output.value.fd, F_GETFL);
      need(flags >= 0 && (flags & O_ACCMODE) == O_RDWR && (flags & O_NONBLOCK)
           && (flags & O_NOFOLLOW) && fcntl((int)output.value.fd, F_GETFD) == FD_CLOEXEC,
           "real descriptor flags"); }
    return output.value;
}
int main(int argc, char **argv) {
    int fd; struct stat image_stat, directory_stat;
    unsigned char *image; uintptr_t function_address;
    trnm_worker_journal_try_lock_path_fn try_lock_path;
    trnm_worker_journal_lock_snapshot_fn lock_snapshot;
    trnm_worker_journal_lock_observe_fn query;
    trnm_worker_journal_lock_release_fn release;
    trnm_worker_journal_lock_owner *owner = NULL;
    trnm_worker_journal_lock_owner *other;
    uint64_t acquired = UINT64_MAX;
    uint8_t path[] = {'p','a','r','e','n','t','/','l',255};
    const uint8_t preserved_path[] = {'p','a','r','e','n','t','/','l',255};
    const uint8_t snapshot_path[] = "nested/target";
    trnm_worker_journal_lock_snapshot first, next, snapshot;
    uint64_t started, status;
    need(argc == 2, "arguments");
    umask(0027);
    fd = open(argv[1], O_RDONLY | O_CLOEXEC); need(fd >= 0, "image open");
    need(fstat(fd, &image_stat) == 0 && image_stat.st_size == @@IMAGE_BYTES@@, "image length");
    image = (unsigned char *)mmap(NULL, @@IMAGE_BYTES@@, PROT_READ | PROT_WRITE, MAP_PRIVATE, fd, 0);
    need(image != MAP_FAILED, "image map");
    need(close(fd) == 0 && mprotect(image, @@RX_BYTES@@, PROT_READ | PROT_EXEC) == 0, "RX image");
    function_address = (uintptr_t)(image + @@TRY@@); memcpy(&try_lock_path, &function_address, sizeof(try_lock_path));
    function_address = (uintptr_t)(image + @@LOCK@@); memcpy(&lock_snapshot, &function_address, sizeof(lock_snapshot));
    function_address = (uintptr_t)(image + @@QUERY@@); memcpy(&query, &function_address, sizeof(query));
    function_address = (uintptr_t)(image + @@RELEASE@@); memcpy(&release, &function_address, sizeof(release));
    need(try_lock_path(path, sizeof(path), &owner, &acquired) == 0 && acquired == 1 && owner != NULL, "raw path lock");
    memset(path, 0x5a, sizeof(path));
    first = observe(query, owner);
    need(first.path_length == sizeof(path), "copied raw path length");
    need(stat("parent", &directory_stat) == 0 && (directory_stat.st_mode & 0777) == 0750, "actual parent umask");
    other = (trnm_worker_journal_lock_owner *)(uintptr_t)UINT64_C(0x7162538495a6b7c8);
    acquired = UINT64_MAX;
    need(try_lock_path(preserved_path, sizeof(preserved_path), &other, &acquired) == 0
         && acquired == 0 && (uintptr_t)other == UINT64_C(0x7162538495a6b7c8), "busy publication");
    need(write((int)first.fd, "kept\n", 5) == 5, "owned journal bytes");
    released(release, owner, (int)first.fd);
    acquired = UINT64_MAX; owner = NULL;
    need(try_lock_path(preserved_path, sizeof(preserved_path), &owner, &acquired) == 0
         && acquired == 1 && owner != NULL, "reacquisition");
    next = observe(query, owner);
    need(next.dev == first.dev && next.ino == first.ino && next.size == 5, "persistent inode");
    { char bytes[5]; need(pread((int)next.fd, bytes, 5, 0) == 5 && memcmp(bytes, "kept\n", 5) == 0, "unchanged bytes"); }
    released(release, owner, (int)next.fd);
    owner = NULL;
    need(lock_snapshot(snapshot_path, sizeof(snapshot_path)-1, &owner) == 0 && owner != NULL, "snapshot lock");
    snapshot = observe(query, owner);
    need(lstat("nested/.target.snapshot.lock", &directory_stat) == 0
         && directory_stat.st_ino == (ino_t)snapshot.ino, "actual sidecar");
    other = (trnm_worker_journal_lock_owner *)(uintptr_t)UINT64_C(0x7162538495a6b7c8);
    started = clock_ns();
    status = lock_snapshot(snapshot_path, sizeof(snapshot_path)-1, &other);
    need(status == (UINT64_C(3)<<32 | 5) && clock_ns()-started >= UINT64_C(500000000)
         && (uintptr_t)other == UINT64_C(0x7162538495a6b7c8), "snapshot deadline");
    released(release, owner, (int)snapshot.fd);
    owner = NULL;
    need(lock_snapshot(snapshot_path, sizeof(snapshot_path)-1, &owner) == 0, "snapshot reacquisition");
    next = observe(query, owner);
    need(next.dev == snapshot.dev && next.ino == snapshot.ino, "stable snapshot sidecar");
    released(release, owner, (int)next.fd);
    other = (trnm_worker_journal_lock_owner *)(uintptr_t)UINT64_C(0x7162538495a6b7c8);
    acquired = UINT64_MAX;
    need(try_lock_path(NULL, 1, &other, &acquired) == UINT64_C(4)<<32
         && (uintptr_t)other == UINT64_C(0x7162538495a6b7c8) && acquired == UINT64_MAX, "invalid input refusal");
    need(try_lock_path(preserved_path, UINT64_MAX, &other, &acquired) == UINT64_C(4)<<32
         && (uintptr_t)other == UINT64_C(0x7162538495a6b7c8) && acquired == UINT64_MAX, "oversized ABI refusal");
    need(lock_snapshot(NULL, 1, &other) == UINT64_C(4)<<32
         && (uintptr_t)other == UINT64_C(0x7162538495a6b7c8), "snapshot ABI refusal");
    need(query(NULL, &next) == UINT64_C(4)<<32 && release(NULL) == UINT64_C(4)<<32, "null owner refusal");
    need(munmap(image, @@IMAGE_BYTES@@) == 0, "image cleanup");
    puts("{\"abi_layout\":true,\"raw_path_copy\":true,\"real_metadata\":true,\"busy_output_untouched\":true,"
         "\"stable_inode\":true,\"retained_bytes\":true,\"snapshot_sidecar\":true,\"snapshot_deadline\":true,"
         "\"fd_closed\":true,\"parent_umask\":true,\"invalid_abi_refused\":true,\"memory_write_fault_probe\":false}");
    return 0;
}
'''


def expanded_caller():
    raw = CALLER_SOURCE
    for name, value in {'IMAGE_BYTES': contract.IMAGE_BYTES, 'RX_BYTES': contract.RX_BYTES,
                        'TRY': contract.ENTRIES['try_lock_path'], 'LOCK': contract.ENTRIES['lock_snapshot'],
                        'QUERY': contract.ENTRIES['snapshot'], 'RELEASE': contract.ENTRIES['release']}.items():
        raw = raw.replace('@@' + name + '@@', str(value))
    require('@@' not in raw, 'Incomplete independent caller source')
    return raw.strip().encode() + b'\n'


CALLER_OBSERVATION = {
    'abi_layout': True, 'raw_path_copy': True, 'real_metadata': True,
    'busy_output_untouched': True, 'stable_inode': True, 'retained_bytes': True,
    'snapshot_sidecar': True, 'snapshot_deadline': True, 'fd_closed': True,
    'parent_umask': True, 'invalid_abi_refused': True, 'memory_write_fault_probe': False,
}


def run_c_callers(directory, artifact):
    directory = Path(directory)
    rows = []
    for tag, language, tool, suffix in (('c11', 'c11', 'gcc', '.c'), ('cpp17', 'c++17', 'g++', '.cpp')):
        at = directory / tag
        at.mkdir(parents=True)
        source = at / ('caller' + suffix)
        source.write_bytes(expanded_caller())
        (at / 'worker_journal_lock.h').write_bytes((HERE / 'worker_journal_lock.h').read_bytes())
        compiler = Path(shutil.which(tool) or tool).resolve(strict=True)
        shutil.copyfile(compiler, at / 'compiler-retained')
        compile_argv = [compiler, '-std=' + language, '-O2', '-Wall', '-Wextra', '-Werror', '-pedantic',
                        source, '-o', at / 'caller']
        receipt, stdout, stderr = execute(compile_argv, at, 'compile', timeout=30)
        require(receipt['exit_code'] == 0 and not receipt['timed_out'] and not stdout and not stderr,
                'Strict independent header consumer failed to compile: ' + language)
        work = at / 'work'
        work.mkdir(mode=0o700)
        receipt, stdout, stderr = execute([at / 'caller', artifact], at, 'run', timeout=10, cwd=work)
        require(receipt['exit_code'] == 0 and not receipt['timed_out'] and not stderr
                and json.loads(stdout) == CALLER_OBSERVATION, 'Actual C/C++ native consumer failed: ' + language)
        rows.append({'tag': tag, 'language': language, 'compiler': {'path': str(compiler), **identity(compiler)},
                     'artifact': identity(at / 'caller'), 'observed': json.loads(stdout)})
    return {'status': 'PASS', 'callers': rows}


def verify_callers(directory, proof, executed, artifact):
    directory, executed = Path(directory), Path(executed)
    require(proof['status'] == 'PASS' and [r['language'] for r in proof['callers']] == ['c11', 'c++17'],
            'Independent C/C++ consumer roster differs')
    for row, suffix in zip(proof['callers'], ('.c', '.cpp')):
        at, original = directory / row['tag'], executed / row['tag']
        require(row['tag'] == ('c11' if suffix == '.c' else 'cpp17')
                and (at / ('caller' + suffix)).read_bytes() == expanded_caller()
                and (at / 'worker_journal_lock.h').read_bytes() == (HERE / 'worker_journal_lock.h').read_bytes()
                and identity(at / 'compiler-retained') == {k: row['compiler'][k] for k in ('bytes', 'sha256')}
                and identity(at / 'caller') == row['artifact'] and row['observed'] == CALLER_OBSERVATION,
                'Real independent header/compiler/native consumer omitted')
        _, streams = verification.command(at, 'compile', [row['compiler']['path'], '-std=' + row['language'],
            '-O2', '-Wall', '-Wextra', '-Werror', '-pedantic', str(original / ('caller' + suffix)),
            '-o', str(original / 'caller')])
        require(not any(streams.values()), 'Strict C/C++ compiler streams differ')
        receipt, streams = verification.command(at, 'run', [str(original / 'caller'), artifact])
        require(receipt['cwd'] == str(original / 'work') and not streams['stdin'] and not streams['stderr']
                and json.loads(streams['stdout']) == CALLER_OBSERVATION, 'Actual C/C++ kernel observation omitted')


def validate(directory, *, negatives=True):
    out = Path(directory)
    proof = json.loads((out / 'qualification.json').read_text())
    require(proof['schema'] == 'trnm.worker-journal-lock-qualification.v1' and proof['status'] == 'PASS'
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
    artifacts = {'original': str(executed / 'original/journal-lock-reference.so'),
                 'original_identity': {k: original['artifacts']['cdylib'][k] for k in ('bytes', 'sha256')},
                 'native_identity': {k: native['artifact'][k] for k in ('bytes', 'sha256')},
                 'native': str(executed / 'native/owner.elf')}
    require([row['name'] for row in proof['cases']] == list(SCENARIOS), 'Complete original/native case roster differs')
    for row in proof['cases']:
        case = verification.case(out / 'cases' / row['name'], row['name'],
                                 executed / 'cases' / row['name'], interpreter['path'], artifacts)
        require(row == case, 'Retained operation/effect comparison differs: ' + row['name'])
    verify_protocols(out / 'protocol', proof['protocol_controls'], executed / 'protocol',
                     {'original': str(executed / 'original/journal-lock-reference'), 'native': artifacts['native']})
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


def qualify(directory):
    check_environment(ROOT, os.environ)
    out = new_output(Path(directory))
    proof = {'schema': 'trnm.worker-journal-lock-qualification.v1', 'status': 'RUNNING',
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
                     'original_identity': {k: proof['original']['artifacts']['cdylib'][k] for k in ('bytes', 'sha256')},
                     'native_identity': {k: proof['native']['artifact'][k] for k in ('bytes', 'sha256')}}
        rows = []
        for name in SCENARIOS:
            at = out / 'cases' / name
            for backend in ('original', 'native'):
                command = [interpreter, '-B', '-m', 'hia.platform.worker_journal_lock.observe',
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
            replace(filename, (json.dumps(value, sort_keys=True, indent=2) + '\n').encode())
        def sync_native():
            document('native/build.json', lambda value: value.update(proof['native']))
        if name == 'missing-original-binary':
            (at / 'original/journal-lock-reference').unlink()
        elif name == 'missing-original-library':
            filename = next(k for k in proof['original']['retained_dependency_inputs'] if '/libanyhow-' in k)
            (at / 'original' / filename).unlink()
        elif name == 'changed-original-declaration':
            filename = 'original/journal-lock-reference.rs'
            replace(filename, (at / filename).read_bytes().replace(b'fn try_lock_path', b'fn old_lock_path', 1))
        elif name == 'forged-rust-version':
            proof['original']['rustc_version'] = 'rustc 1.96.0 fabricated'
            document('original/original-build.json', lambda value: value.update(proof['original']))
        elif name == 'missing-native-object':
            (at / 'native/emitter.o').unlink()
        elif name == 'changed-native-image':
            raw = bytearray((at / 'native/owner.elf').read_bytes())
            raw[contract.ENTRY] ^= 1
            replace('native/owner.elf', bytes(raw))
        elif name == 'missing-held-compiler':
            (at / 'native/native-compiler.elf').unlink()
        elif name == 'missing-emitter-call':
            (at / 'native/emitter-calls/exact/output.after.raw').unlink()
        elif name == 'forged-native-compiler-command':
            proof['native']['compiler_invocation']['argv'] = ['python3', 'model.py']
            document('native/compiler-invocation.receipt.json', lambda value: value.update(
                proof['native']['compiler_invocation']))
            sync_native()
        elif name == 'empty-case-roster':
            proof['cases'] = []
        elif name in ('correlated-wrong-errno', 'omitted-owner-unmap', 'rwx-mapping',
                      'correlated-missing-parent-creation'):
            case_name = ('try-parent-loop' if name == 'correlated-wrong-errno' else
                         'try-nul-leaf' if name == 'correlated-missing-parent-creation' else 'try-new')
            summary = next(row for row in proof['cases'] if row['name'] == case_name)
            backends = ('original', 'native') if name.startswith('correlated-') else ('native',)
            for backend in backends:
                filename = 'cases/' + case_name + '/' + backend + '/observation.json'
                value = json.loads((at / filename).read_text())
                if name == 'correlated-wrong-errno':
                    value['operations'][0]['status'] = 1 << 32 | errno.ELOOP
                elif name == 'omitted-owner-unmap':
                    value['operations'][-1]['native_owner_maps_after'] = value['operations'][-1]['native_owner_maps_before']
                elif name == 'rwx-mapping':
                    value['native_maps'][0] = value['native_maps'][0].replace('r-xp', 'rwxp')
                else:
                    value['after'] = []
                value['normalized'] = verification.projected(value)
                summary[backend] = value
                replace(filename, (json.dumps(value, sort_keys=True, indent=2) + '\n').encode())
                stdout = (json.dumps({'status': 'PASS', 'scenario': case_name,
                                      'normalized': value['normalized']}, sort_keys=True) + '\n').encode()
                replace('cases/' + case_name + '/' + backend + '.stdout.raw', stdout)
                document('cases/' + case_name + '/' + backend + '.command.json',
                         lambda row: row.update(stdout_sha256=digest(stdout)))
        elif name == 'wrong-observer-command':
            document('cases/try-new/native.command.json', lambda value: value.update(argv=['true']))
        elif name == 'missing-protocol-stream':
            (at / 'protocol/ordinary-try/native.stdout.raw').unlink()
        elif name == 'missing-c-consumer':
            (at / 'c-callers/cpp17/caller').unlink()
        elif name == 'changed-current-source':
            filename = 'source/hia/platform/worker_journal_lock/observe.py'
            replace(filename, (at / filename).read_bytes() + b'\n# altered source\n')
        elif name == 'empty-repository-source-roster':
            proof['native']['repository_source_inputs'] = {}
            proof['native']['repository_source_after'] = {}
            sync_native()
        elif name == 'missing-linker-argv':
            proof['native']['emitter_link_receipt'].pop('argv')
            document('native/emitter-link.receipt.json', lambda value: value.pop('argv'))
            sync_native()
        elif name in ('correlated-compiler-wire', 'correlated-compiler-object'):
            wire = name == 'correlated-compiler-wire'
            filename = 'emitter.wire' if wire else 'emitter.o'
            stream = 'stdin' if wire else 'stdout'
            raw = bytearray((at / 'native' / filename).read_bytes()); raw[-1] ^= 1
            raw = bytes(raw)
            for target in ('native/' + filename, 'native/compiler-invocation.' + stream + '.raw'):
                replace(target, raw)
            proof['native']['compiler_invocation'][stream + '_sha256'] = digest(raw)
            document('native/compiler-invocation.receipt.json',
                     lambda value: value.update({stream + '_sha256': digest(raw)}))
            for receipt in (proof['native']['emitter'], proof['native']['emitter_object_receipt']):
                receipt['compiler_wire_sha256' if wire else 'object_sha256'] = digest(raw)
            if not wire:
                proof['native']['emitter_object_receipt']['artifact_sha256'] = digest(raw)
            document('native/emitter-object.receipt.json',
                     lambda value: value.update(proof['native']['emitter_object_receipt']))
            sync_native()
        elif name == 'missing-directory-std-source':
            (at / 'original/rust-std-source/fs.rs').unlink()
            proof['original']['rust_std_sources'].pop('fs.rs')
            document('original/original-build.json', lambda value: value.update(proof['original']))
        elif name == 'false-retirement':
            proof['rust_retired'] = True
        else:
            raise ValueError('Missing readback mutation implementation: ' + name)
        proof['retained_files'] = retained(at)
        save(at / 'qualification.json', proof)
        try:
            validate(at, negatives=False)
        except (ValueError, FileNotFoundError, KeyError) as error:
            rows.append({'name': name, 'refused': True, 'exception': type(error).__name__, 'message': str(error)})
        else:
            raise ValueError('Readback accepted manipulated evidence: ' + name)
    require(retained(out) == baseline and (out / 'qualification.json').read_bytes() == proof_raw,
            'Negative readback control modified the actual baseline')
    return {'status': 'PASS', 'controls': len(rows), 'baseline_unchanged': True, 'rows': rows}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--readback-only', action='store_true')
    args = parser.parse_args()
    result = validate(args.output) if args.readback_only else qualify(args.output)
    print(json.dumps({'status': result['status'], 'image_sha256': result['native']['artifact']['sha256'],
                      'cases': len(result['cases']), 'protocol_controls': len(PROTOCOLS),
                      'c_callers': len(result['c_callers']['callers']),
                      'reader_controls': result['readback_controls']['controls'],
                      'source_inputs': len(result['source_before'])}, sort_keys=True))
