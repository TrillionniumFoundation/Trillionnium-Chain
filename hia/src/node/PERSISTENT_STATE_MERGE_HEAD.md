# Persistent state merge head

This private HIA kernel selects the next entry in the two-head persistent
State merge. Its logical reference is the head choice in
`trnm-pon-node::store::state_merge::entries`, below the unchanged original
`store.rs` progress, serde equality, canonical bytes, and ordered
`INSERT INTO deltas` logic.

`f0(readbuf, mutbuf, mutbuf) -> u32` takes `SMH1`, two little-endian u16
lengths, and the left then right key bytes. Length 65,535 denotes an exhausted
side, distinct from a zero-length key. Present keys are pre-typed Rust UTF-8
strings in the bounded fixture profile, at most 160 bytes each. The kernel
preserves their Rust byte ordering; it does not decode arbitrary input text.
It rejects malformed framing, extra bytes or keys beyond the private profile
with 256. It returns 0 for two exhausted sides, 1 for left, 2 for both at the
same key, or 3 for right. Neither mutable span is changed. The unrestricted
original iterator still owns keys outside the fixture profile.

The disposable fixture compiles the complete original borrowed merge and exact
original SQLite delta insertion loop from source-bound Rust, with the frozen
Cargo graph. Its alternate copy substitutes only this head choice. It links
each stock HIA ELF in turn and runs real WAL transactions, checking order,
visited-key controls including unchanged entries, persisted typed bytes, and
fresh reads after commit. With actual partial rows staged, both a progress
cancellation and an original SQLite uniqueness refusal roll back atomically.
A separate read-only connection sees no staged rows. No value, DB connection,
transaction object, or authority crosses the HIA ABI.

Production Node, prior validation, result publication, consensus, and durable
owner activation remain unchanged. This fixture is not a full Node write
qualification or a legacy package retirement witness.
