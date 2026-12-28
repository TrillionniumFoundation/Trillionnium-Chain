"""Ordered, independently approved HCT1 sidecars. Single in-process selection point."""
from dataclasses import dataclass
from hashlib import sha256
from struct import Struct
from tempfile import TemporaryFile
from threading import Lock

import member_select as meta
from member_stream import _encoded, _receive_slice
from snapshots import catalog

_HEADER = Struct(">4sI")
_ENTRY = Struct(">QB32s")


def _require(value):
    if not value:
        raise ValueError("expected an approved complete catalog range")


def describe(children):
    """Build HCX1 from ordered (release, wire, approved_child_pin) triples.

    The result still needs independent approval before selection.
    """
    end = 0
    entries = bytearray()
    for release, wire, pin in children:
        end += sum(size for _, size in catalog(wire, pin))
        entries.extend(_ENTRY.pack(end, release, bytes.fromhex(pin)))
    _require(entries)
    return _HEADER.pack(b"HCX1", len(entries)//_ENTRY.size) + bytes(entries)


@dataclass(frozen=True)
class Part:
    index: int
    start: int
    stop: int
    release: int
    pin: str


@dataclass(frozen=True)
class RangeReceipt:
    parts: int
    members: int
    delivered: int
    verified: int
    calls: int
    stages: int
    stripes: int
    binary: int
    lines: int


def _entry(wire, index):
    return _ENTRY.unpack_from(wire, _HEADER.size+index*_ENTRY.size)


def _check(wire, pin, limit):
    _require(type(wire) is bytes and type(pin) is str and sha256(wire).hexdigest() == pin)
    tag, count = _HEADER.unpack_from(wire)
    _require(tag == b"HCX1" and 1 <= count <= limit)
    _require(len(wire) == _HEADER.size+count*_ENTRY.size)
    end = 0
    for i in range(count):
        stop, _, _ = _entry(wire, i)
        _require(10 <= stop-end <= 655350)
        end = stop
    return count, end


class Catalogs:
    """Caller controls approval, selection and retention of captured views."""

    def __init__(self, *, authorize, max_parts):
        _require(callable(authorize) and type(max_parts) is int and max_parts > 0)
        self._authorize, self._limit = authorize, max_parts
        self._current = None
        self._lock = Lock()

    def select(self, wire, pin):
        """Select a directory only. Does not attest to network availability."""
        count, total = _check(wire, pin, self._limit)
        _require(self._authorize(pin, None) is True)
        with self._lock:
            old = self._current
            if old and old.pin == pin:
                return old.epoch
            epoch = old.epoch+1 if old else 1
            self._current = _View(epoch, pin, total, count, wire, self._authorize)
            return epoch

    def capture(self):
        with self._lock:
            view = self._current
        _require(view is not None and self._authorize(view.pin, None) is True)
        return view


@dataclass(frozen=True)
class _View:
    epoch: int
    pin: str
    size: int
    count: int
    _wire: bytes
    _authorize: object

    def _overlap(self, start, stop):
        if start == stop:
            return
        lo, hi = 0, self.count
        while lo < hi:
            mid = (lo+hi)//2
            if _entry(self._wire, mid)[0] <= start:
                lo = mid+1
            else:
                hi = mid
        pos = _entry(self._wire, lo-1)[0] if lo else 0
        while pos < stop:
            end, g, digest = _entry(self._wire, lo)
            yield Part(lo, pos, end, g, digest.hex())
            lo += 1
            pos = end

    def read(self, start, stop, *, pair, serial, chunk, exchange, write):
        """Deliver [start, stop) from this captured selection in verified member order.

        exchange(parent_pin, part, requests) returns ordered replies.
        write(bytes) must consume and report the entire supplied slice.
        """
        _require(type(start) is int and type(stop) is int and 0 <= start <= stop <= self.size)
        _require(type(chunk) is int and 1 <= chunk <= 65535)
        _require(type(serial) is int and serial in range(65536))
        pair = tuple(pair)
        _require(len(pair) == 2 and len(set(pair)) == 2 and set(pair) <= {0, 1, 2})
        _require(self._authorize(self.pin, None) is True)
        parts = members = delivered = verified = calls = stages = stripes = binary = lines = 0
        for part in self._overlap(start, stop):
            def send(requests):
                _require(self._authorize(self.pin, part) is True)
                return exchange(self.pin, part, requests)

            d = pair[-1]
            q = meta._QUERY.pack(b"TRQ1", meta._META, d, part.release, 3-sum(pair),
                                 serial, 0, bytes.fromhex(part.pin))
            answer, = send([(d, q)])
            ack = meta._ACK.unpack_from(answer)
            _require(ack == (b"TRA1", *meta._QUERY.unpack(q)[1:], 356))
            rows = catalog(answer[meta._ACK.size:], part.pin)
            _require(sum(size for _, size in rows) == part.stop-part.start)
            parts += 1
            calls += 1
            stages += 1
            binary += len(q)+len(answer)
            lines += _encoded(len(q))+_encoded(len(answer))
            pos = part.start
            for i, (key, n) in enumerate(rows):
                lower, upper = max(start, pos)-pos, min(stop, pos+n)-pos
                pos += n
                if lower >= upper:
                    continue
                digest = sha256()
                with TemporaryFile(buffering=0) as spool:
                    for a in range(0, n, chunk):
                        width = min(chunk, n-a)
                        data, count, payload, raw, text = _receive_slice(
                            pair, part.release, serial, part.pin, i, n, a, width, send)
                        _require(spool.write(data) == width)
                        calls += count
                        stages += 1
                        stripes += payload
                        binary += raw
                        lines += text
                    spool.seek(0)
                    for a in range(0, n, chunk):
                        digest.update(spool.read(chunk))
                    _require(digest.hexdigest() == key)
                    members += 1
                    verified += n
                    spool.seek(lower)
                    for a in range(lower, upper, chunk):
                        width = min(chunk, upper-a)
                        data = spool.read(width)
                        _require(len(data) == width and self._authorize(self.pin, part) is True)
                        _require(write(data) == width)
                        delivered += width
        _require(delivered == stop-start)
        return RangeReceipt(parts, members, delivered, verified, calls, stages, stripes, binary, lines)
