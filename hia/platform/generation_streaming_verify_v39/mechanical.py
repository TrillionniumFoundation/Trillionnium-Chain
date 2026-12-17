"""Mechanical carrier for the V39 execution tests; no business decisions."""
import _ctypes
import ctypes
import fcntl
import hashlib
import os
from pathlib import Path
import sqlite3

from hia.platform.generation_streaming_prepare_v32.error_abi import Kind
from hia.platform.generation_streaming_prepare_v32.fold_fixtures import (
    JOURNAL, NAMESPACE, OWNER, PROVIDER, h, text, u64)
from hia.platform.generation_streaming_prepare_v32.qualify_prepare import MechanicalObserver, word


def sha(raw):
    return hashlib.sha256(raw).digest()


def append_fixture(connection, payload):
    count, root = connection.execute('SELECT sequence,root FROM native_generation_meta_v2').fetchone()
    count += 1
    root = sha(NAMESPACE + JOURNAL + root + u64(count) + u64(len(payload)) + payload)
    connection.execute('INSERT INTO native_generation_events_v2 VALUES(?,?,?)', (count, payload, root))
    connection.execute('UPDATE native_generation_meta_v2 SET sequence=?,root=?', (count, root))


class Banks:
    def __init__(self):
        self.allocated = {}

    def __len__(self):
        return 46

    def __getitem__(self, index):
        if not isinstance(index, int) or not 0 <= index < 46:
            raise ValueError('Native bank request is outside the original allocation')
        if index not in self.allocated:
            self.allocated[index] = (ctypes.c_ubyte * 1048576)()
        return self.allocated[index]


