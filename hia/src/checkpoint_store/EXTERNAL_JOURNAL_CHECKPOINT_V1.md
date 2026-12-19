# M03 full-journal checkpoint export decoder

[`external_journal_checkpoint_v1.hepta`](external_journal_checkpoint_v1.hepta)
ports `ExternalJournalCheckpointV1::decode_canonical_exact` from the retained
[checkpoint-store crate](../../../trillionnium/crates/trnm-checkpoint-store/src/journal_checkpoint_v1.rs).
It requires the exact 84-byte `TRNMCPX1` export including version and reserved
bytes and recomputes the original domain-framed SHA-256 checksum. The decoded
record count is zero exactly when the 32-byte journal root is all zero.
Checksum refusal precedes empty-shape refusal.

The private native entry uses an immutable input, 1,264 bytes of disjoint
scratch, and at least 40 disjoint output bytes. On success it writes the
original big-endian count followed by the root; on refusal it writes no
output, and an oversized output tail is always preserved.

This is a pure parser. It neither opens nor authenticates a journal, learns
freshness, verifies a recovery pin's provenance, publishes a checkpoint, nor
implements a CAS, socket or deployment path. The independent Rust witness
calls the locked original crate and checks canonical round trips; both
native emitters compare exact bytes and refusal statuses.
