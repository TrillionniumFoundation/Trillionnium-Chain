# Physical two-record native generation semantic prefix (M12)

This private continuation requires exactly six admitted ordered SQLite events
under the physical no-follow preflight and the held fenced reader. The
existing native SQLite path validates journal metadata, exact schema, Borsh
structure and the event hash chain. After the final SQLite row-step, but
before sending FINALIZE, HIA projects the exact configuration and two
Prepare, two Intent, and two BindJob event bytes into the qualified
two-record global reducer. Its record outputs are held privately. Failure
seals the continuation before any finalize or commit; success publishes the
66-byte candidate only after real read transaction commit and SQLite close.

For this test, the fixture starts with exact schema bytes from the unchanged
original Rust SQLite owner. Its six rows are mechanically persisted from the
Rust-derived corpus under the original event hash rule, and the unchanged
locked Rust State::apply witness independently validates or rejects that
same interleaving. This is not a claim that the original production APIs
persisted these six particular fixture rows. Physical tests on both pinned
HIA backends exercise alternate pair orders, structurally valid rehashed
semantic violations, and an independent writer while the read is held.
They inspect private staging length without exposing the candidate before
physical close.

Only this finite two-record order is qualified. It does not replace general
business-state replay, operate a live owner, enforce recovery authority, or
prevent pathname swaps.