class Images:
    def __init__(self, verify_image, fold_image):
        self.loaded, self.identities = [], {}
        addresses = set()
        try:
            for name, path in (('verify', verify_image), ('fold', fold_image)):
                path = Path(path)
                if path.is_symlink() or path.resolve(strict=True) != path:
                    raise ValueError('Native image path is not canonical')
                raw = path.read_bytes()
                fd = os.memfd_create('trnm-v39-' + name, os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
                try:
                    at = 0
                    while at < len(raw):
                        count = os.write(fd, raw[at:])
                        if count <= 0:
                            raise OSError('Short native image capture')
                        at += count
                    fcntl.fcntl(fd, getattr(fcntl, 'F_ADD_SEALS', 1033), 15)
                    if fcntl.fcntl(fd, getattr(fcntl, 'F_GET_SEALS', 1034)) != 15:
                        raise ValueError('Native image is not sealed')
                    library = ctypes.CDLL('/proc/self/fd/' + str(fd))
                except BaseException:
                    os.close(fd)
                    raise
                entry = library.f0
                entry.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
                entry.restype = ctypes.c_uint64
                address = ctypes.cast(entry, ctypes.c_void_p).value
                if address in addresses:
                    raise ValueError('Different native images resolved to one live entry')
                addresses.add(address)
                self.loaded.append((library, fd, path, raw))
                setattr(self, name, entry)
                self.identities[name] = {'path': str(path), 'bytes': len(raw),
                                        'sha256': sha(raw).hex(), 'sealed': True}
        except BaseException:
            self.close()
            raise

    def close(self):
        self.verify = self.fold = None
        changed = []
        for library, fd, path, raw in reversed(self.loaded):
            if path.read_bytes() != raw or os.pread(fd, len(raw), 0) != raw:
                changed.append(str(path))
            _ctypes.dlclose(library._handle)
            os.close(fd)
        self.loaded.clear()
        if changed:
            raise ValueError('Native image interval changed: ' + repr(changed))


class Observer(MechanicalObserver):
    def __init__(self, connection, path, images, case):
        self.connection, self.path, self.case = connection, Path(path), case
        self.prepare, self.fold = images.verify, images.fold
        self.coordinate = (ctypes.c_ubyte * 1048576)()
        self.state = (ctypes.c_ubyte * 1048576)()
        self.banks = Banks()
        self.slots, self.column, self.observation = {}, b'', None
        self.actions, self.commands, self.native_calls = {}, [], 0
        self.owner_calls, self.callback_trace, self.codec_errors = [], [], []
        self.retained, self.secondary, self.primary = {}, [], None
        self.committed, self.transaction, self.concurrent_history = None, None, None
        self.cleanup_started, self.injected = False, False
        self.clock_calls = self.verify_calls = self.rollback_attempts = self.commit_attempts = 0
        self.read_begins = self.read_commits = self.write_begins = 0
        self.entry_autocommit = not connection.in_transaction
        self.original_callback_error = RuntimeError(
            'original-v39-owner-' + (case.callback_failure or 'unused'))
        self.pages, self.string_pages = [], []

    def retain(self, kind, error):
        token = 0x390000 + len(self.retained) + 1
        self.retained[token] = (kind, error)
        if self.cleanup_started:
            self.secondary.append(token)
        elif self.primary is None:
            self.primary = token
        return u64(token) + u64(kind)

    def authorize(self, operation, one, two, database_name, trigger):
        fault = self.case.fault
        if operation == sqlite3.SQLITE_TRANSACTION:
            if one == 'ROLLBACK':
                self.rollback_attempts += 1
                if fault == 'deny-first-rollback' and self.rollback_attempts == 1:
                    return sqlite3.SQLITE_DENY
            if one == 'BEGIN':
                if fault == 'deny-initial-begin' and self.read_begins == 0:
                    return sqlite3.SQLITE_DENY
                if fault == 'deny-write-begin' and self.read_commits == 1:
                    return sqlite3.SQLITE_DENY
                if fault == 'deny-postcommit-begin' and self.committed is not None:
                    return sqlite3.SQLITE_DENY
            if one == 'COMMIT':
                self.commit_attempts += 1
                if ((fault == 'deny-initial-read-commit' and self.commit_attempts == 1)
                        or (fault == 'deny-write-commit' and self.transaction == 'write')
                        or (fault == 'deny-postcommit-read-commit' and self.committed is not None)):
                    return sqlite3.SQLITE_DENY
        if operation == sqlite3.SQLITE_INSERT and one == 'native_generation_events_v2' and fault == 'deny-insert':
            return sqlite3.SQLITE_DENY
        if operation == sqlite3.SQLITE_UPDATE and one == 'native_generation_meta_v2' and fault == 'deny-update':
            return sqlite3.SQLITE_DENY
        if (operation == sqlite3.SQLITE_READ and one == 'native_generation_meta_v2'
                and fault == 'deny-postcommit-read' and self.committed is not None):
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK

    def io(self, operation, raw):
        if operation == 13:
            if raw:
                raise ValueError('Cleanup marker has a payload')
            self.cleanup_started = True
            return u64(0)
        if operation == 12:
            if len(raw) != 24:
                raise ValueError('Malformed codec error constructor')
            selection = tuple(word(raw, at) for at in (0, 8, 16))
            self.codec_errors.append(selection)
            return self.retain(Kind.IO, OSError('native-selected codec ' + repr(selection)))
        if not self.injected and operation == 1 and self.case.bank_offset is not None:
            mode = word(self.coordinate, 80)
            if ((self.case.fault == 'expected-bank' and mode == 1)
                    or (self.case.fault == 'postcommit-bank' and mode == 2)):
                before = bytes(self.coordinate[2944:2984])
                self.banks[0][64 + self.case.bank_offset] ^= 1
                if bytes(self.coordinate[2944:2984]) != before:
                    raise ValueError('Bank negative control changed invocation head')
                self.injected = True
        if operation == 6 and self.case.fault == 'cas-zero' and not self.injected:
            if self.slots[word(raw)]['sql'].startswith('UPDATE native_generation_meta_v2'):
                self.connection.execute('UPDATE native_generation_meta_v2 SET root=?', (h('cas-other-root'),))
                self.injected = True
        try:
            return super().io(operation, raw)
        except sqlite3.Error as error:
            return self.retain(Kind.STORE, error)

    def write_concurrent(self):
        mode = self.case.concurrent
        if mode is None:
            return
        if self.connection.in_transaction:
            raise ValueError('Verifier callback ran with a SQLite transaction')
        f = self.case.fixture
        history = list(self.case.history)
        if mode == 'cancel':
            history.append(b'\5' + f.record + h('callback-cancel'))
        elif mode == 'same-verdict':
            history.append(f.verified(self.case.returned_verdict))
        elif mode == 'same-verdict-then-cancel':
            history.extend((f.verified(self.case.returned_verdict),
                            b'\5' + f.record + h('callback-cancel')))
        elif mode == 'other-verdict':
            from dataclasses import replace
            history.append(f.verified(replace(f.verdict, receipt=h('concurrent-other-receipt'))))
        elif mode == 'job-change':
            history[2] = b'\2' + f.record + f.statement[441:537] + text(b'concurrent-other-job')
        else:
            raise ValueError('Unrecognized concurrent fixture')
        with sqlite3.connect(str(self.path), isolation_level=None) as writer:
            writer.execute('BEGIN IMMEDIATE')
            if mode == 'job-change':
                writer.execute('DELETE FROM native_generation_events_v2')
                writer.execute('UPDATE native_generation_meta_v2 SET sequence=0,root=?', (bytes(32),))
                for raw in history:
                    append_fixture(writer, raw)
            else:
                for payload in history[len(self.case.history):]:
                    append_fixture(writer, payload)
            writer.execute('COMMIT')
        self.concurrent_history = tuple(history)

    def owner(self, action, raw):
        f, case = self.case.fixture, self.case
        self.owner_calls.append(action)
        self.callback_trace.append({'action': action, 'transaction': self.transaction,
                                    'in_transaction': self.connection.in_transaction,
                                    'input_bytes': len(raw), 'input_sha256': sha(raw).hex()})
        if action == 16:
            if raw:
                raise ValueError('Clock request has unexpected bytes')
            self.clock_calls += 1
            if self.clock_calls > 2:
                raise ValueError('Native verification called the clock more than twice')
            if case.callback_failure == 'clock-' + str(self.clock_calls):
                return self.retain(Kind.CALLBACK, self.original_callback_error)
            return u64(0) + case.clocks[self.clock_calls - 1]
        if action == 17:
            if raw != b'\2' + f.statement[1:33] or self.transaction != 'write':
                raise ValueError('Funding query differs from original source or write phase')
            if case.callback_failure == 'funding':
                return self.retain(Kind.CALLBACK, self.original_callback_error)
            self.observation = {'status': case.status_field, 'output': None,
                'owner': OWNER.hex(), 'provider': PROVIDER.hex(),
                'remaining': case.funding, 'deadline': 20}
            return u64(0) + case.anchor + raw + u64(1)
        if action == 36:
            wanted = f.statement + f.statement[441:537] + u64(len(f.job)) + f.job
            if (raw != wanted or self.transaction is not None or self.connection.in_transaction
                    or self.read_begins != 1 or self.read_commits != 1 or self.write_begins):
                raise ValueError('Actual verifier request/transaction boundary differs')
            self.verify_calls += 1
            if self.verify_calls != 1:
                raise ValueError('Native verification repeated the expensive owner callback')
            if case.callback_failure == 'verify':
                return self.retain(Kind.CALLBACK, self.original_callback_error)
            self.write_concurrent()
            return u64(0) + case.returned_verdict.fixed()
        raise ValueError('Native verification requested unadmitted owner action')

    def borrowed_page(self, action, raw):
        if len(raw) != 24:
            raise ValueError('Malformed borrowed page request')
        selector, offset, count = (word(raw, at) for at in (0, 8, 16))
        choices = self.case.evidence if action == 35 else (
            self.case.returned_verdict.profile, self.case.returned_verdict.sdk)
        if not 0 <= selector < len(choices):
            raise ValueError('Unknown borrowed source')
        source = choices[selector]
        if count > 65536 or offset > len(source) or count > len(source) - offset:
            raise ValueError('Borrowed evidence page escaped its actual source')
        row = {'source': selector, 'offset': offset, 'count': count, 'total': len(source)}
        (self.pages if action == 35 else self.string_pages).append(row)
        return u64(0) + u64(len(source)) + u64(count) + source[offset:offset + count]

    def run_verify(self, packet):
        response, just_write_committed = packet, False
        for _ in range(5_000_000):
            code = self.call(self.prepare, response, self.coordinate, self.state)
            if code in (0, 1):
                if self.slots:
                    raise ValueError('Native verification returned with live SQLite statements')
                self.exit_autocommit = not self.connection.in_transaction
                return code, bytes(self.coordinate[4096:4176] if code == 0 else self.coordinate[4200:4264])
            if code != 198:
                raise ValueError('V39 protocol fault: ' + repr((code, word(self.coordinate), word(self.coordinate, 64))))
            action, count = word(self.coordinate, 8), word(self.coordinate, 16)
            if count > len(self.coordinate) - 8192:
                raise ValueError('Native request escaped the response arena')
            raw = bytes(self.coordinate[8192:8192 + count])
            self.actions[action] = self.actions.get(action, 0) + 1
            prior_commit, just_write_committed = just_write_committed, False
            if 1 <= action <= 13:
                old_transaction = self.transaction
                response = self.io(action, raw)
                if action == 7 and response == u64(0):
                    if raw == b'BEGIN DEFERRED':
                        self.transaction = 'read'; self.read_begins += 1
                    elif raw == b'BEGIN IMMEDIATE':
                        self.transaction = 'write'; self.write_begins += 1
                    elif raw == b'COMMIT':
                        if old_transaction == 'write':
                            just_write_committed = True
                        elif old_transaction == 'read':
                            self.read_commits += 1
                        else:
                            raise ValueError('Native COMMIT had no admitted owned transaction')
                        self.transaction = None
                    elif raw == b'ROLLBACK':
                        self.transaction = None
            elif action in (16, 17, 36):
                response = self.owner(action, raw)
            elif action == 20:
                response = self.field(raw)
            elif action == 32:
                status = self.call(self.fold, raw, self.state, self.banks[0])
                if status == 198:
                    bank = word(self.state, 456)
                    status = self.call(self.fold, u64(3), self.state, self.banks[bank])
                    if status == 198:
                        raise ValueError('Fold requested a second nested bank')
                response = u64(status)
            elif action == 33:
                if not prior_commit or self.committed is not None or len(raw) != 40:
                    raise ValueError('Commit observation did not follow actual write COMMIT')
                self.committed, response = raw, u64(0)
            elif action == 34:
                if len(raw) != 24:
                    raise ValueError('Malformed bank read')
                bank, offset, size = (word(raw, at) for at in (0, 8, 16))
                if bank not in self.banks.allocated or size > 1048568 or offset + size > 1048576:
                    raise ValueError('Bank read exceeds an actually allocated region')
                response = u64(0) + bytes(self.banks[bank][offset:offset + size])
            elif action in (35, 37):
                response = self.borrowed_page(action, raw)
            elif action == 38:
                if raw:
                    raise ValueError('Internal continuation has payload')
                response = u64(0)
            else:
                raise ValueError('Native verification requested unknown action ' + str(action))
        raise ValueError('Native verification exceeded explicit observation guard')
