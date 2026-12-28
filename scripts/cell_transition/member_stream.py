"""Bounded transfers into TRS1. Approved immutable HCT1 snapshots only.

The caller authorizes readers, snapshot, pin, sources and transport. One exclusive
coordinator and one queue slot. Only a separate caller may publish a release.
"""
from dataclasses import dataclass
from hashlib import sha256
from os import getpid
from struct import Struct

from snapshots import catalog

_QUERY = Struct(">4sBBBBHHH32s")
_REPLY = Struct(">4sBBBBHHH32sH")


def _require(ok):
    if not ok:
        raise ValueError("expected approved HCT1 member span")


def _lane(domain, gap, size, start, stop):
    """Half-open stripe indices. Include a sibling only for an absent data lane."""
    if domain == 2:
        return (start+1-gap)//2, (stop+1-gap)//2
    if gap == 2:
        return (start+1-domain)//2, (stop+1-domain)//2
    return start//2, min((stop+1)//2, (size+1-domain)//2)


def _encoded(n):
    return 4*((n+2)//3) + 1


class Source:
    """Audit the caller's immutable read(member, start, length) once, using bounded reads."""

    def __init__(self, *, domain, release, pin, wire, read, chunk):
        _require(domain in range(3) and release in range(256) and chunk in range(1, 65536))
        self.domain, self.release, self.pin = domain, release, pin
        self.rows, self.read, self.chunk = catalog(wire, pin), read, chunk
        for i, (key, n) in enumerate(self.rows):
            _require(self._digest(i, n) == key)

    def _digest(self, i, n):
        digest = sha256()
        for start in range(0, n, self.chunk):
            digest.update(self._read(i, start, min(self.chunk, n-start)))
        return digest.hexdigest()

    def _read(self, i, start, length):
        raw = self.read(i, start, length)
        _require(type(raw) is bytes and len(raw) == length)
        return raw

    def serve(self, query):
        magic, d, g, gap, i, serial, a, n, pin = _QUERY.unpack(query)
        _require(magic == b"MSQ1" and d == self.domain and g == self.release and pin.hex() == self.pin)
        _require(gap in range(3) and d != gap and i < 10 and 0 < n <= self.chunk)
        size = self.rows[i][1]
        _require(a+n <= size)
        lo, hi = _lane(d, gap, size, a, a+n)
        _require(lo < hi)
        data = self._read(i, 2*lo, min(2*hi, size)-2*lo)
        if d != 2:
            body = data[d::2]
        else:
            body = bytes(data[j] ^ (data[j+1] if j+1 < len(data) else 0)
                         for j in range(0, len(data), 2))
        _require(len(body) == hi-lo)
        return _REPLY.pack(b"MSA1", d, g, gap, i, serial, a, n, pin, len(body)) + body


class _Members:
    """Exact bytes handles. The temporary lookup dies before returning from open."""

    def __init__(self, values, known):
        self.values = values
        self.known = known
        self.checked = 0
        self.served = 0

    def __call__(self, i, start, length):
        if self.known is None:
            self.served += length
        return self.values[i][start:start+length]


class _Retained(Source):
    def _digest(self, i, n):
        value = self.read.values[i]
        _require(len(value) == n)
        identity = id(value)
        if identity not in self.read.known:
            self.read.known[identity] = (value, super()._digest(i, n))
            self.read.checked += n
        retained, digest = self.read.known[identity]
        _require(retained is value)
        return digest


class _Handle:
    def __init__(self, pool):
        self._pool = pool

    def serve(self, query):
        return self._pool._serve(self, query)

    def close(self):
        self._pool._sources.pop(self, None)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


class FrozenSources:
    """One process, authorization scope and domain. Serialize calls and close handles.

    Only immutable bytes objects are retained. authorize(domain, release, pin)
    must affirm each opening and every request in the current reader context.
    """

    def __init__(self, *, domain, chunk, capacity, handles, authorize):
        _require(all(type(x) is int and x > 0 for x in (chunk, capacity, handles)))
        _require(type(domain) is int and domain in range(3) and chunk <= 65535 and callable(authorize))
        self._pid, self._sources = getpid(), {}
        self._domain, self._chunk = domain, chunk
        self._capacity, self._handles, self._authorize = capacity, handles, authorize
        self.checked = self.reused = self.served = 0

    def _allowed(self, release, pin):
        _require(getpid() == self._pid)
        _require(self._authorize(self._domain, release, pin) is True)

    def _known(self):
        current = {}
        for source in self._sources.values():
            for member, (digest, _) in zip(source.read.values, source.rows, strict=True):
                current[id(member)] = (member, digest)
        return current

    @property
    def retained(self):
        return sum(len(value) for value, _ in self._known().values())

    def open(self, *, release, pin, wire, members):
        _require(type(release) is int and release in range(256))
        _require(type(pin) is str and type(wire) is bytes)
        self._allowed(release, pin)
        _require(type(members) is tuple and len(members) == 10)
        _require(all(type(v) is bytes for v in members))
        known = self._known()
        extra = {id(v): len(v) for v in members if id(v) not in known}
        size = sum(len(v) for v, _ in known.values()) + sum(extra.values())
        if size > self._capacity or len(self._sources) >= self._handles:
            raise BufferError("release older handles before opening another source")
        callback = _Members(members, known)
        source = _Retained(domain=self._domain, release=release, pin=pin,
                           wire=wire, read=callback, chunk=self._chunk)
        callback.known = None
        self.checked += callback.checked
        self.reused += sum(map(len, members)) - callback.checked
        handle = _Handle(self)
        self._sources[handle] = source
        return handle

    def _serve(self, handle, query):
        source = self._sources[handle]
        self._allowed(source.release, source.pin)
        before = source.read.served
        reply = source.serve(query)
        self.served += source.read.served - before
        return reply

    def close(self):
        self._sources.clear()


@dataclass(frozen=True)
class Receipt:
    chunks: int
    calls: int
    stripes: int
    binary: int
    lines: int
    saved: int
    verified: int
    remaining: int


def _receive_slice(pair, release, serial, pin, i, size, a, n, exchange):
    """Internal reconstruction only. Each caller verifies a full member before use."""
    gap = 3 - sum(pair)
    calls = stripes = binary = lines = 0
    ranges = {d: _lane(d, gap, size, a, a+n) for d in pair}
    qs = [(d, _QUERY.pack(b"MSQ1", d, release, gap, i, serial, a, n, bytes.fromhex(pin)))
          for d, (lo, hi) in ranges.items() if hi > lo]
    lanes = {}
    for (d, q), reply in zip(qs, exchange(qs), strict=True):
        lo, hi = ranges[d]
        _require(_REPLY.unpack_from(reply) == (b"MSA1", *_QUERY.unpack(q)[1:], hi-lo))
        _require(len(reply) == _REPLY.size + hi-lo)
        lanes[d] = memoryview(reply)[_REPLY.size:]
        calls += 1
        stripes += hi-lo
        binary += len(q) + len(reply)
        lines += _encoded(len(q)) + _encoded(len(reply))
    value = bytearray(n)
    if gap == 2 and a == 0 and n == size and n % 2 == 0:
        value[0::2] = lanes[0]
        value[1::2] = lanes[1]
        return bytes(value), calls, stripes, binary, lines
    for pos in range(a, a+n):
        d, k = pos % 2, pos//2
        if d == gap:
            b = lanes[2][k-ranges[2][0]]
            if (pos ^ 1) < size:
                b ^= lanes[1-d][k-ranges[1-d][0]]
        else:
            b = lanes[d][k-ranges[d][0]]
        value[pos-a] = b
    return bytes(value), calls, stripes, binary, lines


def stage_stream(db, *, wire, pin, pair, release, serial, exchange, max_chunks=None):
    """Stage at most max_chunks successful commits. Return with an empty queue.

    Reopen the same coordinator with unchanged limits to resume. Each exchange
    takes [(domain, binary_query), ...] and returns ordered binary replies.
    The full member digest is checked on the final commit of each new member.
    """
    _require(len(pair) == 2 and len(set(pair)) == 2 and set(pair) <= {0, 1, 2})
    _require(db.slots == 1 and not db.queue and db.chunk <= 65535)
    _require(release in range(256) and serial in range(65536))
    _require(max_chunks is None or type(max_chunks) is int and max_chunks > 0)
    _require(not db.db.execute("SELECT 1 FROM plans WHERE pending=1 AND pin<>?", (pin,)).fetchone())
    rows = catalog(wire, pin)
    if not db.prepare(pin, wire):
        raise BufferError("finish older readers and collect before retry")
    by_key = {}
    for j, (key, size) in enumerate(rows):
        by_key.setdefault(key, (j, size))
    before = db.tally.copy()
    chunks = calls = stripes = binary = lines = 0

    def fetch(key, a, n):
        nonlocal calls, stripes, binary, lines
        i, size = by_key[key]
        value, count, payload, raw, text = _receive_slice(
            pair, release, serial, pin, i, size, a, n, exchange)
        calls += count
        stripes += payload
        binary += raw
        lines += text
        return value

    while max_chunks is None or chunks < max_chunks:
        if not db.prefetch(fetch):
            break
        _require(db.commit_one())
        chunks += 1
    remaining, = db.db.execute("SELECT coalesce(sum(n-done),0) FROM objects").fetchone()
    saved = db.tally["saved"] - before["saved"]
    verified = db.tally["verified"] - before["verified"]
    _require(saved <= stripes <= saved+chunks and not db.queue)
    return Receipt(chunks, calls, stripes, binary, lines, saved, verified, remaining)
