# Read ranges across approved HCT1 catalogs

Python 3.11+ local trial. This sidecar composes ordered catalogs without
altering HCT1, TRS1, the source approval rules, or any existing frame.
Each child must be independently approved and its source must already
provide an immutable, authorized read path.

```sh
python3 -ISB scripts/cell_transition/test_catalog_view.py
```

## Capture one selection

```python
from catalog_view import Catalogs, describe

wire = describe(ordered_children)
# Stop here until the caller has independent approval of the sidecar pin.
book = Catalogs(authorize=authorize_current_reader, max_parts=8192)
epoch = book.select(wire, approved_sidecar_pin)
view = book.capture()
receipt = view.read(start, stop, pair=(0, 2), serial=7, chunk=4096,
                    exchange=exchange, write=sink.write)
```

Each entry in ordered_children is a (release_byte, wire, approved_pin)
triple. Each pin is the full lowercase SHA-256 hex digest of its own wire.
Caller approval is external. The authorization callback must affirm
(parent_pin, None) for the directory and (parent_pin, part) for child
access in the current reader context. Each part includes its index,
start, stop, release and pin. Separately authorize all source accesses.
Never use digest equality alone to grant a reader access.

Selection replaces a single in-process reference under a lock. Each
captured view retains immutable bytes, its pin and epoch. Selecting the
same current pin is idempotent. Selecting a previous approved directory
after a switch advances the epoch. An earlier reader may finish against
its own selection only while authorization still holds. Release references
to older views when done. This is a volatile catalog selection, with no
claim of durable publication or guaranteed availability of all children.

## Layout and delivery

HCX1 starts with the four ASCII tag bytes and an unsigned 32-bit child
count. Each 41-byte entry carries an unsigned 64-bit cumulative exclusive
end, an 8-bit release, and the 32-byte HCT1 pin. Integer fields are big
endian. End offsets are strictly increasing. The first start is zero.
The fixed child limit is 655,350 bytes. Each touched catalog must also
match its declared span exactly. The caller bounds directory count with
max_parts. Selection checks structure and parent pin. Child approval and
availability are checked lazily. An index is not a complete-release receipt.

Ranges are half open. Binary search locates the first intersecting child.
For each touched catalog, one [TRQ1 metadata request](MEMBER_SELECT.md)
goes to the last source in the pair. Each touched member is reconstructed
in full using [MSQ1 stripes](MEMBER_STREAM.md). The receiver uses one
temporary file at a time, reads it back to verify the entire member,
then delivers only the requested bytes in order. A one-byte read can
still require a 65,535-byte member. No skipped member is fetched from
the data channel. A cold source can still need a full snapshot audit.
No payload cache or automatic inter-request deduplication is provided.

exchange(parent_pin, part, requests) synchronously returns ordered binary
replies to the list of (domain, request) pairs. It must bind the routing
context to that captured directory, ignoring unrelated later selections.
The caller supplies an authorized transport and sink. The sink must return
the number of bytes consumed. Treat a range as complete only on successful
return. Output is verified per member. An earlier prefix can already have
been emitted if a later member becomes unavailable.

RangeReceipt charges raw requests and replies, and separately quotes Base64
with one newline per message. It excludes the initial directory, routing
envelope, authorization, source audit and sink storage. For N children,
a live selection retains 8 + 41N directory bytes plus metadata. During
read, the receiver needs one child catalog, at most 65,535 temporary
file bytes, and working payload memory proportional to chunk, assuming
bounded callbacks. Old selections, transport buffers, source and sink
storage, runtime overhead and filesystem caches are additional.
