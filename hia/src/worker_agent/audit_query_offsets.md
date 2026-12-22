# Worker generic query offsets: WQO1 native selection

This component replaces the offset filtering shared by the Worker's two generic borrowed query helpers. It selects each offset that is strictly less than the actual exports slice length, in its original order. Duplicate offsets remain duplicated. An out of bounds offset contributes no result.

The HIA entry is trnm_worker_audit_query_offsets_hia_v1, exposed by the source module's f0. Rust owns the BTreeMap lookup, task-id decimal key construction, the existing provenance lookup normalization calls, and materialization of borrowed references from the validated native output. HIA owns the complete offset predicate and ordered selection. It does not receive keys, record contents, labels, index version, or index.total_records.

## Original ownership and semantics

The original source oracles are these complete functions:

| Original function | Bytes | SHA256 |
| --- | ---: | --- |
| query_audit_export_by_task_id | 370 | 34d3daf2ffc2dd71f789daf034123a0440f4e40d11281e83864327f718f6cd42 |
| query_audit_export_by_provenance_fingerprint | 539 | 09ab304007cc0b85afc6609758eec43fa7a5c7c5323a2f274634f91948592f46 |

Both original functions use rows.iter().filter_map with exports.get(*idx). This implies all of the following:

- Selection is based on exports.len(), irrespective of index.total_records or index version.
- No offset sorting, deduplication, coverage requirement, or monotonicity requirement exists.
- References may repeat, and their addresses must continue to identify the corresponding original exports element.
- A map key does not require the referenced record's task_id or provenance label to agree with it.
- A missing map entry produces an empty result.
- Out of bounds offsets are skipped, including usize::MAX.
- Malformed or unrelated maps are not inspected by these generic helpers.

The task-id helper first creates the original decimal string and performs the original BTreeMap lookup. The provenance helper first calls the original normalization dispatcher, returns an empty vector for None, and otherwise performs the original map lookup. The real CLI handler has already performed its own normalization before invoking the provenance helper. Those two calls remain separate: the original 16-layer normalization is not idempotent for all accepted strings.

The CLI separately validates an index before invoking these helpers. Generic out of bounds skipping is therefore exercised directly through the original Rust helpers and the native ABI; it is not claimed as acceptance of a bad index by the CLI.

## Input frame

All multibyte values are unsigned little-endian integers. The complete frame is exactly 24 + 8*N bytes.

| Offset | Width | Meaning |
| ---: | ---: | --- |
| 0 | 4 | ASCII WQO1 |
| 4 | 4 | Reserved, all zero |
| 8 | 8 | Actual exports slice length |
| 16 | 8 | Number N of input offsets |
| 24 | 8*N | Input offsets in original order |

An empty offset vector is a valid 24-byte frame. Every u64 offset value is structurally valid. Large offset values are ordinary inputs to the selection predicate, not malformed values.

There is no row-count, byte-count, 64-row, 100000-row, 65536-byte, or 1-MiB business limit in the component. A complete native span must be physically representable by the platform ABI. The Rust bridge separately checks usize geometry when constructing an actual owned frame.

The original Direct and Selfhost Python invocation limits are unchanged. The paired tests use an 800032-byte input for 100001 offsets, which exceeds the old query component's 65536-byte domain and remains within the existing Python wrapper's 1-MiB per-span limit.

## Output frame and statuses

On success, output begins with an unsigned LEu64 count K, followed by K unsigned LEu64 offsets. K is the number of input values x for which x < exports_len. The offsets are emitted in their original order, including duplicates.

| Return value | Meaning | Output effect |
| --- | --- | --- |
| 0 | Complete successful selection | Writes exactly 8 + 8*K bytes |
| 0xffffffff | Malformed complete frame | Writes nothing |
| 0xfffffffe | Insufficient output span | Writes nothing |

The status is not an output length. Neither N nor K is narrowed to u32. Empty selection succeeds with an eight-byte output containing zero, and an output capacity below eight is insufficient even for an empty input vector.

Input and scratch are never written. Scratch is unused; an empty scratch span is valid. Successful output preserves every byte after its complete result. Both refusal statuses preserve the entire output allocation. The three spans must be disjoint, as required by the borrowed byte-span ABI.

## Complete validation and atomic refusal

The entry validates the entire frame before evaluating output capacity or writing output:

1. Require at least 24 input bytes.
2. Validate WQO1 and the zero reserved word.
3. Subtract the header from the physical input length.
4. Require the remainder to be divisible by eight.
5. Require the declared count to equal that exact quotient.

