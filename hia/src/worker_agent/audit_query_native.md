# Complete ordinary audit query JSON formatting

The four entries format the existing ordinary Worker's query result. They
preserve the original 18-field export record, the three fields added by
`QueryAuditRecord::from`, and the exact pretty JSON of `QueryAuditOutput`.
They make no selection, lookup, index, provenance, or fingerprint decisions.

The consumer assembles native fragments into a complete `String` before its
existing single `println!`. No fragment includes that final stdout newline.
A failed fragment stops construction before publication; there is no Rust
formatting fallback.

## Entries and shared ABI

| Source | Published symbol | Result |
| --- | --- | --- |
| `audit_query_row_measure.hepta` | `trnm_worker_audit_query_row_measure_hia_v1` | Exact nested record length |
| `audit_query_row.hepta` | `trnm_worker_audit_query_row_hia_v1` | Complete nested record bytes |
| `audit_query_layout_measure.hepta` | `trnm_worker_audit_query_layout_measure_hia_v1` | Exact layout fragment length |
| `audit_query_layout.hepta` | `trnm_worker_audit_query_layout_hia_v1` | Complete layout fragment bytes |

Each component exposes private `f0(readbuf, mutbuf, mutbuf) -> u32`.
The published ABI supplies input pointer/length, output pointer/length, and
scratch pointer/length. All live spans are caller-owned and disjoint.
There is no allocation, callback, external state, or scratch use.

Success is a length in `1..=0xfffffffd`. `0xffffffff` means invalid input;
`0xfffffffe` means an unrepresentable input/result or insufficient emit
capacity. Zero is never success. Measure ignores output capacity and changes
no input, output, or scratch byte. Emit changes exactly the returned prefix.
Every refusal preserves the complete output. Input, scratch, and the unused
output suffix always remain unchanged.

## Complete WJL1 row

The row entries reuse the complete JSONL transport without a fixture mode:

- Magic `WJL1` at offset 0; little-endian 15-bit presence mask at offset 4.
- Seven little-endian `u64` slots at offset 8: task ID, delta, tier, weight,
  score, rank, gap. Signed `i32` values use zero-extended low 32 bits.
- Eleven little-endian `u32` lengths at offset 64: request ID, status,
  provider request ID, schema, fingerprint, provider, model, adapter, protocol,
  compliance profile, reputation label. Their complete UTF-8 payloads follow
  the 108-byte header in that order.
- Bits 0..8 describe the nine optional strings; bits 9..14 describe the six
  optional numbers. Absent fields require zero slots/lengths. Required
  request/status strings may be empty; Some("") differs from None.

The complete original `u64/i32/u8/u16` domains are accepted. Text is opaque
complete UTF-8: no trimming, normalization, case conversion, or exporter
length restriction is added. UTF-8 sequences cannot cross field boundaries.
The frame must end exactly after the final payload.

The object starts with four spaces and `{`; fields have six spaces. It emits
the original 18 fields in declaration order, then `proof_type: null`,
`settlement_status` equal to the complete status string, and
`timestamp_unix_ms: null`. The closing brace has four spaces. There is no
external record comma or terminal newline.

The original `From` always supplies these two null decorators. The entries
do not claim to serialize separately constructed arbitrary records with
custom proof types or timestamps.

## Full-width WQF1 layout

The 22-byte header contains magic `WQF1`, one-byte kind and presence,
little-endian `arg0: u64` at offset 6 and `arg1: u64` at offset 14.
An optional UTF-8 payload follows offset 22. Unused arguments and flags
must be zero; unexpected payload is invalid.

| Kind | Meaning | Arguments |
| --- | --- | --- |
| 0 | Begin object and hit array | None |
| 1 | One hit ordinal | arg0 position; arg1 full unsigned value |
| 2 | Close hits and open records | arg0 hit count |
| 3 | Separate records | arg0 record position |
| 4 | Close records and object | arg0 record count; presence supplies optional opaque fingerprint |

Position zero selects a first-element token; any other full-width position
selects a later-element token. Counts only choose empty/nonempty indentation.
The native layer does not require hit and record counts to agree, sort or
deduplicate hits, enforce coverage, or reinterpret the fingerprint.
None omits that field; Some("") emits an empty JSON string.

