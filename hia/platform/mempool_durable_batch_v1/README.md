# Native ordered local-pool batches

This component moves both complete ordered group operations from the existing
Node's durable local-pool implementation into HIA. It implements the selection
loop in `pool_mining_batch_with_control` and the retained-prefix/raw-binding
operation in `pool_validate_batch_with_control`. The caller supplies the complete
immutable groups already admitted by `pool_groups_with_control`.

The native code filters queued groups in their original order, checks each whole
group against the record and raw-byte budgets, and stops at the first group that
does not fit. It neither splits that group nor skips it to collect later work.
Binding first checks the number of groups, then all group identifiers in order,
then the complete transaction vector including every element boundary and byte.
A successful binding publishes the original source projection, so the existing
M05/M06 caller can use that exact source-derived transaction sequence.

The existing Node owns reconciliation, SQLite read consistency, parent/context
and miner identity, actual admission, cancellation, final parent recheck, and
durable transactions. The static module has no imports, allocation, I/O, global
state, callbacks, or retained pointers. Its Rust adapter only admits bounded
borrowed extents, constructs the ABI frame, invokes the native object, and
materializes the returned typed values. There is no runtime Rust implementation
of either successful group operation inside this adapter.

The [ordinary Node integration](../mempool_durable_node_v1/README.md) selects
both operations through the safe M05 interface using
`hia-mempool-durable-native` and `TRNM_MEMPOOL_DURABLE_PROFILE=selfhost`.
The Node keeps its existing admission and persistence boundaries. The original
Rust fragments remain the default profile and the independent comparison
authority; a selected native refusal does not switch to that profile.

## Borrowed ABI

`batch.hepta` exports the stock Selfhost
`f0(readbuf, mutbuf, mutbuf) -> u32`. The static publisher renames it to the
`uint32_t trnm_mempool_durable_batch_hia_v1` declaration in `abi.h`.
All three buffers must be live, disjoint, and held for the synchronous call.

The input begins with eight little-endian 64-bit fields:

| Offset | Meaning |
| --- | --- |
| 0 | Eight bytes `LPBV1` followed by three zero bytes |
| 8 | Operation 0: select; operation 1: bind |
| 16 | Select record budget; zero for bind |
| 24 | Select raw-byte budget; zero for bind |
| 32 | Complete retained group count |
| 40 | End offset of the retained-group region |
| 48 | Claimed batch group count; zero for select |
| 56 | Claimed batch transaction count; zero for select |

Each retained group is its 32-byte ID, a `u64` state code, a `u64` row count,
then that many rows. A row is a `u64` raw length and the exact raw bytes. States
are 0 queued, 1 sequence-consumed, 2 expired, and 3 blocked. The complete retained
region admits at most 256 groups/rows, 1–16 rows per group, 1–2048 bytes per row,
and 524288 total raw bytes, matching the enclosing existing pool domain. No group
ID, signature, database state, or nonce is authenticated by this wire admission.

Select requires an exact end of input after the retained groups. Bind appends
the claimed 32-byte group IDs followed by the claimed length-framed transactions.
The native implementation admits every source group before selecting a prefix,
then checks the claimed group count, all IDs, row count and complete raw sequence.

Successful output starts with four little-endian `u64` fields: selected group
count, selected row count, selected raw bytes, and total output bytes. It then
contains all selected group IDs and length-framed rows. The input, scratch, and
output suffix are unchanged. Every rejected call leaves all three spans unchanged.

| Return | Meaning |
| --- | --- |
| 0 | Complete projection published |
| 1 | Malformed ABI header or operation |
| 2 | Output too short, after complete semantic admission |
| 3 | Malformed retained-source frame |
| 4 | Original `POOL_BATCH_LIMIT` |
| 5 | Original `POOL_BATCH_BINDING` |

For select, original budget rejection precedes retained-source parsing. For bind,
the complete source is admitted first, group count precedes IDs, and IDs precede
raw comparison. Output capacity cannot obscure an earlier binding refusal.
The safe Rust adapter checks bounded source/candidate extents before allocating,
while retaining the original limit-before-source error order.

The largest admitted source uses 256 rows of 2048 bytes. Binding it together with
its complete duplicate transaction vector takes more than 1 MiB; this exact
case uses the existing private Selfhost wide-input qualification and the ordinary
static C/Rust ABI. Direct retains its existing 1 MiB wrapper bound. No compiler
or shared runner limit is enlarged.

## Build and execute

Use the fixed `hia/toolchain.lock.json` checkout and the existing native compiler
with SHA-256 `87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54`.

```sh
python3 -B -m hia.platform.mempool_durable_batch_v1.build --out /absolute/fresh/build
python3 -B -m hia.platform.mempool_durable_batch_v1.qualify --out /absolute/fresh/evidence
```

The complete qualification executes original Rust 1.95 operations, native
Direct/Selfhost comparisons, malformed and atomic-refusal controls, complete
maximum-byte binding including a changed final byte, a real C static client,
and typed Rust static consumers. Missing original compiler or native execution
fails; no test is skipped. `report.json` captures source intervals, actual build
identities, source-bound original executable, comparison counts and failures.

The three `original-*.rs` fragments are copied byte-for-byte from the identified
original Node methods. The original reference compiles those exact loops and
guards. It also requires each retained fragment to remain present exactly once
in the current ordinary Rust owner; surrounding adapter changes do not relabel
the original whole-file identity. Original source, candidate source, native
execution and ordinary Node integration are reported separately.
