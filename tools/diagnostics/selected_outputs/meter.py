"""Development adapter for one Rust-approved pen readback. No signing or approval."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import sys

# The staging command binds these three files to the reviewed local sources.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cell_transition import _project, require
from receipt_store import Request, Store


def read_packet(blob, mode):
    stream = BytesIO(blob)

    def get(size):
        value = stream.read(size)
        require(len(value) == size, "short packet")
        return value

    def data(limit):
        n = int.from_bytes(get(4), "big")
        require(0 < n <= limit, "length")
        return get(n)

    require(get(4) == b"PNM2", "fixture")
    op = get(1)[0]
    require(op in (1, 2, 3, 12, 4), "operation")
    revision = 3 if op == 12 else op
    pin, context, tag = get(64), get(32), get(32)
    prior, wire, files, chunks = (), None, {}, {}
    if mode != "check" and op != 12:
        prior = tuple(get(64) for _ in range(revision - 1))
        wire = data(1 << 20)
        members = _project(wire, pin)
        require(len(members) == 10 and all(len(m.chunks) == 1 for m in members), "fixture")
        table = {m.locator: m.chunks[0] for m in members}
        require(len(table) == len(set(table.values())) == 10, "distinct fixture members")
        if mode == "submit":
            count = get(1)[0]
            require(count <= 10, "member count")
            for _ in range(count):
                key = get(32)
                require(key in table and key not in files, "member identity")
                files[key] = data(16384)
                chunks[table[key]] = files[key]
    require(not stream.read(1), "end of packet")
    return op, revision, pin, context, prior, wire, files, chunks, tag


def run(db, mode, packet):
    require(mode in ("submit", "retry", "check"), "mode")
    op, revision, pin, context, prior, wire, files, chunks, tag = read_packet(packet, mode)
    first = mode == "submit"
    args = (db, 4 << 20, 4, 9)
    store = Store.create(*args) if op == 1 and first else Store(*args)
    operations = ["read"] if op == 12 else ["publish", "read"]
    seen = []
    receipt_ids = []
    units = publications = inserted = 0

    def fetch(chunk):
        require(first, "repeat should use resident bytes")
        seen.append(chunk)
        return chunks[chunk]

    for kind in operations:
        identifier = sha256(b"pen-fixture-v1/" + bytes([op]) + kind.encode("ascii")).digest()
        request = Request(identifier, revision, pin, context)
        if mode == "check":
            outcome = store.completed(kind, request)
        elif kind == "publish":
            outcome = store.publish(request, prior, wire, fetch)
        else:
            outcome = store.read(request)
        require(outcome.inserted == first, "repeat status")
        receipt = outcome.receipt
        require(receipt.completed and receipt.request == request and receipt.kind == kind, "identity")
        require(outcome.view.pin == pin and outcome.view.revision == revision, "view")
        require(receipt.view_tag == tag and len(outcome.view.files) == 10, "sealed view")
        for key, body in files.items():
            require(outcome.view.files[key] == (body,), "supplied bytes")
        if first:
            inserted += receipt.new_bytes
        units += outcome.request_units
        publications += outcome.publications
        receipt_ids.append(f"{receipt.ordinal}:{receipt.view_tag.hex()}:{receipt.new_parts}:{receipt.new_bytes}")

    expected = {1: 11031, 2: 2144, 3: 2144, 12: 0, 4: 0}[op] if first else 0
    require(set(seen) == chunks.keys() and len(seen) == len(chunks), "exact supply")
    require(inserted == sum(k.size for k in seen) == expected, "unique bytes")
    require(units == len(operations) * int(first), "request units")
    require(publications == int(first and op != 12), "publication count")
    return (" ".join(receipt_ids), units, publications, inserted, len(seen))


if __name__ == "__main__":
    raw = sys.stdin.buffer.read((2 << 20) + 1)
    require(len(raw) <= 2 << 20, "fixture size")
    receipts, units, pubs, amount, parts = run(Path(sys.argv[1]), sys.argv[2], raw)
    print(receipts)
    print(units, pubs, amount, parts)
