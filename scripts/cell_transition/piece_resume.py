"""Pure recovery plans for the three complementary sources of piece_ledger P.

Only pass positions confirmed for this exact pinned manifest after opening
the store. A commit event alone never marks a file as exported. No storage,
trust decisions, data-plane execution, serving or release activation here.
"""
from dataclasses import dataclass

WIDTH = 16_384
LIMIT = 2 * WIDTH


@dataclass(frozen=True)
class Plan:
    manifest: str
    pin: str
    payload: str
    sizes: tuple
    leaves: tuple
    retained: tuple
    queues: tuple
    batches: tuple
    wire: tuple
    state: str

    @property
    def missing(self):
        return tuple(sorted(i for queue in self.queues for i in queue))

    @property
    def retained_bytes(self):
        return sum(self.sizes[i] for i in self.retained)


def _positions(positions, n):
    items = tuple(positions)
    if (any(type(i) is not int or not 0 <= i < n for i in items)
            or len(items) != len(set(items))):
        raise ValueError("expected distinct confirmed positions of this member")
    return tuple(sorted(items))


def _batches(queues):
    # At most two serial peers per step, with every payload committed by
    # the next step. The real receiver may interleave these queues differently.
    remaining = [list(reversed(q)) for q in queues]
    while any(remaining):
        peers = sorted(range(3), key=lambda p: -len(remaining[p]))
        yield tuple(remaining[p].pop() for p in peers[:2] if remaining[p])


def plan(header, confirmed, *, number=1, export=None):
    """Project one P visit using the local-pair JSON version/export formats.

    'number' is the one-based export ordinal. 'confirmed' is a complete
    zero-based target-position scan, not a count or a contiguous prefix.
    Re-scan for each target if members can share leaves.
    """
    sizes = tuple(header["sizes"])
    leaves = tuple(header["leaves"])
    n = len(sizes)
    info = header["info_bytes"]
    if (header["kind"] != "version" or not 3 <= n <= 11
            or len(leaves) != n or len(set(leaves)) != n
            or any(type(v) is not int or not 1 <= v <= WIDTH for v in sizes)
            or sizes[:-1] != (WIDTH,) * (n - 1)
            or type(info) is not int or not 100 <= info <= 999
            or type(number) is not int or number < 1):
        raise ValueError("expected an approved P-mode local-pair declaration")
    retained = _positions(confirmed, n)
    queues = tuple(tuple(i for i in range(p, n, 3) if i not in retained)
                   for p in range(3))
    active = sum(bool(q) for q in queues)
    count = n - len(retained)
    body = sum(sizes[i] for q in queues for i in q)
    wire = (139 * active + 17 * count,
            (178 + info + (n + 7) // 8) * active + 13 * count + body,
            10 * active + 2 * count, count)
    state = "fetch" if count else "check_export"
    if export is not None:
        expected = dict(kind="export", version=number, bytes=sum(sizes),
                        sha256=header["payload"], manifest=header["manifest"],
                        verified=True)
        if count or export != expected or export["verified"] is not True:
            raise ValueError("expected an independently verified full export")
        state = "exported"
    return Plan(header["manifest"], header["pin"], header["payload"], sizes,
                leaves, retained, queues, tuple(_batches(queues)), wire, state)


def reconcile(previous, acknowledged, reopened):
    """Match a closed single-writer epoch to a new verified scan.

    Use only acknowledged successful writes of this member. The equality
    check assumes fixed membership, no eviction and no concurrent import.
    """
    keys = ("manifest", "pin", "payload", "sizes", "leaves")
    if any(getattr(previous, k) != getattr(reopened, k) for k in keys):
        raise ValueError("expected the same pinned version")
    added = _positions(acknowledged, len(previous.sizes))
    if (not set(added).issubset(previous.missing)
            or tuple(sorted(previous.retained + added)) != reopened.retained):
        raise ValueError("the new snapshot does not match confirmed progress")
    return sum(previous.sizes[i] for i in added)
