"""Offline byte residency for two or more pinned TCV2 releases.

Input metadata must already have passed Rust decode and pin_for_owner.
This code projects the chunk lists, checks actual bytes and keeps local reader
generations coherent. No transport, durable CURRENT or execution rights.
"""
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256, sha512
from threading import Lock
from types import MappingProxyType
from typing import Callable, Mapping


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


class _Reader:
    def __init__(self, wire, magic, limit):
        require(type(wire) is bytes and len(wire) <= limit and wire.startswith(magic),
                "wire header/limit")
        self.wire, self.pos = wire, len(magic)

    def take(self, n):
        start = self.pos
        self.pos += n
        require(self.pos <= len(self.wire), "short field")
        return self.wire[start:self.pos]

    def number(self, n):
        return int.from_bytes(self.take(n), "big")

    def frame(self):
        return self.take(self.number(4))

    def finish(self):
        require(self.pos == len(self.wire), "trailing bytes")


@dataclass(frozen=True)
class Chunk:
    size: int
    legacy: bytes
    content: bytes


@dataclass(frozen=True)
class _Member:
    locator: bytes
    size: int
    legacy: bytes
    content: bytes
    chunks: tuple[Chunk, ...]


def _project(wire, pin):
    # The owner pins every byte, including opaque TMR1/TCD1. Only the upstream
    # owners validate roles, dependencies, lineage and composition semantics.
    v2 = _Reader(wire, b"TCV2", 24 << 20)
    require(type(pin) is bytes and sha512(
        b"TRNM/Cell/CompleteVersionContent/v2\0" + wire).digest() == pin, "TCV2 pin")
    v1 = _Reader(v2.frame(), b"TCV1", 8 << 20)
    require(v1.frame().startswith(b"TMR1") and v1.frame().startswith(b"TCD1"),
            "model/environment framing")
    count = v1.number(2)
    require(1 <= count <= 512 and v2.number(2) == count, "member count")
    members = []
    for _ in range(count):
        manifest = v1.frame()
        locator = sha256(b"trnm.cell-manifest.v1\0" + manifest).digest()
        require(v2.take(32) == locator and (not members or members[-1].locator < locator),
                "manifest roster")
        strong = v2.take(64)
        cell = _Reader(manifest, b"TCM1", 1 << 20)
        family_size = cell.number(1)
        require(1 <= family_size <= 64, "family length")
        cell.take(family_size + 5 * 32)
        size, legacy = cell.number(8), cell.take(32)
        step, n = cell.number(4), cell.number(4)
        require(16384 <= step <= (4 << 20) and step & (step - 1) == 0, "chunk size")
        require(1 <= n <= 16384 and (size + step - 1) // step == n == v2.number(4),
                "chunk count")
        chunks = []
        for i in range(n):
            length = cell.number(4)
            require(length == min(step, size - i * step), "chunk extent")
            chunks.append(Chunk(length, cell.take(32), v2.take(64)))
        cell.finish()
        members.append(_Member(locator, size, legacy, strong, tuple(chunks)))
    v1.finish()
    v2.finish()
    return members


@dataclass(frozen=True)
class View:
    revision: int
    pin: bytes
    files: Mapping[bytes, tuple[bytes, ...]]


@dataclass(frozen=True)
class Receipt:
    revision: int
    pin: bytes
    fetched_chunks: int
    fetched_bytes: int
    payload_readback_bytes: int
    reserved_union_bytes: int
    previous_pin: bytes | None = None


def _readback(member, resident, fetch):
    legacy = sha256()
    strong = sha512(b"TRNM/Cell/PayloadContent/v2\0" + member.size.to_bytes(8, "big"))
    for key in member.chunks:
        if key not in resident:
            resident[key] = fetch(key)
        part = resident[key]
        require(type(part) is bytes and len(part) == key.size, "chunk length/type")
        digest = sha512(b"TRNM/Cell/ChunkContent/v2\0" + key.size.to_bytes(4, "big"))
        digest.update(part)
        require(sha256(part).digest() == key.legacy and digest.digest() == key.content,
                "chunk readback")
        legacy.update(part)
        strong.update(part)
    require(legacy.digest() == member.legacy and strong.digest() == member.content,
            "payload readback")


class Window:
    """One writer; concurrent readers borrow immutable, complete snapshots.

    Limits count unique logical chunk bytes retained by this window. Callers
    must release views and references when the read context exits. They supply
    bounded, read-only fetch callbacks and own timeout and cancellation policy.
    """
    def __init__(self, max_bytes: int, max_versions: int = 4):
        require(type(max_bytes) is int and max_bytes > 0, "budget")
        require(type(max_versions) is int and max_versions >= 2, "version budget")
        self._budget, self._max_versions = max_bytes, max_versions
        self._lock, self._writer = Lock(), Lock()
        self._revision = 0
        self._borrows = {}
        self._live = {}

    @contextmanager
    def read(self):
        with self._lock:
            rev = self._revision
            require(rev != 0, "empty window")
            self._borrows[rev] += 1
            view = self._live[rev][0]
        try:
            yield view
        finally:
            with self._lock:
                self._borrows[rev] -= 1
                self._retire(rev)

    def _retire(self, rev):
        if rev and rev != self._revision and not self._borrows[rev]:
            del self._borrows[rev], self._live[rev]

    def switch(self, expected: int, wire: bytes, pin: bytes,
               fetch: Callable[[Chunk], bytes]) -> Receipt:
        # Reject competing or recursive writers. Never hold the reader lock
        # during parsing, callback I/O, or byte verification.
        if not self._writer.acquire(blocking=False):
            raise RuntimeError("writer busy")
        try:
            with self._lock:
                require(type(expected) is int and expected == self._revision, "stale revision")
                require(len(self._live) < self._max_versions, "live version budget")
                previous = self._live[expected][0].pin if expected else None
                retained_sets = tuple(chunks for _, chunks in self._live.values())
            resident = {k: v for chunks in retained_sets for k, v in chunks.items()}
            files = _project(wire, pin)
            target = {key for f in files for key in f.chunks}
            missing = target - resident.keys()
            peak = sum(k.size for k in resident.keys() | target)
            require(peak <= self._budget, "live union exceeds budget")
            for f in files:
                _readback(f, resident, fetch)
            payloads = {f.locator: tuple(resident[k] for k in f.chunks) for f in files}
            rev = expected + 1
            view = View(rev, pin, MappingProxyType(payloads))
            retained = {k: resident[k] for k in target}
            receipt = Receipt(rev, pin, len(missing), sum(k.size for k in missing),
                              sum(f.size for f in files), peak, previous)
            with self._lock:
                self._live[rev] = view, retained
                self._borrows[rev] = 0
                self._revision = rev
                self._retire(expected)
            return receipt
        finally:
            self._writer.release()
