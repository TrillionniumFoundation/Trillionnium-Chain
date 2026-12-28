# Offline TCV2 generation changes with overlapping readers

This Python 3.10+ reference implementation models one process serving immutable
chunks during an update. A reader keeps a single revision until it exits. An
updater reuses common chunks, checks the complete target and publishes it at
one local pointer change. A read failure or refusal leaves the previous pointer
in place. Rollback uses a fresh revision number and the chosen old content pin.

## Reproduce from the repository root

```sh
python3 scripts/cell_version_content_vector.py --check
python3 -m unittest discover -s scripts/cell_transition -v
python3 -O -m unittest discover -s scripts/cell_transition -v
```

The seven tests exercise the checked-in TCV2 vector, 3-of-12 chunk replacement,
zero-fetch metadata change, bounded version slots, retirement and rollback,
failed readback, and a reader held across a concurrent publication. They run
without a network, Rust build, third-party packages or model backend.
The baseline wire and pin must equal the [shared vector](../../formal/pon-nakamoto-v1/vectors/cell-version-content-v2.json)
also referenced by the [Rust tests](../../trillionnium/crates/trnm-data-availability/src/cell/version_content/tests.rs).
Other inputs use the repository's TCV1 builder with synthetic file seeds and
generation numbers. They carry no signatures or training claims.

## Integration boundary

1. The upstream owner validates TCV2 with [CellVersionContentV2](../../trillionnium/crates/trnm-data-availability/src/cell/version_content.rs)
   and `pin_for_owner`, supplying independently approved loader contexts and
   pin. Pass `content.encode()` and the approved 64-byte pin. This prototype
   checks the pin and projects the ordered TCM1 roster. It treats the model
   root and environment graph as opaque. Upstream owners retain all dependency,
   compatibility, lineage, eligibility and execution checks.
2. Initialize `window = Window(max_bytes, max_versions=4)`. Call
   `window.switch(0, wire, pin, fetch)` to seed an empty window. Then pass
   the expected current local revision as the first argument. Supply a bounded
   callback returning immutable bytes for a `Chunk(size, legacy, content)`.
   A cache adapter can use the legacy SHA-256 as its locator. Every occurrence
   is read back, including reused keys. Both the legacy digest and the original
   length-prefixed TCV2 digest must match at chunk and payload scope.
3. Use `with window.read() as view:` and keep all references to `view.files`
   and their byte values within that scope. Each file is keyed by its TCM1 ID.
   Callback cancellation, deadlines, I/O limits, ownership and releasing
   borrowed references are caller responsibilities. One writer stages at a time.

## Accounting and consistency argument

Let A be the union of keys in the current view and old borrowed views at writer
admission. Let B be the distinct target keys. The writer reserves the sum of
key lengths in A ∪ B before any fetch and charges one more version slot.
Each new key is inserted once, so a successful update needs exactly the keys
in B ∖ A from the callback. All occurrences in the ordered target roster enter
payload readback. In the test that replaces only the synthetic base, 32,769
bytes are fetched, 131,076 bytes are checked at payload scope and 163,845
distinct chunk bytes are reserved. These counts exclude protocol overhead,
metadata, callback buffers and allocator costs. They measure neither RSS nor
network throughput.

The writer is exclusive. Readers can pin only the current revision, already
included in A, while the writer stages. Old views may retire meanwhile, making
the reservation conservative. Byte values are immutable. The writer installs
a complete view and changes the revision under the same lock used for reader
admission. Therefore each cooperating reader sees a complete old or new view.
A noncurrent view retires when its last borrow exits. This argument assumes
normal in-process execution and cooperative borrowers. Crash recovery, a
durable Hepta CURRENT, independent provider availability, runtime installation,
device admission and FinalUse remain outside this reference implementation.
