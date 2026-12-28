"""Opt-in directory of approved HCX1 pages. Selection is local and explicit."""
from collections import OrderedDict
from dataclasses import dataclass
from hashlib import sha256
from struct import Struct
from threading import Lock

from catalog_view import CacheLimits, Catalogs

_HEADER = Struct(">4sI")
_PAGE = Struct(">QI32s")
_PART = Struct(">QB32s")


def _need(v):
    if not v:
        raise ValueError("expected an approved complete directory or page")


def paginate(wire, pin, parts_per_page):
    """Publisher helper for a previously approved flat HCX1. Approve new pins separately."""
    _need(type(parts_per_page) is int and parts_per_page > 0)
    _need(type(wire) is bytes and sha256(wire).hexdigest() == pin)
    tag, count = _HEADER.unpack_from(wire)
    _need(tag == b"HCX1" and count and len(wire) == _HEADER.size+count*_PART.size)
    pages = []
    rows = bytearray()
    end = 0
    for start in range(0, count, parts_per_page):
        n = min(parts_per_page, count-start)
        page = bytearray(_HEADER.pack(tag, n))
        base = end
        for i in range(start, start+n):
            stop, release, digest = _PART.unpack_from(wire, _HEADER.size+i*_PART.size)
            _need(10 <= stop-end <= 655350)
            page.extend(_PART.pack(stop-base, release, digest))
            end = stop
        rows.extend(_PAGE.pack(end, n, sha256(page).digest()))
        pages.append(bytes(page))
    return _HEADER.pack(b"HCP1", len(pages))+rows, tuple(pages)


@dataclass(frozen=True)
class Page:
    index: int
    start: int
    stop: int
    parts: int
    pin: str

    @property
    def length(self):
        return _HEADER.size+self.parts*_PART.size


@dataclass(frozen=True)
class PagedReceipt:
    pages: int
    page_loads: int
    page_bytes: int
    parts: int
    members: int
    delivered: int
    verified: int
    calls: int
    stages: int
    stripes: int
    binary: int
    lines: int


def _row(raw, i):
    return _PAGE.unpack_from(raw, _HEADER.size+i*_PAGE.size)


class PageBook:
    """One authorization scope. Each resident page has its own bounded Catalogs cache."""

    def __init__(self, *, authorize, max_pages, max_parts, keep_pages=0, cache=CacheLimits()):
        _need(callable(authorize) and type(cache) is CacheLimits)
        _need(all(type(x) is int and x > 0 for x in (max_pages, max_parts)))
        _need(type(keep_pages) is int and 0 <= keep_pages <= max_pages)
        self._auth = authorize
        self._max_pages, self._max_parts, self._keep = max_pages, max_parts, keep_pages
        self._limits = cache
        self._current = None
        self._lock = Lock()
        self._generation = 0
        self._pages = OrderedDict()

    def select(self, raw, pin):
        _need(type(raw) is bytes and len(raw) <= _HEADER.size+_PAGE.size*self._max_pages)
        _need(sha256(raw).hexdigest() == pin)
        tag, count = _HEADER.unpack_from(raw)
        _need(tag == b"HCP1" and count and len(raw) == _HEADER.size+count*_PAGE.size)
        end = 0
        for i in range(count):
            stop, n, _ = _row(raw, i)
            _need(1 <= n <= self._max_parts and 10*n <= stop-end <= 655350*n)
            end = stop
        _need(self._auth(pin, None, None) is True)
        with self._lock:
            prev = self._current
            if prev and prev.pin == pin:
                return prev.epoch
            epoch = prev.epoch+1 if prev else 1
            self._current = _Selection(epoch, pin, end, count, raw, self)
            return epoch

    def capture(self):
        with self._lock:
            view = self._current
        _need(view and self._auth(view.pin, None, None) is True)
        return view

    def clear_cache(self, pin=None):
        with self._lock:
            self._generation += 1
            for key in list(self._pages):
                if pin is None or key[0] == pin:
                    del self._pages[key]

    def retained(self):
        """Resident page count and total logical HCX1 directory bytes only."""
        with self._lock:
            return len(self._pages), sum(key[1].length for key in self._pages)

    def _open(self, pin, page, fetch):
        _need(self._auth(pin, page, None) is True)
        key = pin, page
        with self._lock:
            generation = self._generation
            hit = self._pages.get(key)
            if hit is not None:
                self._pages.move_to_end(key)
                return hit, False

        raw = fetch(pin, page)
        _need(type(raw) is bytes and len(raw) == page.length)

        def consent(page_pin, part):
            return page_pin == page.pin and self._auth(pin, page, part) is True

        book = Catalogs(authorize=consent, max_parts=self._max_parts, cache=self._limits)
        book.select(raw, page.pin)
        view = book.capture()
        _need(view.size == page.stop-page.start and view.count == page.parts)
        if self._keep:
            with self._lock:
                if generation == self._generation:
                    self._pages[key] = view
                    self._pages.move_to_end(key)
                    while len(self._pages) > self._keep:
                        self._pages.popitem(last=False)
        return view, True


@dataclass(frozen=True)
class _Selection:
    epoch: int
    pin: str
    size: int
    count: int
    _wire: bytes
    _book: PageBook

    def _overlap(self, start, stop):
        if start == stop:
            return
        lo, hi = 0, self.count
        while lo < hi:
            mid = (lo+hi)//2
            if _row(self._wire, mid)[0] <= start:
                lo = mid+1
            else:
                hi = mid
        offset = _row(self._wire, lo-1)[0] if lo else 0
        while offset < stop:
            end, count, digest = _row(self._wire, lo)
            yield Page(lo, offset, end, count, digest.hex())
            offset = end
            lo += 1

    def read(self, start, stop, *, pair, serial, chunk, fetch, exchange, write):
        """Use page-local HCX1 offsets. Receipt transport fields count child traffic only."""
        _need(type(start) is int and type(stop) is int and 0 <= start <= stop <= self.size)
        _need(self._book._auth(self.pin, None, None) is True)
        pair = tuple(pair)
        pages = loads = size = 0
        parts = members = delivered = verified = calls = stages = stripes = binary = lines = 0
        for page in self._overlap(start, stop):
            view, loaded = self._book._open(self.pin, page, fetch)

            def send(page_pin, part, requests):
                _need(page_pin == page.pin)
                return exchange(self.pin, page, part, requests)

            a = max(page.start, start)-page.start
            b = min(page.stop, stop)-page.start
            r = view.read(a, b, pair=pair, serial=serial, chunk=chunk, exchange=send, write=write)
            pages += 1
            loads += loaded
            size += page.length if loaded else 0
            parts += r.parts
            members += r.members
            delivered += r.delivered
            verified += r.verified
            calls += r.calls
            stages += r.stages
            stripes += r.stripes
            binary += r.binary
            lines += r.lines
        return PagedReceipt(pages, loads, size, parts, members, delivered, verified,
                            calls, stages, stripes, binary, lines)
