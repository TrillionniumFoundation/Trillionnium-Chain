# Ordinary grouped-shard reservation, HIA v1

This explicitly selected Linux x86-64 profile replaces only the arithmetic in
`storage_reservation` in the ordinary Node grouped-shard storage call. The
complete original Rust method remains the default and the differential oracle.
It does not enable production, change a native parent owner, authorize payment,
or qualify the whole Node, storage system, or chain.

## Selection and ownership

The Node feature `hia-node-grouped-shard-reservation-native` forwards to the
existing `trnm-sqlite-io-boundary` crate. An explicitly selected build also
requires `TRNM_NODE_GROUPED_SHARD_RESERVATION_PROFILE=selfhost`. A selected
feature with a missing or unknown profile, or a profile without its feature,
is refused. The original Node `forbid(unsafe_code)` remains in force.

The existing safe FFI boundary contains the exact static entry. The Node adapter
only marshals the original limits and usage and translates the two original
refusals. There is no Rust arithmetic fallback in the selected production call.

The result is a proposed allowance. The original Node still performs its
provider, funding-anchor, complete-plan, and original parent checks before it
assigns `verification.committed`. HIA does not change the verification budget,
codec budget, cache, providers, journal, contracts, or M12 parent state.

## Exact borrowed ABI

The HIA entry is the first function
`f0(readbuf, mutbuf, mutbuf) -> u32`. The actual stock selfhost object ABI passes
three pointer/length pairs and returns its status in the existing 64-bit
register convention. The only exported renamed symbol is
`trnm_node_grouped_shard_reservation_hia_v1`; the object has no imports.

All integers below are little endian. The input must be exactly 72 bytes.

| Offset | Width | Field |
| --- | --- | --- |
| 0 | 8 | Number of chunks |
| 8 | 8 | Wire bytes |
| 16 | 8 | Original source bytes |
| 24 | 4 | Already committed attempts |
| 28 | 4 | Attempt limit |
| 32 | 8 | Already committed input bytes |
| 40 | 8 | Input-byte limit |
| 48 | 8 | Already committed reconstruction bytes |
| 56 | 8 | Reconstruction-byte limit |
| 64 | 8 | Already committed cache bytes |

The output requires at least 32 bytes. On success it contains four consecutive
64-bit words: cumulative attempts, input bytes, reconstruction bytes, and the
unchanged cache-byte count. The cumulative attempts must fit `u32`.

The operation performs the same ordered checks as the complete original:

1. Convert the chunk count to `u32`, double it with checked arithmetic, and add
   it to committed attempts.
2. Double wire bytes with checked arithmetic and add them to committed input.
3. Add wire and source bytes, double that extent with checked arithmetic, and
   add it to committed reconstruction.
4. Check all three cumulative limits and preserve the cache count.

Arithmetic refusal has priority over the later limit check. There is no output
write until all checks pass. Status `1` maps to `NATIVE_CELL_GROUPED_SIZE` and
status `2` maps to `NATIVE_CELL_GROUPED_VERIFICATION_RESERVATION`. Status `102`
rejects an invalid borrowed-buffer shape. An unknown status or a changed
buffer guard becomes the distinct `NATIVE_CELL_GROUPED_HIA_CONTRACT` error.
Scratch and input bytes remain unchanged. No pointer is retained.

## Source and execution evidence

The build profile binds the exact actual selfhost archive independently of its
manifest and checks every declared source row. The producer uses the original
locked HIA toolchain and original sealed-memfd compiler path, followed by the
original symbol, archive-member, and source-interval checks. It emits only to a
fresh external output directory; emission alone is not execution evidence.

The selected Node unit tests compare this call with the complete original Rust
method, including exact error text, all checked-overflow boundaries, each
limit, prior nonzero usage, unchanged cache, and unchanged codec/usage owners.
The existing ordinary grouped-shard tests exercise the original public Node
entry with this explicit feature. Test results and any failures must be kept
with the exact source and archive that actually ran. A candidate or emitted
archive must not be described as a successful native qualification.