Begin emits `{\n  "hit_indexes": [`. Ordinal emits `\n    ` or `,\n    `,
then exact unsigned decimal. RecordsOpen emits optional `\n  `, then
`],\n  "records": [`. RecordSeparator emits `\n` or `,\n`.
Finish emits optional nonempty indentation, `]`, the optional pretty
fingerprint field, and `\n}`.

Empty RecordsOpen branches directly to its records literal. The unchanged
`wa_word` helper requires a positive write width and is never called with
zero width by this component.

## Validation and representability

Header length, magic, tags, and unused-argument shape are checked first.
A correctly shaped input exceeding `0xfffffffd` bytes returns CAPACITY.
Complete field types, presence, UTF-8, and exact extent are then validated.
A dry native formatting pass computes the entire length in `u64`.
Only a representable complete length can succeed. Emit additionally requires
the complete output capacity before writing anything.

All intermediates are bounded by the representable frame size, small fixed
keys, and at most six JSON escape bytes per input byte. The row's status is
emitted twice, still far below `u64` overflow. Limits are per native fragment.
The host accumulator uses checked `usize` lengths with no aggregate `u32`
limit or row-count limit.

The real query parser limits each artifact line to 1 MiB. Such ordinary rows
remain representable even when escaped status is duplicated. This is a
compatibility proof, not a typed API cap. The Direct test wrapper's existing
1 MiB fixture bound is unchanged; large Selfhost ABI calls use an independent
caller.

## Unchanged helpers and original oracle

Row validation is the complete JSONL entry with only its formatting call
target changed. The new `wqf_query_row` calls unchanged `wqp_row` and then
unchanged `wqp_decorate`. Exact function selections in `components.json` reuse
the existing pretty keys, status decorations, UTF-8 validation, JSON escapes,
integer conversion, scalar reading, and byte-word writing.

The old task-query component, its frame restrictions, old sources, and old
tests remain unchanged. Production uses the new fragment entries.

`test_worker_audit_query_native.py` extracts actual ordinary
`EnterpriseAuditExportRecord`, `QueryAuditRecord`, its `From`, and
`QueryAuditOutput` as exact source bytes. It compiles those declarations
against the workspace's exact locked Serde graph using Rust 1.95.
Changed declarations, flatten/optional-field rules, status copying, or fixed
decorators are rejected before oracle compilation. Oracle output is raw
length-framed bytes; comparisons preserve whitespace, Unicode, escapes,
field order, and absence of a terminal newline.

The four new tests cover both actual native backends: complete rows, all
layout variants and complete assembled original output, complete validation
and capacity atomicity, and source/oracle guards. The row corpus retains
every old JSONL vector and adds all ASCII/control bytes, empty values,
Unicode, and 4097-byte generic text in each text slot. Layout vectors cover
full `u64` positions, values, and counts; None and empty/opaque fingerprints;
and empty, duplicated, unsorted, mismatched, and 129-record complete results.
Malformed/short buffers, late invalid UTF-8, absent nonzero fields, numeric
width overflow, split codepoints, and trailing bytes must preserve every
mutable span. An empty output does not bypass full validation.

## Recorded native qualification

External r2 passed all four tests with 6,796 complete native returns across
Direct and Selfhost. Each backend executed 1,074 row emit, 1,074 row measure,
625 layout emit, and 625 layout measure calls. All eight executed shared
libraries were byte-identical to separately emitted artifacts. Original
types, locked dependencies, and captured helper sources stayed unchanged.

The real first failure is retained. Individual calls of the same original
objects isolated exactly RecordsOpen(0): Selfhost exited on SIGILL and Direct
on SIGABRT; the other 256 observations passed. The new caller had supplied
zero width to unchanged wa_word, whose emit loop requires positive width.
The correction branches around that absent prefix. No old helper or test
body changed. Both backends then passed the complete suite, including empty
complete query output.

These records establish kernel and original Serde equivalence. Typed Rust
ABI, ordinary Worker linking, strict source recovery, publication, and full
CLI qualification have separate evidence.
