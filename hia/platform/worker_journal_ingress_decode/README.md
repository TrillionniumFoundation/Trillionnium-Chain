# Complete MessageIngressRecord decoder

This component compiles the complete original MessageIngressRecord and nested
LlmProvenanceRecord deserialization contracts to genuine HIA. Its product path
uses HIA machine code and borrowed caller buffers. Rust appears only in the
separate original observer. Python authors, builds and verifies the component.

The defining declarations are copied unchanged from
trillionnium/crates/trnm-worker-agent/src/main.rs. All 22 main fields and all five
nested provenance fields survive. Both timestamps retain all 128 bits, task_id
retains all 64 bits, and reputation_delta covers the complete signed i32 range.

## Preserved derived behavior

Object keys may appear in any order. Escaped spellings that decode to the exact
field name identify the same field. The nine required main fields are checked
in declaration order after an object closes. Missing options become None.
Explicit null also becomes None but still participates in duplicate detection.
An absent llm_provenance differs from a present provenance object with all five
fields absent.

A main sequence requires its first nine positions; the remaining thirteen
positions have their original serde(default). A nested provenance sequence
requires its first three positions, including explicit null when absent.
agent_protocol and compliance_profile carry the original explicit defaults.
The map and sequence rules are therefore preserved separately.

Known field names and string values retain the original strict string parser.
Unknown values use the already qualified original IgnoredAny grammar, including
its distinct string handling and iterative nested-container traversal. The
decoder introduces no new unknown depth or input byte limit. It does not replace
IgnoredAny with serde_json::Value admission.

The shared genuine HIA u128 helper follows the exact original integer128 path.
A leading minus is refused before consumption; overflow is reported after the
complete integer digit run; decimal and exponent suffixes remain for the
enclosing grammar. u64 and i32 retain the original integer-versus-float
diagnostics, full numeric bits, and byte-based line/column order.

## Borrowed buffer entry

The first function is f0(input:readbuf, result:mutbuf, scratch:mutbuf) -> u32.
Its SysV entry has the corresponding six pointer/length scalars. All spans must
be valid, live, caller-owned and disjoint for the complete call. Result and
scratch each require input length + 2048 bytes. The function allocates no heap.

RAX contains the function status in its low 32 bits and compiler ABI status in
its high 32 bits. The latter must be zero. Capacity refusal 100 changes neither
writable span. Parsing success returns zero; syntax/data failures return the
codes documented below.

The result span also serves as private workspace. Only the published result
length is an API value. Scratch and bytes beyond the published header/payload
may contain intermediate parser data. The caller does not treat that workspace
as additional records.

The public header is 256 bytes: 32 little-endian u64 words.

| Word | Meaning |
| --- | --- |
| 0 | ASCII WJINGD01 |
| 1 | Complete published result byte length |
| 2, 3 | Error line and byte column; zero on success |
| 4 | Error category: 1 syntax, 2 data, 3 EOF |
| 5 | Function status |
| 6, 7 | Unexpected-token kind and numeric bits or decoded string byte length |
| 8, 9 | Unexpected-token source byte interval |
| 10 | Missing/duplicate field index, or u64::MAX |
| 11 | Invalid sequence length |
| 12, 13 | Successful typed wire offset and length |
| 14 | Successful wire record count, exactly 1 |
| 15 | Invalid sequence record: 0 main, 1 provenance |
| 16–31 | Zero |

On success words 12 and 13 identify a complete WJINGE01 packet beginning at
byte 256. Word 1 is 256 plus packet length. On a parsing failure word 1 is 256,
words 12–14 are zero, and no typed packet is published.

Main missing/duplicate indices are 0–21 in declaration order. Nested indices
are 32–36 in provenance declaration order. Other diagnostic fields retain the
u64::MAX field sentinel. Unexpected-token kinds are null, boolean, u64, i64,
binary64, string, sequence and map, numbered 1 through 8.

