"""Independent member stripes with exact batched reads and one-level catalog deltas.

Caller owns authorization, version choice, shard storage and stable publication.
"""
from member_stripe import ALL, ROW, digest, manifest, parse
from pair_stripe import collect, encode, restore


def _need(ok, why):
    if not ok:
        raise ValueError(why)


def _rows(catalog):
    rows = parse(0, catalog)
    _need(tuple(i for i, _, _ in rows) == ALL and all(n > 0 for _, n, _ in rows),
          "expected all ten member rows in order")
    return rows


def compact(anchor, target):
    """Prefer the smaller of a complete HCT1 and an HSD1 delta from a stable anchor."""
    old = _rows(anchor)
    new = _rows(target)
    changed = [r for i, r in enumerate(new) if old[i] != r]
    raw = b"HSD1" + bytes.fromhex(digest(anchor)) + bytes([len(changed)])
    raw += b"".join(ROW.pack(i, n, bytes.fromhex(h)) for i, n, h in changed)
    return raw if len(raw) < len(target) else target


def expand(record, expected, anchor=None):
    """Check the reconstructed complete HCT1 against an independently supplied digest."""
    if record[:4] == b"HSD1":
        _need(anchor is not None and len(record) >= 37 and
              record[4:36].hex() == digest(anchor), "matching anchor required")
        rows = _rows(anchor)
        previous = -1
        for i, n, h in ROW.iter_unpack(record[37:]):
            _need(previous < i < len(rows) and n > 0, "ordered member indices")
            rows[i] = (i, n, h.hex())
            previous = i
        _need(len(record) == 37 + record[36] * ROW.size, "changed row count")
        catalog = manifest(0, rows)
    else:
        catalog = record
    _rows(catalog)
    _need(digest(catalog) == expected, "approved catalog digest")
    return catalog


def pack(objects):
    """Build one immutable segment. Each object has its own independent parity."""
    even, odd, core, tails = bytearray(), bytearray(), bytearray(), bytearray()
    for obj in objects:
        _need(type(obj) is bytes and obj, "non-empty member")
        a, b, z = encode(obj)
        even.extend(a)
        odd.extend(b)
        core.extend(z[:len(b)])
        tails.extend(z[len(b):])
    return bytes(even), bytes(odd), bytes(core + tails)


def _requests(sizes, chosen, missing):
    x = y = 0
    tail = sum(n // 2 for n in sizes)
    for i, n in enumerate(sizes):
        whole, pairs = (n + 1) // 2, n // 2
        if i in chosen:
            if missing != 0:
                yield i, 0, x, x + whole
            if missing != 1:
                yield i, 1, y, y + pairs
            if missing != 2:
                yield i, 2, y, y + pairs
                if missing == 0 and n % 2:
                    yield i, 2, tail, tail + 1
        x += whole
        y += pairs
        tail += n % 2


def fetch_members(sizes, selected, missing, read):
    """Return selected independent members in caller order.

    sizes describes one segment. selected is a sequence of permitted local
    member indices. read(domain, offset, count) must read exactly that range.
    Do not expose the underlying segment handles to a partial-grant client.
    """
    sizes = tuple(sizes)
    selected = tuple(selected)
    _need(all(type(n) is int and n > 0 for n in sizes), "positive lengths")
    _need(all(type(i) is int and 0 <= i < len(sizes) for i in selected), "member indices")
    _need(type(missing) is int and missing in range(3), "one omitted domain")
    chosen = set(selected)
    req = list(_requests(sizes, chosen, missing))
    chunks = collect(((d, a, b) for _, d, a, b in req), read)
    pieces = {}
    for (i, d, _, _), chunk in zip(req, chunks, strict=True):
        pieces[i, d] = pieces.get((i, d), b"") + chunk
    result = {}
    for i in chosen:
        def local(d, start, count):
            return pieces[i, d][start:start+count]

        result[i] = restore(sizes[i], [(0, sizes[i])], missing, local)[0]
    return [result[i] for i in selected]
