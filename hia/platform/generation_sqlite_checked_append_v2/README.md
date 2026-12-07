# M12 same-loan checked SQLite append qualification

This continuation has the identical carrier, SQLite transaction and result
ABI as the [private physical append](../generation_sqlite_append_v2/README.md).
Before it requests even OPEN, HIA uses the same input loan to validate the
exact Borsh event syntax, enforce the configuration's max-record count and
journal bound, and recompute the SHA-256 event root from the pinned journal
identity, old root, new sequence, length and exact payload. The check uses
1,328 disjoint work bytes. Sequence increment and signed SQLite width are
checked by the original physical entry path before OPEN. No host-supplied
hash or prior decode status serves as validation. It subsequently copies
the admitted bytes into private continuation storage for fixed typed
binding, with no reread from a host-supplied payload.

Qualification compares the successful write to the locked original Rust
cold checkpoint, distinguishes cuts before/after commit, and demonstrates
that changed payload, changed root, and a rehashed malformed Borsh value
never request any SQLite operation. A rehashed candidate on a mismatched
prior root must instead fail the pinned physical read before INSERT.

The code does not perform full anchored replay or event business semantics
in the write transaction, check recovery trust, or qualify a live SQLite
owner. Its carrier accepts only disposable fixture paths.

The first qualification run passed the physical success and cut checks,
then failed a fixture expectation that a changed configuration would be
rejected before OPEN. Configuration intentionally remains a physical pin,
not part of the original event hash; the corrected observation requires
that case to stop at the metadata SELECT, before INSERT.
A second run reached that physical pin and then hit a fixture name collision
before executing the rehashed-malformed input; the collision was corrected
without changing the native source.
