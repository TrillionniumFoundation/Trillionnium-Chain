"""Price and stage approved ten-member releases over two authorized sources.

Caller supplies the current independent approval, transport, and exclusive writer.
This experiment has no discovery, identity, signature, or automatic activation.
"""
from dataclasses import dataclass
from hashlib import sha256
from struct import Struct

from snapshots import catalog

_QUERY = Struct(">4sBBBBHH32s")
_ACK = Struct(">4sBBBBHH32sI")
_META, _PART, _FULL = 1, 2, 3
_ALL = (1 << 10) - 1


def _require(condition):
    if not condition:
        raise ValueError("expected the approved release and exact member transfer")


def _line(n):
    return 4 * ((n + 2) // 3) + 1


@dataclass(frozen=True)
class Cost:
    route: str
    mask: int
    stages: int
    calls: int
    catalogs: int
    stripes: int
    binary: int
    lines: int

    def score(self, *, per_call=0, per_stage=0, encoded=True):
        """Nonnegative integer byte-equivalent prices. Base64 with LF by default."""
        _require(all(type(v) is int and v >= 0 for v in (per_call, per_stage)))
        return (self.lines if encoded else self.binary) + per_call*self.calls + per_stage*self.stages


def _missing(rows, complete):
    have = set(complete)
    mask = 0
    for i, row in enumerate(rows):
        if row not in have:
            mask |= 1 << i
            have.add(row)
    return mask


def _cost(rows, gap, mask, route):
    _require(type(gap) is int and gap in range(3))
    refresh = route == "probe"
    full = route == "full"
    sizes = [n for i, (_, n) in enumerate(rows) if full or (mask >> i) & 1]
    even = sum((n+1)//2 for n in sizes)
    odd = sum(n//2 for n in sizes)
    lengths = (even, odd, even if full or gap == 0 else odd)
    payloads = [lengths[d] for d in range(3) if d != gap and sizes]
    bodies = ([356] if refresh else []) + [n + 356*full for n in payloads]
    calls = len(bodies)
    binary = calls*(_QUERY.size + _ACK.size) + sum(bodies)
    lines = sum(_line(_QUERY.size) + _line(_ACK.size + n) for n in bodies)
    return Cost(route, mask, int(refresh) + int(bool(sizes)), calls,
                356*(refresh + 2*full), sum(payloads), binary, lines)


def quotes(wire, pin, gap, complete=()):
    """Complete entries are verified, retained (digest_hex, size) pairs."""
    rows = catalog(wire, pin)
    mask = _missing(rows, complete)
    return tuple(_cost(rows, gap, mask, route) for route in ("full", "probe", "cached"))


def choose(wire, pin, gap, complete=(), *, refresh=False, **prices):
    """A current approved catalog is required to predict sharing before transmission."""
    full, probe, cached = quotes(wire, pin, gap, complete)
    return min((full, probe if refresh else cached),
               key=lambda c: (c.score(**prices), c.stages, c.calls, c.binary))


def serve(query, *, domain, release, pin, wire, read):
    """Caller has authorized this request for this release. read(i) gives a complete member."""
    magic, op, d, g, gap, serial, mask, requested = _QUERY.unpack(query)
    _require(magic == b"TRQ1" and d == domain and g == release and pin == requested.hex())
    _require(d in range(3) and gap in range(3) and gap != d)
    _require((op == _META and not mask) or (op == _PART and 0 < mask <= _ALL)
             or (op == _FULL and mask == _ALL))
    rows = catalog(wire, pin)
    body = bytearray(wire if op in (_META, _FULL) else b"")
    tails = bytearray()
    for i, (key, size) in enumerate(rows):
        if mask & (1 << i):
            value = read(i)
            _require(type(value) is bytes and len(value) == size and sha256(value).hexdigest() == key)
            if d < 2:
                body.extend(value[d::2])
            else:
                body.extend(a ^ b for a, b in zip(value[::2], value[1::2]))
                if size % 2 and (gap == 0 or op == _FULL):
                    tails.append(value[-1])
    body.extend(tails)
    return _ACK.pack(b"TRA1", op, d, g, gap, serial, mask, requested, len(body)) + bytes(body)


def _restore(lanes, rows, mask, gap, full):
    selected = [r for i, r in enumerate(rows) if mask & (1 << i)]
    tail = sum(n//2 for _, n in selected)
    even = sum((n+1)//2 for _, n in selected)
    sizes = (even, tail, even if full or gap == 0 else tail)
    _require(set(lanes) == set(range(3)) - {gap})
    _require(all(len(v) == sizes[d] for d, v in lanes.items()))
    x = y = 0
    blocks = {}
    for key, n in selected:
        value = bytearray()
        for j in range(n//2):
            a = lanes[0][x+j] if gap != 0 else lanes[1][y+j] ^ lanes[2][y+j]
            b = lanes[1][y+j] if gap != 1 else lanes[0][x+j] ^ lanes[2][y+j]
            value.extend((a, b))
        if n % 2:
            value.append(lanes[2][tail] if gap == 0 else lanes[0][x+n//2])
            if full and gap == 1:
                _require(value[-1] == lanes[2][tail])
            tail += 1
        _require(sha256(value).hexdigest() == key)
        blocks[key] = bytes(value)
        x += (n+1)//2
        y += n//2
    return blocks


def stage(db, *, release, pin, pair, serial, exchange, wire=None, refresh=False,
          cold="probe", on_wait=None, **prices):
    """Prepare, receive and read back one release. Publication remains with the caller.

    exchange([(domain, query), ...]) returns ordered binary replies for that stage.
    Use a dedicated single coordinator with no other pending release or buffered writes.
    Pass a verified retained wire for a priced decision. With a pin alone the caller
    must use a fixed cold policy because the missing members are still unknown.
    """
    _require(len(pair) == 2 and len(set(pair)) == 2 and set(pair) <= {0, 1, 2})
    _require(cold in ("probe", "full") and not db.queue)
    _require(not db.db.execute("SELECT 1 FROM plans WHERE pending=1 AND pin<>?", (pin,)).fetchone())
    gap = 3 - sum(pair)
    frames = []

    def send(op, mask):
        domains = pair[-1:] if op == _META else pair
        requests = [(d, _QUERY.pack(b"TRQ1", op, d, release, gap, serial, mask, bytes.fromhex(pin)))
                    for d in domains]
        replies = exchange(requests)
        pieces = {}
        for (d, query), raw in zip(requests, replies, strict=True):
            ack = _ACK.unpack_from(raw)
            _require(ack[0] == b"TRA1" and ack[1:-1] == _QUERY.unpack(query)[1:])
            _require(len(raw) == _ACK.size + ack[-1])
            pieces[d] = raw[_ACK.size:]
            frames.append((len(query), len(raw)))
        return pieces

    if wire is None:
        _require(not prices and not refresh)
        route = cold
    else:
        catalog(wire, pin)
        route = None
    lanes = {}
    if route == "full":
        lanes = send(_FULL, _ALL)
        wire = lanes[pair[0]][:356]
    elif route == "probe":
        wire = send(_META, 0)[pair[-1]]
    rows = catalog(wire, pin)
    if not db.prepare(pin, wire):
        if on_wait is not None:
            on_wait()  # caller completes its older readers explicitly
            db.collect()
        if on_wait is None or not db.prepare(pin, wire):
            raise BufferError("insufficient space for this release")
    retained = db.db.execute("SELECT o.k,o.n,o.done FROM objects o JOIN refs r ON o.k=r.k "
                             "WHERE r.pin=?", (pin,)).fetchall()
    _require(len(retained) == 10 and all(done in (0, n) for _, n, done in retained))
    complete = [(k, n) for k, n, done in retained if done == n]
    if route is None:
        cost = choose(wire, pin, gap, complete, refresh=refresh, **prices)
        if cost.route == "probe":
            _require(send(_META, 0)[pair[-1]] == wire)
        elif cost.route == "full":
            lanes = send(_FULL, _ALL)
    else:
        cost = _cost(rows, gap, _missing(rows, complete), route)
    full = cost.route == "full"
    blocks = {}
    if full:
        _require(all(v[:356] == wire for v in lanes.values()))
        lanes = {d: v[356:] for d, v in lanes.items()}
    elif cost.mask:
        lanes = send(_PART, cost.mask)
    if lanes:
        blocks = _restore(lanes, rows, _ALL if full else cost.mask, gap, full)
    _require(len(frames) == cost.calls and sum(a+b for a, b in frames) == cost.binary)
    _require(sum(_line(a)+_line(b) for a, b in frames) == cost.lines)
    while db.prefetch(lambda key, start, n: blocks[key][start:start+n]):
        _require(db.commit_one())
    return cost
