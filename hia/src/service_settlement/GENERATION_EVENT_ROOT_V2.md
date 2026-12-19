# M12 generation event hash-chain step

[`generation_event_root_v2.hepta`](generation_event_root_v2.hepta) ports
the original SHA-256 `event_root` transcript in
[the retained generation store](../../../trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2.rs).
The private immutable input contains the 32-byte durable journal identity,
32-byte preceding root, little-endian u64 sequence, and 1 to 16,384 bytes
of exact persisted payload. The kernel derives the payload length from the
loan and hashes the original namespace followed by the same fixed fields,
little-endian u64 payload length, and payload. It uses 1,328 bytes of
disjoint scratch and at least 32 bytes of disjoint output. Success writes
only the 32-byte root. Bad extent or short buffers leave both mutable spans
unchanged; an internal hash refusal cannot write an output digest.

The locked original Rust writer appends actual Prepare, Intent, and BindJob
events to two disposable SQLite journals with a minimal funding fixture, then
cold-reopens and validates their heads. Both HIA emitters step through the
original committed payloads in order, using each emitted digest as the next
predecessor. The resulting nonempty event root feeds the existing HIA V3
checkpoint value kernel and is compared with the original checkpoint.
Synthetic boundary inputs qualify byte framing and bounded capacity only.

This kernel does not decode Borsh events, assert contiguous sequence,
perform business-state transitions, authenticate a journal or witness,
own SQLite, validate proofs, or authorize payments or deployment.
