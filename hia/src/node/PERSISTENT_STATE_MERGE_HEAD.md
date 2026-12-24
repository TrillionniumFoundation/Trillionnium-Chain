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

The fixture also pairs this writer with the same backend's
`native_delta_row.hepta` reader. The original SQL projection, types, canonical
JSON checks, and row iteration execute once inside the still-open writer
transaction and once through an outside read. After commit or rollback and
closing all owner handles, another read-only transaction walks the retained
rows again. An additional fresh process opens the same database with only the
matching reader ELF, verifying final committed and rolled-back state. Per-case
correlation hashes bind row order and bytes, visibility, writer checkpoints,
and final outcomes. The fixture verifies a common trace across Rust, Direct
and Selfhost, then binds the two exact ELFs to that trace separately for each
native backend. These are fixture observations, not commit or custody proofs.

Production still requires the full original owner sequence: staging the block,
ancestry index, and deltas together and doing the original precommit readback.
Keys longer than 160 bytes must continue through the unrestricted original Rust
iterator unless production validation is independently shown to exclude them.
Production dispatch, prior validation, result publication, consensus, and
durable owner activation remain unchanged. This fixture is not a full Node
write qualification or a legacy package retirement witness.

## Original full-owner observation

The separate full-owner fixture archives the exact retained legacy Rust tree
into a disposable workspace. It adds two anchored test-only insertions:
one read-only observation point after block, ancestry, and delta staging and
before the original precommit readback, and one include inside the original
Node rollback-test module. The tracked legacy source is unchanged.

The oracle builds an independent sorted key union from the original owner's
verified prior and executed output States; it does not read the write loop's
expected deltas. Before commit, it compares that union's exact encoded
changed rows against the original typed decoder reading actual rows in the
writer transaction. A qualification worker starts before admission with
the two exact native images and source hashes bound to one receipt identity.
The original Rust test module sends a bounded batch of immutable head frames
and staged SQL row frames through inherited child stdio with a bounded Rust
channel and absolute deadline. It compares each
native reply, including all borrowed spans, with the independent Rust oracle
while the original transaction remains open. The worker never receives a
database path or handle. This is test process separation, not OS sandboxing.
The original Node crate retains its forbid-unsafe policy.

The fixture executes the original six-fence cancellation test with its
observer unarmed, then observes the ordinary development owner at its actual
`BeforeDurableCommit` fence and at a successful commit. It compares the
typed contents of ten publication tables, nonce and active state, independent
row membership, and original Node cold reopen. A cancelled admission reopens
unchanged; a committed one follows the original recovery activation, changing
only active/kv/events with the independently executed State and next nonce.
For each pinned backend, wrong output, missing output, and the absolute
exchange deadline invoke the same original precommit refusal. Each case
matches the original cancellation result and cold reopen. All ordinary
owner readback, capability, and commit authority remain in original Rust.
This proves live co-execution only for the bounded Linux x86_64 test; it is
not a whole-State, worker-authority, or production path cutover.

The same finite receipt exchange also runs with the original
`Node::open_with_authenticated_state`. Observation remains after the original
authenticated publication has staged its account archive and successor
commitment, not at the earlier callbacks used while preparing or verifying
those writes. Typed whole-table observations add `archive_nodes` and
`native_state_commitments` to the ten ordinary tables. The positive receipt
must match the original authenticated commit and cold activation; a wrong
receipt must match the original rollback across all twelve tables, active State,
and nonce, including after a fresh authenticated reopen. Archive images are
checked by the original Rust observer; the worker still receives only the
same bounded head and typed delta-row frames and does not own the archive.
