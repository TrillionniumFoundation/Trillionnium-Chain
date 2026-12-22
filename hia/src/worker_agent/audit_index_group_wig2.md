# Native global Worker audit-index grouping

The audit_index_group_wig2.hepta component constructs all eight sorted
index maps from one complete ordered set of canonical selected export
rows, up to 100,000 rows. HIA owns leaf partitioning, local grouping,
global ordinal rebasing, key comparison, map merging and hit concatenation.
Its result is the existing WIX1 wire. JSON serialization is separate.

The original 64-row audit_index_group.hepta, audit_index_wire.hepta, their
tests and all existing component declarations remain unchanged. Explicit
imports reuse the original leaf helpers, without host-generated grouping.

## Consumer boundary and order

The input is the ordinary exporter's already selected canonical rows.
The generic Rust index builder has a wider domain and remains available.
Complete ingress decoding, selection and canonical label policy precede
this component.

The intended actual sequence is:

1. Finish the primary Markdown or JSONL write.
2. Encode all ordered rows and make one native WIG2 group call.
3. Strictly decode the retained WIX1 bytes into the existing index type.
4. Perform the original ignored first-task query.
5. Measure native JSON, then allocate an exact output span.
6. Emit with the original native WIX1 serializer on the retained bytes.
7. Write the index using the existing file operation.

The boundary checks shape, capacity, UTF-8, ordering, ordinal range and
coverage. It does not partition, sort, group, merge, normalize or repair
native output. There is no host grouping or serialization fallback.

## ABI and input

The first entry and linked symbol are:

    f0(input: readbuf, output: mutbuf, scratch: mutbuf) -> u32
    trnm_worker_audit_index_group_wig2_hia_v1

All spans are live and disjoint. Input is immutable. Success returns the
complete WIX1 extent and changes only that output prefix. Both refusal
results leave the entire output unchanged.

| Return | Meaning |
|---|---|
| 40 through the proved bound | Complete WIX1 result |
| 0xffffffff | Invalid input or inconsistent internal structure |
| 0xfffffffe | Insufficient scratch or output capacity |

Scratch's required prefix may change on success or refusal. Its suffix
never changes. Invalid top-level headers reject before workspace checks.
A short workspace may reject before deep row validation. With sufficient
workspace, every row and the exact input end are checked before output
publication or output-capacity refusal.

All WIG2 integers are little-endian:

| Part | Representation |
|---|---|
| Header | ASCII WIG2 followed by u32 N, at most 100000 |
| Row header | Full-domain u64 task ID, followed by six u8 byte lengths |
| Payload order | Status, provider, model, agent protocol, compliance profile, fingerprint |
| End | Exact, without trailing bytes |

Status is exactly rejected, failed_adapter, failed_submission or
reveal_submitted. The five optional payloads are printable ASCII with
byte ceilings 64, 128, 3, 64 and 64. Their bytes are opaque. Existing
leaf logic derives terminal for rejected and active for the other
statuses. Optional zero length means absence. A typed caller must reject
a distinct Some("") rather than silently encode it as None. Actual
canonical export rows already contain absent or nonempty labels.

No trimming, case conversion, alias lookup or protocol/compliance policy
is added by WIG2.

## Complete capacity proof

The fixed row header is 14 bytes. The largest status is 17 bytes:

    input bound = 8 + (14+17+64+128+3+64+64)*N = 8 + 354*N

At 100,000 rows this is exactly 35,400,008 bytes.

The WIX1 base is 8 bytes plus eight 4-byte map headers. Each row contributes
at most one 8-byte entry header, its key and a 4-byte ordinal in each map.
The eight key ceilings sum to 20+17+8+64+128+3+64+64 = 368:

    final WIX1 bound = 40 + (8*12 + 368)*N = 40 + 464*N

This safe bound does not require all independent maxima to be attainable
simultaneously. At 100,000 rows it is 46,400,040 bytes.

With L = max(1, ceil(N/64)):

    B(N) = 464*N + 40*L
    S(N) = 102400 + 2*B(N)

| Scratch region | Extent |
|---|---|
| Original leaf workspace | [0, 102400) |
| Merge A | [102400, 102400+B) |
| Merge B | [102400+B, 102400+2*B) |
| Unchanged caller suffix | Begins at S(N) |

For zero rows, L=1, B=40 and S=102480. For 100,000 rows,
L=1563, B=46462520 and **S=93027440 bytes**.

S describes scratch only. Input, output, decoded maps, JSON, allocator
overhead and executable memory are additional. The standalone full-domain
test records actual process peak RSS separately.

## Native invariants

HIA partitions rows into consecutive runs of at most 64 and uses the
original field/group helpers. It rebases each local ordinal by the run's
global start and packs leaf WIX1 frames into A. Each generated frame
header records the complete global count.

Each pass merges adjacent frames into the other buffer. Keys use strict
bytewise lexical order, including decimal task keys: 1, 10, 2. Unequal
entries copy unchanged. Equal keys are emitted once with left hits
followed by right hits; the native join checks last-left < first-right.
Consecutive input intervals establish this relation, and adjacent merge
passes preserve it, including odd unpaired runs.

Combining equal entries removes a duplicate header/key and combining
frames removes one frame header. No pass can exceed its packed input
extent. Thus two B-sized buffers suffice without host chunking, a Rust
merge or descriptor arrays. Zero rows produce the ordinary 40-byte WIX1.
Output publication happens only after every leaf, merge and exact input
end has been accepted.

## Verification

The two new suites are:

- hia/tests/test_worker_audit_index_group_wig2.py
- hia/tests/test_worker_audit_index_wire_measure.py

They execute real Direct and Selfhost artifacts through the unchanged
NativeModule runner. The six new tests plus four unchanged original
tests cover 0/1/63/64/65/127/128/129/257/513 rows, full u64 task IDs,
decimal lexical ordering, long shared prefixes, cross-run equal hits,
exact capacities, late invalid rows, malformed/trailing frames, whole
input preservation and output/scratch suffixes.

The explicit complete-domain utility is:

    python3 -m hia.tests.worker_audit_index_wig2_large \
      --native-directory /absolute/path/to/built-selfhost-artifacts \
      --output /absolute/path/to/new-external-evidence

Its input directory supplies selfhost-group.so, selfhost-measure.so and
selfhost-wire.so and their exact build_native receipts. All compiler,
source-closure, helper and artifact identities are checked before/after.
An isolated native child receives 100,000 maximum-width rows. Python
constructs only the input and independent assertion oracle.

The child retains three distinct sealed memfds, verifies distinct loader
handles/f0 addresses, and compares complete loaded .text and executable
PT_LOAD bytes with captured ELF bytes and actual R-X mappings. Eight
actual calls cover group/measure/emit, late invalid wire measurement and
emission, short group output, a late invalid row and short scratch.
Child and parent both compare complete native wire and JSON bytes.
Signals, launch errors, timeouts and missing output fail.

The standard Direct wrapper and NativeModule caps do not change. The
large result proves Selfhost ABI behavior, not large-domain Direct
execution or ordinary Worker CLI qualification.
