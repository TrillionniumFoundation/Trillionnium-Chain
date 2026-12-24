"""Bounded adapter to the existing native checkpoint CAS, not another journal.

The application profile is new. CP2R/CP2S and TRNMCP02 remain byte-for-byte the
existing formats. Only the native authority owns the mutable head. Immutable
objects must be durable before a CAS can refer to them.
"""

from dataclasses import dataclass
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import socket
import stat
import threading
import time
import uuid

from useful_learning_gate import integer, require, root


PROFILE = "trajectory-useful-learning-checkpoint-profile-v2"
OBJECT_DOMAIN = b"trajectory-useful-learning-owner-object-v2\0"
MAX_OBJECT_BYTES = 32 * 1024 * 1024
MAX_STORED_BYTES = 512 * 1024 * 1024
MAX_STORED_FILES = 16_384
CHECKPOINT_BYTES = 672
ZERO = bytes(32)


def canonical(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    require(len(raw) <= MAX_OBJECT_BYTES, "owner object capacity")
    return raw


def object_digest(raw):
    return hashlib.sha256(OBJECT_DOMAIN + raw).hexdigest()


def identity(value):
    return object_digest(canonical(value))


def _closed_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON field")
        result[key] = value
    return result


def decode(raw):
    require(type(raw) is bytes and len(raw) <= MAX_OBJECT_BYTES, "owner object capacity")
    value = json.loads(raw, object_pairs_hook=_closed_object)
    require(canonical(value) == raw, "noncanonical owner object")
    return value


class ImmutableObjects:
    """Private, no-replace evidence objects; no local HEAD or append journal."""

    def __init__(self, path, maximum_bytes=MAX_STORED_BYTES, maximum_files=MAX_STORED_FILES):
        integer(maximum_bytes, 1, MAX_STORED_BYTES, "object store byte capacity")
        integer(maximum_files, 3, MAX_STORED_FILES, "object store file capacity")
        self.maximum_bytes, self.maximum_files = maximum_bytes, maximum_files
        self.path = Path(path)
        require(self.path.is_absolute(), "absolute object directory required")
        self.fd = os.open(self.path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        self._identity = os.fstat(self.fd)
        self.lock_fd = None
        self._thread_lock = threading.Lock()
        try:
            self.revalidate()
            self.lock_fd = os.open(".materialize.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC,
                                   0o600, dir_fd=self.fd)
            self._lock_identity = os.fstat(self.lock_fd)
            self._check_lock()
            os.fsync(self.lock_fd)
            os.fsync(self.fd)
        except BaseException:
            if self.lock_fd is not None:
                os.close(self.lock_fd)
            os.close(self.fd)
            raise

    def revalidate(self):
        current = os.stat(self.path, follow_symlinks=False)
        require(stat.S_ISDIR(current.st_mode) and current.st_uid == os.geteuid()
                and stat.S_IMODE(current.st_mode) == 0o700, "private object directory required")
        require((current.st_dev, current.st_ino) == (self._identity.st_dev, self._identity.st_ino),
                "object directory identity changed")

    def close(self):
        if self.fd is not None:
            os.close(self.lock_fd)
            os.close(self.fd)
            self.fd = self.lock_fd = None

    def _check_lock(self):
        current = os.stat(".materialize.lock", dir_fd=self.fd, follow_symlinks=False)
        require(stat.S_ISREG(current.st_mode) and current.st_uid == os.geteuid()
                and stat.S_IMODE(current.st_mode) == 0o600, "private materialization lock required")
        require((current.st_dev, current.st_ino) == (self._lock_identity.st_dev, self._lock_identity.st_ino),
                "materialization lock identity changed")

    @contextmanager
    def _materializing(self):
        # This lock bounds artifact writes only. It never selects a state head.
        deadline = time.monotonic() + 5
        if not self._thread_lock.acquire(timeout=5):
            raise TimeoutError("materialization thread lock deadline")
        try:
            while True:
                try:
                    fcntl.flock(self.lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("materialization lock deadline") from None
                    time.sleep(0.005)
            try:
                self.revalidate()
                self._check_lock()
                yield
            finally:
                fcntl.flock(self.lock_fd, fcntl.LOCK_UN)
        finally:
            self._thread_lock.release()

    def _check_capacity(self, additional_bytes):
        count, size = 0, 0
        with os.scandir(self.fd) as entries:
            for entry in entries:
                count += 1
                require(count + 2 <= self.maximum_files, "object store file capacity exhausted")
                meta = entry.stat(follow_symlinks=False)
                require(stat.S_ISREG(meta.st_mode), "unexpected object store entry")
                size += meta.st_size
                require(size + additional_bytes <= self.maximum_bytes, "object store byte capacity exhausted")

    def get(self, key):
        root(key)
        self.revalidate()
        fd = os.open(key + ".json", os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK,
                     dir_fd=self.fd)
        with os.fdopen(fd, "rb") as stream:
            meta = os.fstat(stream.fileno())
            require(stat.S_ISREG(meta.st_mode) and meta.st_uid == os.geteuid()
                    and stat.S_IMODE(meta.st_mode) == 0o600, "private regular object required")
            require(meta.st_size <= MAX_OBJECT_BYTES, "owner object capacity")
            raw = stream.read(MAX_OBJECT_BYTES + 1)
        require(object_digest(raw) == key, "owner object identity differs")
        value = decode(raw)
        self.revalidate()
        return value

    def put(self, value):
        raw = canonical(value)
        key = object_digest(raw)
        with self._materializing():
            try:
                require(canonical(self.get(key)) == raw, "existing object differs")
                os.fsync(self.fd)
                return key
            except FileNotFoundError:
                pass
            self._check_capacity(len(raw))
            return self._write_new(key, raw)

    def _write_new(self, key, raw):
        temporary = ".pending-" + uuid.uuid4().hex
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
                     0o600, dir_fd=self.fd)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            try:
                os.link(temporary, key + ".json", src_dir_fd=self.fd, dst_dir_fd=self.fd,
                        follow_symlinks=False)
            except FileExistsError:
                require(canonical(self.get(key)) == raw, "existing object differs")
        finally:
            os.unlink(temporary, dir_fd=self.fd)
            os.fsync(self.fd)
        self.revalidate()
        return key


def _native_checksum(prefix):
    domain = b"trnm.external-node-checkpoint.value.v2"
    return hashlib.sha256(b"trnm.domain.hash.v1" + len(domain).to_bytes(8, "big") + domain
                          + len(prefix).to_bytes(8, "big") + prefix).digest()


def checkpoint_bytes(scope, policy_root, generation, predecessor, state_root, event_root):
    """Application mapping documented in DURABLE_OWNER.md; no chain/effect claim."""
    for value in (scope, policy_root, state_root, event_root):
        root(value)
    integer(generation, 0, 2**64 - 1, "checkpoint generation")
    require(type(predecessor) is bytes and len(predecessor) == 32, "checkpoint predecessor")
    require((generation == 0) == (predecessor == ZERO), "checkpoint predecessor generation")
    raw = bytearray(CHECKPOINT_BYTES)
    raw[:8] = b"TRNMCP02"

    def number(offset, value):
        raw[offset:offset + 8] = value.to_bytes(8, "big")

    def pin(offset, value):
        raw[offset:offset + 32] = bytes.fromhex(value)

    profile = identity(PROFILE)
    journal = identity([PROFILE, scope, "trial-state"])
    empty_effect_journal = identity([PROFILE, scope, "disabled-effects"])
    empty_effect = identity([PROFILE, "empty-effect-frontier"])
    number(8, 2)
    pin(16, scope)
    number(48, generation)
    raw[56:88] = predecessor
    for offset, value in ((88, journal), (120, profile), (160, state_root), (192, event_root),
                          (224, policy_root), (256, profile), (288, policy_root),
                          (320, state_root), (352, state_root), (384, event_root),
                          (424, state_root), (472, empty_effect_journal),
                          (504, identity([PROFILE, "no-external-effects"])), (536, scope),
                          (568, empty_effect_journal), (608, empty_effect)):
        pin(offset, value)
    for offset in (152, 416, 456):
        number(offset, generation)
    # No timestamp and no external-effect sequence are claimed.
    raw[640:] = _native_checksum(raw[:640])
    return bytes(raw)


@dataclass(frozen=True)
class Checkpoint:
    raw: bytes
    generation: int
    state_root: str
    event_root: str

    @property
    def head(self):
        return self.raw[640:].hex()


def decode_checkpoint(raw, scope, policy_root):
    require(type(raw) is bytes and len(raw) == CHECKPOINT_BYTES, "checkpoint length")
    generation = int.from_bytes(raw[48:56], "big")
    state_root, event_root = raw[424:456].hex(), raw[192:224].hex()
    expected = checkpoint_bytes(scope, policy_root, generation, raw[56:88], state_root, event_root)
    require(raw == expected, "checkpoint profile or integrity differs")
    return Checkpoint(raw, generation, state_root, event_root)


class CheckpointError(RuntimeError):
    pass


class CompareFailed(CheckpointError):
    pass


class NativeCheckpointClient:
    """Existing native bounded Unix protocol. Service admission remains external."""

    def __init__(self, socket_path, timeout_seconds=5.0):
        self.socket_path = os.fspath(socket_path)
        require(Path(self.socket_path).is_absolute(), "absolute checkpoint socket required")
        require(type(timeout_seconds) in (int, float) and 0 < timeout_seconds <= 60,
                "bounded checkpoint timeout")
        self.timeout_seconds = timeout_seconds

    def exchange(self, body):
        require(type(body) is bytes and 0 < len(body) <= 4096, "checkpoint request length")
        deadline = time.monotonic() + self.timeout_seconds
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as stream:
            stream.settimeout(self.timeout_seconds)
            stream.connect(self.socket_path)
            stream.sendall(len(body).to_bytes(4, "big") + body)

            def read_exact(length):
                data = bytearray()
                while len(data) < length:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise TimeoutError("checkpoint response deadline")
                    stream.settimeout(remaining)
                    part = stream.recv(length - len(data))
                    if not part:
                        raise CheckpointError("incomplete checkpoint response")
                    data.extend(part)
                return bytes(data)

            length = int.from_bytes(read_exact(4), "big")
            if not 0 < length <= 4096:
                raise CheckpointError("checkpoint response length")
            return read_exact(length)

    def _request(self, request):
        body = self.exchange(request)
        if len(body) < 8 or body[:5] != b"CP2S\x02" or body[6:8] != b"\0\0":
            raise CheckpointError("checkpoint response header")
        status = body[5]
        if status == 1 and len(body) == 8 + CHECKPOINT_BYTES:
            return body[8:]
        if len(body) != 8:
            raise CheckpointError("checkpoint response shape")
        if status == 2:
            return None
        if status == 3:
            return True
        if status == 4:
            raise CompareFailed("native compare failed")
        raise CheckpointError("native checkpoint refused: " + str(status))

    def load(self, scope):
        root(scope)
        value = self._request(b"CP2R\x02\x02\0\0\0" + bytes.fromhex(scope))
        if value is not None and type(value) is not bytes:
            raise CheckpointError("unexpected checkpoint load response")
        return value

    def compare_and_advance(self, expected, target):
        require(type(target) is bytes and len(target) == CHECKPOINT_BYTES, "checkpoint target")
        require(expected is None or (type(expected) is bytes and len(expected) == CHECKPOINT_BYTES),
                "checkpoint expected")
        body = b"CP2R\x02\x01" + bytes([int(expected is not None), 0, 0]) + target[16:48]
        value = self._request(body + (expected or b"") + target)
        if value is not True:
            raise CheckpointError("unexpected checkpoint compare response")
