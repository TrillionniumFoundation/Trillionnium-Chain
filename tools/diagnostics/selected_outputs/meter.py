"""Development adapter for one Rust-approved pen readback. No signing or approval."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import sys

# The staging command binds these three files to the reviewed local sources.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cell_transition import _project, require
from receipt_store import Request, Store


def read_packet(blob):
    stream = BytesIO(blob)

    def get(size):
        value = stream.read(size)
        require(len(value) == size, "short packet")
        return value

    def data(limit):
        n = int.from_bytes(get(4), "big")
        require(0 < n <= limit, "length")
        return get(n)

    require(get(4) == b"PNM1", "fixture")
    op = get(1)[0]
    require(op in (1, 2, 3, 12, 4), "operation")
    revision = 3 if op == 12 else op
    pin, context = get(64), get(32)
    prior = tuple(get(64) for _ in range(revision - 1))
    wire = data(1 << 20)
    files = {}
    for _ in range(10):
        key = get(32)
        require(key not in files, "member identity")
        files[key] = data(16384)
    require(not stream.read(1), "end of packet")
    members = _project(wire, pin)
    require({m.locator for m in members} == files.keys(), "complete roster")
    require(all(len(m.chunks) == 1 for m in members), "one piece per member")
    chunks = {m.chunks[0]: files[m.locator] for m in members}
    require(sum(map(len, files.values())) == 11031, "pen fixture")
    return op, revision, pin, context, prior, wire, files, chunks


def run(db, mode, packet):
    require(mode in ("submit", "retry", "check"), "mode")
    op, revision, pin, context, prior, wire, files, chunks = read_packet(packet)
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
        recovered = {k: b"".join(v) for k, v in outcome.view.files.items()}
        require(files == recovered, "sealed byte equality")
        if first:
            inserted += receipt.new_bytes
        units += outcome.request_units
        publications += outcome.publications
        receipt_ids.append(f"{receipt.ordinal}:{receipt.view_tag.hex()}:{receipt.new_parts}:{receipt.new_bytes}")

    expected = {1: 11031, 2: 2144, 3: 2144, 12: 0, 4: 0}[op] if first else 0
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
