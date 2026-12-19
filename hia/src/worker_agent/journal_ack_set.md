# Accepted task projection and membership

The genuine HIA `journal_ack_set.hepta` and `journal_ack_contains.hepta`
implement the set semantics of the original `load_acked` and `is_task_acked`
functions. Only a status equal to the eight UTF-8 bytes `accepted` contributes
a task ID. Any accepted occurrence includes that ID, even if a later occurrence
has a different status. Duplicates collapse. IDs use the complete unsigned
64-bit domain.

The set producer consumes a successful Ack-kind `WJTRD01` view from the typed
read owner. It admits the complete owner envelope and every successful
`WJACKR01` record before changing writable spans. It checks all raw/index bounds,
the exact contiguous alignment and zero padding, decoder output lengths,
successful status/category, arena length, and the status string span. It relies
on the genuine decoder for the complete record's typed field semantics.

HIA then selects accepted IDs, performs unsigned heapsort, and removes
duplicates in place. Sorting has bounded `O(n log n)` work and uses caller-owned
scratch. The deterministic sorted representation is private; it makes no claim
about Rust `HashSet` iteration order.

## Set buffer ABI

`f0(readbuf view, mutbuf output, mutbuf workspace) -> u32` uses six pointer/length
scalars over live, owned, disjoint spans. A valid view has at most 100000 records.
Workspace requires `64 + 8 * input_record_count` bytes. Success returns the
encoded output length, at most 800016 bytes.

Output is `WJACKS01`, a little-endian `u64` count, and that many strictly
increasing little-endian `u64` IDs. Workspace words are required output bytes,
input record count, accepted occurrence count, unique count, required workspace
bytes, complete-sort flag `1`, and two zeros. The scratch array starts at byte
64. Its first `unique_count` words hold the sorted set after projection.

| Return | Effect |
| --- | --- |
| Encoded byte length | Publishes the complete sorted set |
| `0xfffffffe` | Output too short; output unchanged, complete measurement and set retained in scratch |
| `0xfffffffb` | Workspace too short; both writable spans unchanged |
| `0xffffffff` | Invalid private container; both writable spans unchanged |

No output is published before complete validation, filtering, sorting,
deduplication, and exact output-capacity admission. Output and workspace
suffixes beyond their declared working regions remain unchanged.

## Membership buffer ABI

`journal_ack_contains.hepta` exports
`f0(readbuf sorted_set, mutbuf query, mutbuf result) -> u32`. The fixed native
entry profile requires the second span to be writable; this component only
reads it and preserves it exactly. The query is one eight-byte little-endian
task ID. The result requires eight bytes and receives
`0` or `1` as a little-endian `u64`. A successful call returns zero.

The entry validates the complete `WJACKS01` representation and strict unsigned
ordering, then performs HIA binary search. Invalid set/query data returns
`0xffffffff`; a short result returns `0xfffffffe`. Refusals preserve the result,
and success preserves any result suffix. No host lookup or hash-set service
participates in the native computation.

## Qualification boundary

Tests freshly build the actual full Ack decoder and both new components for
Direct and Selfhost. Native-only observers form owner-compatible views from
actual decoder outputs, exercise filtering/deduplication, and call the actual
membership product. They cover exact status spelling, control/Unicode strings,
all unsigned ID boundaries, duplicate and reordered records, optional fields,
multiple string-arena layouts, empty sets, capacity refusals, and 100000 actual
Ack decode calls in the full-size Selfhost case.

The Rust observer inserts the original `load_acked` and `is_task_acked` function
declarations byte for byte from the pinned original main source. A typed fixture
replaces the preceding `load_ack_records` boundary. Thus the oracle executes
the unchanged filtering, collection, and membership functions; it does not
claim to recompile the complete original journal or its filesystem read path.
The typed read owner and its original comparison qualify that preceding
boundary separately.

These kernels do not activate worker services, retire the original Rust
packages, close independent loader/fault gates, or claim a native whole chain.
