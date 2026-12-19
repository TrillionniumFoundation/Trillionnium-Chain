# Complete AckRecord decoder

This module compiles the complete original AckRecord deserialization contract
to genuine HIA. The product path contains HIA machine code and borrowed caller
buffers. Python authors source, constructs native artifacts, and checks retained
evidence; the Rust type exists only in the original observation executable.

The defining source is the complete unchanged declaration in
trillionnium/crates/trnm-worker-agent/src/main.rs. Qualification extracts that
declaration byte for byte, keeps the original locked Serde feature graph, and
compiles the derive again with Rust 1.95.0. The timestamp is a full u128; it is
never converted through u64 or binary64. All five string/Option values retain
their complete decoded UTF-8 bytes.

## Preserved behavior

Object fields may appear in any order and accept escaped spellings of the
original names. Missing required fields follow declaration order. Optional
object fields default to None. A present null still counts as present for
duplicate detection. Unknown values use the original IgnoredAny grammar,
including its string behavior and iterative nested-container handling.

A sequence requires the first five positions. The final reason_code and run_id
positions carry their original explicit defaults. Extra elements, trailing
commas, malformed numbers, duplicate fields, and syntax failures preserve the
original error category and byte-based line/column ordering.

The u128 parser follows the actual Serde JSON integer128 path: a leading minus
is rejected before consumption, integer overflow is reported after the complete
integer digit run, and decimal/exponent suffixes are handled by the enclosing
grammar. The task_id field retains the original u64/f64 rejection behavior.

There is no new parser byte or unknown-container depth limit. The surrounding
journal reader still applies its own complete-file 64 MiB and 100,000-record
bounds before typed decoding. This component does not claim to implement that
file I/O transaction, retire Rust from the worker, or activate a production path.

## Borrowed buffer ABI

The f0 entry accepts six SysV scalars, corresponding to three buffer pairs:

1. Input pointer and byte length.
2. Writable result/workspace pointer and capacity, at least input length + 1024.
3. Writable scratch pointer and capacity, at least input length.

The caller supplies valid, live, disjoint spans for the complete call. The
function owns no heap allocation or file descriptor. Capacity refusal 100
preserves both writable buffers. Successful syntax or data observation returns
its function status in the low 32 bits; the compiler ABI status in the high
32 bits must be zero.

The first 256 result bytes are 32 little-endian u64 words. Word 0 is WJACKR01.
Word 1 is the encoded result length. Words 2–5 are line, column, error category,
and function status. Words 6–9 hold unexpected-token kind, numeric bits or
decoded string length, and source byte span. Word 10 is the missing/duplicate
field index, or u64::MAX. Word 11 is the invalid sequence length.

On success words 12 and 13 hold the timestamp low/high halves, word 14 holds
task_id, and word 15 is a five-bit string-presence mask in declaration order.
Words 16–25 are five offset/length pairs relative to the UTF-8 arena beginning
at byte 256. Word 26 gives arena length. The remaining words are zero. A
present empty string has its presence bit set; a missing/null Option has that
bit clear and a zero pair. Errors publish only the 256-byte diagnostic header.

The direct compiler comparison uses the upstream's existing 1 MiB foreign-span
wrapper. The selfhost entry has no such wrapper cap. Qualification states the
different call rosters explicitly and exercises complete 64 MiB and one-byte-
larger inputs through the selfhost product. It does not increase the direct
wrapper bound.

## Qualification and provenance

Run:

    python3 -B -m unittest -v hia.tests.test_worker_journal_ack_decode

Set HIA_WORKER_JOURNAL_ACK_DECODE_EVIDENCE to an absent output directory to retain
the entire run. HIA_TOOLCHAIN_ROOT and HIA_NATIVE_COMPILER must select the fixed
repository revision and compiler identity; Rust/Cargo overrides are admitted
only through the existing original-oracle environment policy.

The test corpus covers every field order, full-width integer edges, all
missing/optional-field combinations, actual sequence/default rules, duplicate
and malformed-input precedence, Unicode, ignored values, 10,000-deep arrays,
3,000-deep objects, long strings, and the full journal-sized domain. Both native
backends execute actual compiled code in isolated ordinary observation children.
No compiler package is loaded in those children.

The reader independently checks captured genuine source, Core, native compiler
wire, actual sealed compiler invocation and byte output, unchanged linked
instruction bytes, the complete original derive fixture and dependency graph,
and every retained evidence payload. Offline receipt controls do not execute
modified native artifacts. Historical independent loader gates remain open.
