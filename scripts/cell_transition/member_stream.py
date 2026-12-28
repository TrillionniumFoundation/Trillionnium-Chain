"""Bounded transfers into TRS1. Approved immutable HCT1 snapshots only.

The caller authorizes readers, snapshot, pin, sources and transport. One exclusive
coordinator and one queue slot. Only a separate caller may publish a release.
"""
from dataclasses import dataclass
from hashlib import sha256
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
            digest = sha256()
            for start in range(0, n, chunk):
                digest.update(self._read(i, start, min(chunk, n-start)))
            _require(digest.hexdigest() == key)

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
    gap = 3 - sum(pair)
    before = db.tally.copy()
    chunks = calls = stripes = binary = lines = 0

    def fetch(key, a, n):
        nonlocal calls, stripes, binary, lines
        i, size = by_key[key]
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
        for pos in range(a, a+n):
            d, k = pos % 2, pos//2
            if d == gap:
                b = lanes[2][k-ranges[2][0]]
                if (pos ^ 1) < size:
                    b ^= lanes[1-d][k-ranges[1-d][0]]
            else:
                b = lanes[d][k-ranges[d][0]]
            value[pos-a] = b
        return bytes(value)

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
