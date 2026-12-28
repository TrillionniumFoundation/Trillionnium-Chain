"""One-level G3 reads on immutable PB90-1 stripes. Callers own policy and pins."""
from itertools import product

from member_stripe import digest, manifest
from stripe_batch import expand, fetch_members, pack


def _need(ok):
    if not ok:
        raise ValueError("expected an approved PB90-1 full release and exact extents")


def _sizes(lengths):
    _need(len(lengths) == 12 and all(type(n) is int and 2 <= n <= 65535 for n in lengths))
    return tuple(lengths[:9]) + (lengths[11],)


def _shape(lengths):
    sizes = _sizes(lengths)
    core = sum(n // 2 for n in sizes[:9])
    tails = sum(n % 2 for n in sizes[:9])
    return core, tails, sizes[9] // 2, sizes[9] % 2


def view_sizes(lengths, mask):
    """Per-domain bytes. Bits 0..2 mirror G3, bit 3 mirrors only parity from the head onward."""
    _need(type(mask) is int and 0 <= mask < 12)
    core, tails, head, last = _shape(lengths)
    full = core + tails + head + last
    return (full if mask & 1 else 0, core + head if mask & 2 else 0,
            full if mask & 4 else head + tails + last if mask & 8 else 0)


def _check(items, sizes, pin):
    _need(tuple(map(len, items)) == sizes)
    raw = manifest(0, [(i, len(b), digest(b)) for i, b in enumerate(items)])
    return expand(raw, pin)


def views(lengths, mask, items, *, pin):
    """Return optional same-domain byte copies made from a checked, complete G3."""
    sizes = view_sizes(lengths, mask)
    _check(items, _sizes(lengths), pin)
    return {d: stripe[-n:] for d, (stripe, n) in enumerate(zip(pack(items), sizes)) if n}


def requests(lengths, missing, *, policy="published", mask=0):
    """Ordered (domain, object, offset, bytes). Exactly two storage domains are used."""
    _need(type(missing) is int and 0 <= missing < 3)
    _need(policy in ("published", "project", "derive"))
    mirrors = view_sizes(lengths, mask)
    core, tails, head, last = _shape(lengths)
    older = lengths[9:11]
    low = int(missing == 0)
    spans = []
    if policy == "published":
        spans.append((low, "volume", 0, 428))
    elif policy == "project":
        spans.extend([(low, "volume", 0, 321), (low, "volume", 393, 35)])
    for d in range(3):
        if d == missing:
            continue
        prefix = core + (tails if d == 0 else 0)
        end = head + (last if d == 0 or (d == 2 and missing == 0) else 0)
        extra = tails if d == 2 and missing == 0 else 0
        if mask & (1 << d):
            spans.append((d, "view", 0, prefix + end + extra))
            continue
        spans.append((d, "volume", 500, prefix))
        if mirrors[d]:
            spans.append((d, "view", 0, end + extra))
            continue
        if extra:
            spans.append((d, "volume", 500 + core + older[0] // 2, extra))
        offset = 500 + core + (0 if d == 1 else tails)
        offset += sum((n + int(d != 1)) // 2 for n in older)
        spans.append((d, "volume", offset, end))
    return tuple(spans)


def recover(lengths, missing, read, *, pin, anchor_pin=None, policy="published", mask=0):
    """Return all ten approved members only after checking the complete G3 catalog.

    read(d, object_name, offset, size) must return the exact requested bytes.
    No fallback between policies. Never use derive when a prior catalog is required.
    """
    spans = iter(requests(lengths, missing, policy=policy, mask=mask))

    def take(span):
        data = read(*span)
        _need(type(data) is bytes and len(data) == span[3])
        return data

    catalog = None
    if policy == "published":
        raw = take(next(spans))
        catalog = expand(raw[356:], pin, expand(raw[:356], anchor_pin))
    elif policy == "project":
        catalog = expand(take(next(spans)) + take(next(spans)), pin)

    chunks = [[], [], []]
    for span in spans:
        chunks[span[0]].append(take(span))
    if missing == 0 and len(chunks[2]) == 3:
        # In the old parity volume common tails precede the latest core.
        prefix, tails, latest = chunks[2]
        width = lengths[11] // 2
        chunks[2] = [prefix, latest[:width], tails, latest[width:]]
    stripes = [b"".join(group) for group in chunks]

    def get(d, a, n):
        return stripes[d][a:a+n]

    sizes = _sizes(lengths)
    values = fetch_members(sizes, range(10), missing, get)
    complete = _check(values, sizes, pin)
    _need(catalog is None or complete == catalog)
    return values


def choose(lengths, reads, *, budget=0, rpc=0, policies=("published",)):
    """Minimize extra copy bytes + payload + rpc * (copy writes + range reads).

    reads[i] is the number of full G3 calls omitting i. Only caller-approved
    policies participate. The copy budget covers optional view payloads only.
    """
    _need(len(reads) == 3 and all(type(x) is int and x >= 0 for x in (*reads, budget, rpc)))
    _need(bool(policies))
    scores = []
    for policy, mask in product(policies, range(12)):
        copies = view_sizes(lengths, mask)
        storage = sum(copies)
        if storage > budget:
            continue
        calls = payload = 0
        for d, count in enumerate(reads):
            spans = requests(lengths, d, policy=policy, mask=mask)
            calls += count * len(spans)
            payload += count * sum(n for _, _, _, n in spans)
        writes = sum(bool(n) for n in copies)
        total = storage + payload + rpc * (writes + calls)
        scores.append((total, storage, writes, calls, payload, policy, mask))
    return dict(zip(("cost", "extra", "writes", "reads", "payload", "policy", "mask"),
                    min(scores)))