## Compatible typed wire

The successful payload is the same private one-record input consumed by
journal_ingress_encode.hepta: ASCII WJINGE01, little-endian u64 count 1, then all
22 main fields in their original declaration order. Full-width integers are
little endian. A string is its u64 UTF-8 byte length followed by those bytes.
An option is a zero byte without payload or a one byte with its present payload.
Present provenance contains its five optional strings in declaration order.

The output includes empty strings and every Unicode scalar without
normalization. Embedded NUL, LF, CR and controls remain typed string bytes.
No status vocabulary, hash formatting, application field-length restriction or
extra record limit is added by this one-record decoder.

The implementation first parses into private scalar metadata and a decoded
string arena. It then copies both into the disjoint scratch span before
emitting declaration-order wire. This preserves arbitrary object field order
even when a large early emitted field was parsed after another field.

This component does not perform journal file I/O. The surrounding complete-file
reader applies its own 64 MiB and 100,000-record bounds before typed decoding.
The encoder independently applies its complete encoded JSONL limits.

## Diagnostic statuses

Codes 1–19 match the existing genuine WorkerState/Ack parser syntax taxonomy:
EOF list/object/string/value, expected colon, expected list/object separator,
expected identifier/value, invalid escape/number, number range, invalid Unicode,
unescaped control, invalid key, lone leading surrogate, trailing comma,
trailing characters and incomplete hex escape.

| Status | Exact original diagnostic family |
| --- | --- |
| 40 | Missing required field |
| 41 | Duplicate known field |
| 42 | Invalid sequence length for the selected complete record |
| 43 | Invalid type for MessageIngressRecord |
| 44, 45 | Invalid type/value for u64 |
| 46 | Invalid type for a string |
| 47 | Invalid type for LlmProvenanceRecord |
| 48, 49 | Invalid type/value for i32 |
| 100 | Private output/scratch capacity refusal |

u128 errors follow the original integer128 syntax/range codes rather than the
generic u64 type/value cases.

## Qualification and source binding

Run:

    python3 -B -m unittest -v hia.tests.test_worker_journal_ingress_decode

Set HIA_WORKER_JOURNAL_INGRESS_DECODE_EVIDENCE to retain a fresh run. The fixed
HIA toolchain and native compiler pins are required. Original Rust/Cargo
selection follows the existing original-oracle environment policy.

Qualification freshly rebuilds the original locked dependency graph and both
unchanged derives with Rust 1.95.0. Complete Serde package archives are checked
against Cargo.lock, and each cached source file is compared with its archive.
The exact fixture, libraries, compiler/linker bytes, commands and raw streams
are retained.

Comparisons execute actual original, Direct and Selfhost products in isolated
ordinary observation processes. They compare the complete private wire bytes
and error category, line, column, record/field identity, sequence length and
unexpected numeric bits. Cases cover all optional-presence masks, field orders,
malformed input, known/unknown strings, nested defaults, 10,000-deep arrays,
3,000-deep objects and full-width integers.

The upstream Direct foreign-span wrapper remains limited to 1 MiB. Larger cases
use the actual Selfhost entry, including six records above 1 MiB, one exact
64 MiB input, and a 64 MiB+1 input proving the typed parser has no extra journal
byte cap. The separate call rosters are retained explicitly.

The independent reader binds captured source, Core, actual sealed native
compiler invocation and output, linked instruction bytes, complete original
derive fixture and package sources, and every retained evidence payload.
Offline receipt controls execute no modified artifacts.

The initial monolithic name dispatcher exceeded the fixed native compiler's
2048 SSA-name table per function. Its failed source and observed refusal are
retained. Complete field comparisons were split into ordinary HIA helpers;
compiler limits and parser semantics were unchanged.

Finite functional comparisons do not establish universal refinement, complete
journal ownership, the historical independent loader gate, whole-worker native
execution, Rust retirement or production activation. Those broader gates remain
open.
