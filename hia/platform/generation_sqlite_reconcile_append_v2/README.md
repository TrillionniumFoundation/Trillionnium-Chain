# Read-only reconciliation of an ambiguous native SQLite append (M12)

A lost append acknowledgement does not mean the append failed. This private
native component takes the expected journal ID (32 bytes), exact configuration
(100), expected positive SQLite sequence and root (40), and raw path
(1–512). It opens a fresh read-only, no-follow connection with the physical
provider, uses the existing checked schema and metadata read transaction, and
obtains the actual head. Neither supported result is returned before SQLite
physically closes. The continuation publishes no data loan.

- **0 EXACT_PRESENT:** the expected sequence/root is the current head on the
  pinned journal and configuration.
- **1 HEAD_NOT_EXPECTED:** that verified journal/configuration has a different
  current head. This can mean either an earlier or a later head. It neither
  proves rollback nor permits retrying the append.
- **100 REFUSED:** invalid or mismatched pins, schema, open, or transport.

The disposable tests compare both pinned native emitters against real
pre-COMMIT and post-COMMIT append cuts, a lost acknowledgement at the fresh
readback close, an evolved head, and wrong configuration, journal or root.
They repeat the read-only probe and independently check the unchanged Rust
cold owner. This is point-in-time head equality, not historical inclusion,
replay, authorization to write, race immunity, or production activation.