A forged count, short header, truncated offset, surplus offset, trailing partial word, bad marker, or nonzero reserved byte is malformed. There are no trailing bytes outside the frame. Malformed input takes precedence over insufficient output, including zero output capacity.

The first selection pass counts retained offsets and writes nothing. Only after that pass and the complete output-capacity check does the second pass emit the count and retained values. No refusal path can expose a partially written result.

Let L be the input byte length, N its validated count, and K the selected count. Exact framing establishes L = 24 + 8*N. Since K <= N, the result length satisfies:

    8 + 8*K <= 8 + 8*N = L - 16.

Consequently the needed output geometry is representable whenever the validated physical input span is representable. The implementation validates division and remainder before using the untrusted declared count; it does not multiply a forged count to establish framing. Pass cursors advance only within that already validated span.

These are arithmetic arguments over the native ABI domain. The test evidence distinguishes them from concrete allocated records. It does not claim to have allocated a u64::MAX-length exports slice or an input larger than the machine can address.

## Explicit helper closure

The only reused functions are unchanged wa_read and wa_word from src/worker_agent/audit_report.hepta. The component include entry explicitly names both functions. The source closure also records the unchanged audit_text.hepta source required by the existing registry dependency graph. Composition verifies that every referenced function is defined.

All calls made by this entry use positive widths: four bytes for header words and eight bytes for u64 values. No zero-width wa_word invocation exists, including the zero-selected case, which emits its eight-byte zero count.

The historical audit_task_query and audit_task_query_pretty components remain unchanged. Their framing, limits, coverage requirements, or task-to-record predicates do not substitute for the generic helper semantics.

The final HIA source is 6949 bytes with SHA256 4a196683e7ff9f1df160ef3a930a0f0fbf64514b1b983cd10818c00791705c47. The initial core attempt is preserved: it rejected repeated SSA names before emission. The corrected source applies only explicit block-prefixed alpha renaming, with an exact inverse proof; operations, constants, control-flow edges, and the include closure are unchanged.

## Original Rust oracle and native verification

test_worker_audit_query_offsets.py compiles fresh Rust 1.95.0 code containing the complete original EnterpriseAuditExportRecord and AuditExportIndex declarations, the two exact original query functions, and the five exact original normalization dependencies. It does not substitute a host-only approximation of map lookup or normalization.

The 18-field export type retains its original Serde declarations. The oracle build verifies the original workspace lock, the exact projected dependency graph, the record declaration identity, and dependency object identities before and after compilation. A validated existing dependency closure may be reused; the borrowed query oracle itself is compiled fresh. The observed native qualification reused the frozen original Serde closure and did not run full Workspace Cargo.

Each oracle result checks that every returned reference is pointer-identical to the corresponding element of the actual exports vector. It reports both the original selected map offsets and the actual helper's retained record ordinals. Those independent original outputs become the native input and expected output.

Four actual paired tests cover:

- 414 original Rust semantic cases: both helpers; empty and missing entries; task-id decimal key behavior; arbitrary declared index totals and versions; duplicate and unordered offsets; unrelated map data; printable punctuation; invalid label text; and distinct first/second normalization results at 17, 32, 33, and 63 layers.
- Full unsigned numeric comparisons around 2^32, 2^63, and u64::MAX, including zero-length and zero-kept results. These are actual native arithmetic calls with small input vectors. The evidence explicitly marks that no corresponding enormous exports slice was allocated.
- 47 malformed complete frames, each exercised with output capacities 0, 7, and 64 and with empty or nonempty scratch, checking malformed-before-capacity precedence and byte-exact refusal atomicity.
- Three actual 100001-record and 100001-offset original Rust cases: mixed retained and excluded values, an entirely retained duplicate/unordered sequence, and an entirely excluded sequence. Each 800032-byte native input is tested with generous, exact, and one-byte-short output capacities.

Source guards reject mutations to the original borrowed query body, the original normalization loop, and original dependency text before invoking the Rust compiler. Original function bodies and historical test sources are preserved.

The observed paired run passed all four tests, with 1573 Direct calls and 1573 Selfhost calls. Every native invocation records the input request, complete output, complete stderr, process status, and the loaded artifact identity. Both executed library files match the earlier emitted library files in full. Each call compares the entire input, entire scratch, and complete output allocation against its expected state.

The freeze manifest binds source closure, compiler identities, generated core, native receipts, original and corrected core attempts, original Rust oracle source and binary, all subprocess streams, actual test roster, and complete durable job status records. Native equivalence does not itself claim ordinary Worker qualification; the real selected consumer, static publication, complete Worker tests, original-source inverse, and CLI composition have their own gates.
