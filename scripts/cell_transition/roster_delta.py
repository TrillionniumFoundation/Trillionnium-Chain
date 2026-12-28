"""Pure roster reconciliation for a fixed pair of releases and three stores.

All parties independently agree on a Layout and a target revision. The
caller controls registration, leases, allowed peers and transport.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from struct import Struct, pack, unpack


def _require(test, reason):
    if not test:
        raise ValueError(reason)


def _sized(value, size):
    return type(value) is bytes and len(value) == size


def _revision(version):
    _require(type(version) is int and 0 <= version < 2**32, "uint32 revision")
    return pack("!I", version)


@dataclass(frozen=True)
class Layout:
    first: bytes
    second: bytes
    allocator: bytes
    locators: tuple[bytes, ...]
    exact: bool = False

    def __post_init__(self):
        _require(_sized(self.first, 64) and _sized(self.second, 64), "two release pins")
        _require(_sized(self.allocator, 32) and type(self.exact) is bool, "allocator profile")
        _require(type(self.locators) is tuple and 1 <= len(self.locators) <= 512
                 and all(_sized(loc, 32) for loc in self.locators)
                 and tuple(sorted(set(self.locators))) == self.locators, "ordered locator union")

    @classmethod
    def for_pair(cls, first, second, *, exact=False):
        """Use the installed allocator source and two checked (wire, pin) pairs."""
        import chunk_placement
        from cell_transition import _project

        locators = {m.locator for release in (first, second) for m in _project(*release)}
        source = Path(chunk_placement.__file__).read_bytes()
        return cls(first[1], second[1], sha256(source).digest(), tuple(sorted(locators)), exact)

    def key(self, version):
        header = self.first + self.second + self.allocator + pack("!?H", self.exact, len(self.locators))
        return sha256(b"RLY1" + header + b"".join(self.locators) + _revision(version)).digest()


@dataclass(frozen=True)
class Peer:
    name: bytes
    ipv4: bytes
    ports: tuple[int, ...]

    def __post_init__(self):
        _require(_sized(self.name, 32) and _sized(self.ipv4, 4), "store name and IPv4")
        _require(type(self.ports) is tuple and
                 all(type(p) is int and 0 <= p <= 65535 for p in self.ports), "numeric port vector")


@dataclass(frozen=True)
class Roster:
    layout: Layout
    version: int
    peers: tuple[Peer, ...]

    def __post_init__(self):
        _revision(self.version)
        _require(type(self.peers) is tuple and len(self.peers) == 3
                 and len({p.name for p in self.peers}) == 3, "three distinct stores")
        _require(all(len(p.ports) == len(self.layout.locators) for p in self.peers),
                 "one column per locator")

    @property
    def body(self):
        return b"".join(p.name + p.ipv4 + pack(f"!{len(p.ports)}H", *p.ports) for p in self.peers)

    @property
    def stamp(self):
        return sha256(b"RVS1" + self.layout.key(self.version) + self.body).digest()


def request(layout, version, prior=None):
    """Ask for one known revision. A retained older stamp permits a patch."""
    key = layout.key(version)
    if prior is None:
        return b"RFQ1" + key
    _require(prior.layout == layout and prior.version < version, "earlier view of this layout")
    return b"RDQ1" + key + _revision(prior.version) + prior.stamp


def _cells(view):
    return [port for peer in view.peers for port in peer.ports]


def _mask_size(layout):
    return (3 * len(layout.locators) + 7) // 8


def _encode(current, prior):
    prefix = _revision(current.version) + current.stamp
    full = b"RFL1" + prefix + current.body
    if prior is None:
        return full
    if current.peers == prior.peers:
        return b"RSN1" + prefix
    if any((a.name, a.ipv4) != (b.name, b.ipv4) for a, b in zip(current.peers, prior.peers)):
        return full
    mask = bytearray(_mask_size(current.layout))
    values = bytearray()
    for i, (port, old) in enumerate(zip(_cells(current), _cells(prior), strict=True)):
        if port != old:
            mask[i // 8] |= 1 << (i % 8)
            values.extend(pack("!H", port))
    patch = b"RDP1" + prefix + mask + values
    return patch if len(patch) < len(full) else full


def reply(current, query, retained=None):
    """Return a single full or differential answer. Retention is caller-owned."""
    _require(query[4:36] == current.layout.key(current.version), "requested revision")
    if query[:4] == b"RFQ1" and len(query) == 36:
        return _encode(current, None)
    _require(query[:4] == b"RDQ1" and len(query) == 72, "roster query")
    version, = unpack("!I", query[36:40])
    old = None if retained is None else retained.get(version)
    if (old is None or old.layout != current.layout or old.version != version
            or version >= current.version or old.stamp != query[40:]):
        return _encode(current, None)
    return _encode(current, old)


def restore(layout, version, answer, prior=None):
    """Reconstruct an immutable view and check its canonical stamp before use."""
    _require(len(answer) >= 40 and answer[4:8] == _revision(version), "response revision")
    kind, body = answer[:4], answer[40:]
    width = len(layout.locators)
    if kind == b"RFL1":
        row = Struct(f"!32s4s{width}H")
        _require(len(body) == 3 * row.size, "three complete rows")
        peers = tuple(Peer(name, addr, tuple(ports)) for name, addr, *ports in row.iter_unpack(body))
    else:
        _require(prior is not None and prior.layout == layout and prior.version < version,
                 "prior view required")
        if kind == b"RSN1" and not body:
            peers = prior.peers
        else:
            size = _mask_size(layout)
            _require(kind == b"RDP1" and len(body) >= size, "port patch")
            bitmap = int.from_bytes(body[:size], "little")
            _require(0 < bitmap < (1 << (3 * width)), "in-range changed positions")
            values = iter(unpack(f"!{bitmap.bit_count()}H", body[size:]))
            cells = _cells(prior)
            for pos in range(len(cells)):
                if bitmap & (1 << pos):
                    cells[pos] = next(values)
            peers = tuple(Peer(p.name, p.ipv4, tuple(cells[i*width:(i+1)*width]))
                          for i, p in enumerate(prior.peers))
    view = Roster(layout, version, peers)
    _require(view.stamp == answer[8:40], "canonical view stamp")
    return view


def routes(first, second, view, *, exact=False):
    """Return (locator, index) -> two (role, Peer, port) tuples for the pair."""
    from cell_transition import _project
    from chunk_placement import release_pair

    layout = Layout.for_pair(first, second, exact=exact)
    _require(layout == view.layout, "same pair and allocator")
    keys, plan = release_pair(first, second, exact=exact)
    omitted = dict(zip(keys, plan.missing, strict=True))
    columns = {loc: i for i, loc in enumerate(layout.locators)}
    table = {}
    for release in (first, second):
        for member in _project(*release):
            col = columns[member.locator]
            for i, chunk in enumerate(member.chunks):
                entries = tuple((role, p, p.ports[col]) for role, p in enumerate(view.peers)
                                if role != omitted[chunk])
                _require(len(entries) == 2 and all(port for _, _, port in entries),
                         "two assigned store endpoints")
                table[member.locator, i] = entries
    return table
