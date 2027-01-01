# Grouped-shard resource totals, HIA v1

This source candidate replaces only the five checked additions at the end of
one already validated child's pass through `validate_group`. The existing
Rust path remains the default. Explicit feature selection uses the HIA path.
Both paths retain the same child traversal, provider and owner checks, subject
and beneficiary comparisons, funding rules, parent aggregate checks, journal
ownership and transaction effects. The separate storage byte-block
multiplication remains in Rust before this arithmetic boundary.

The 80-byte little-endian input has five previous totals at offsets 0, 8, 16,
24 and 32, followed by five increments at 40, 48, 56, 64 and 72. Lane zero is
the monetary reservation; lanes one through four are resource indices 0–3.
All ten values retain the full `u64` domain. The output is the five successful
totals in the same order, occupying its first 40 bytes. A larger output span
is allowed; its tail remains unchanged. Scratch is unused.

The kernel first checks the exact input size and minimum output size. It then
adds monetary reservation, resource 0, resource 1, resource 2 and resource 3
in that order. Each wrapped unsigned sum must be at least its previous total
before the next addition can execute. No output byte is written until all
five additions succeed. Status 1 preserves
`NATIVE_CELL_GROUP_MONETARY_OVERFLOW`; status 2 preserves
`NATIVE_CELL_GROUP_RESOURCE_OVERFLOW`. Shape refusal is status 102.
Simultaneous monetary and resource overflow therefore reports monetary
overflow. Resource errors retain their original common error string.

The safe Rust boundary supplies disjoint live arrays, checks the full original
input, output guards and tail, and all scratch bytes, and requires any refusal
to leave the complete output unchanged. It compares the complete `u64`
native status; unexpected status or buffer modification becomes the distinct
native-contract error. Success must be at least each of its two nonnegative
operands in every lane. These checks perform no replacement checked addition,
recomputation or fallback. The original child fields are marshalled only after
the existing subject and payee check.

The arithmetic test template embeds the complete original 343-byte Rust
fragment without editing it, using typed snapshots for the original child
claim field and four-resource vector. It compares that reference, the safe
native boundary and the actual Node adapter for 531 direct cases, 14 ordered
sequences and 20 raw shape, refusal and output-tail cases. Actual isolated
x86-64 execution passed all 565 cases at both O0 and O2. The same complete Core
also emitted an AArch64 object, whose actual QEMU O0 and O2 executions matched
all 565 original reference observations and preserved every refusal buffer.
These observations establish arithmetic behavior for the retained objects;
they do not establish ARM hardware or whole-Node qualification for a later
commit. The original seven Node methods and all final committed-source
checks remain separate obligations.

## Explicit architecture profiles and source publication

The feature is `hia-node-grouped-shard-resource-totals-native`.
`TRNM_NODE_GROUPED_SHARD_RESOURCE_TOTALS_PROFILE=selfhost` requires matching
x86-64 Linux host and target; `aarch64-direct` requires matching AArch64 Linux
host and target. Both require little-endian representation and 64-bit pointers.
Unknown profiles and a profile without the feature are rejected. The feature
is not enabled by default, and a selected profile has no Rust fallback.

The x86-64 publisher binds exactly 24 sorted sources and the independently
emitted 6302-byte archive with SHA256
`8852832bc3db55b2f2e1ea5f0ded5b3ed029407dcd48c2843f34afb2d0c4c794`.
The AArch64 publisher binds those sources plus its contract, publisher,
direct-target adapter and target lock: exactly 28 sources. Its machine and
archive contract is in the sibling AArch64 namespace. The generated HEX and
manifest files are not in either source roster.

Each manifest must come from its actual publisher over the final merged
checkout. Existing reservation and byte-total manifests also bind
`types.rs` and the feature/build sources; all four must be regenerated through
their original publishers. Prior 3ad8 qualification belongs to that earlier
source. A new committed HEAD still requires the original reservation and
byte-total checks as well as this profile's arithmetic, original Node,
format, strict Clippy and refusal checks. Production activation remains false.
