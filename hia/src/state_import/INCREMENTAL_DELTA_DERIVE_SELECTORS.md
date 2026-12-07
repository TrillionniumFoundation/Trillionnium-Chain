# M13 incremental delta operation selectors

[`incremental_delta_derive_selectors.hepta`](incremental_delta_derive_selectors.hepta)
ports the ordered row comparison in
[`derive_incremental_delta_v0`](../../../trillionnium/crates/trnm-state-import/src/lib.rs).
It walks two fully validated ordered row sets in unsigned lexicographic
(namespace, key) order. A base-only row emits a deletion, a target-only
row emits an upsert, and a shared key emits an upsert only if its value
bytes differ. An empty value is an upsert value, not a deletion.

The private, immutable input begins with the base and target row counts
(two big-endian 64-bit integers), followed by the base and then target
rows. Each row holds four little-endian 32-bit words (namespace length,
key length, value length, presence tag 1) followed by the three byte
fields. Exact framing is required. The input is capped at 1 MiB and eight
rows per set. The caller supplies at least 768 disjoint scratch bytes and
17 disjoint output bytes. Successful output holds a one-byte count
followed by that many selectors: 0 through 7 delete the indexed base
row; 128 through 135 upsert the indexed target row. Bytes beyond the
output count are untouched. Refusals leave all output bytes untouched.
The limits and selector format are private; neither changes the Rust
protocol or a durable schema.

The locked Rust reference calls the original derive function with a
synthetic root-builder fixture, records the original operation order and
values, and independently checks their operation digests. Both HIA
backends execute their native selectors against the same vector corpus.
The HIA kernel computes no operation digest, delta root or application
root. It does not verify a checkpoint, provide a trusted root builder,
install anything, or take ownership of a SQLite store.
