# In-transaction original event hash chain (M12 slice)

This qualification component extends the [physical read-only SQLite snapshot](../generation_sqlite_snapshot_v2/)
without changing its wire format or provider. Before retaining each actual SQLite payload response,
native HIA recomputes the original event SHA-256 over the 40-byte domain, observed journal ID,
previous accepted event root (zero for the first row), little-endian sequence and payload length,
and exact payload bytes. The stored row root must match before HIA advances the statement to the next
row. This check takes place on the original read connection, before finalizing the query and before
read-transaction commit. The snapshot's existing count/head/closure gates still control publication.
Scratch space for SHA is at least 1328 bytes; the snapshot's existing maximum stays unchanged.

Both pinned native backends are exercised with the unchanged original Rust fixture generator and
the repository's provenance-checked SQLite provider. The test checks independent real WAL rewind,
retains original bytes and order, and expects shape-valid payload/root mutations to be refused
at the corresponding physical payload response before commit/publication. This does not qualify
Borsh/business state replay, the production integration, recovery, or a native write transaction.
