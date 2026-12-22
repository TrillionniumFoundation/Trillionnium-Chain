# Worker JSON-only audit line

The active JSONL branch constructs one complete EnterpriseAuditExportRecord
JSON string, calls write_all(JSON), then calls write_all(LF) separately.
audit_jsonl_line.hepta supplies exactly the JSON string, without LF.
It does not select records, normalize typed fields, or perform file writes.

## Entry and source ownership

The published symbol is trnm_worker_audit_jsonl_line_hia_v1. Its private entry
is f0(input: readbuf, output: mutbuf, scratch: mutbuf) -> u32. All three borrowed
regions must be disjoint; input remains immutable throughout the call.

The original audit_jsonl_row.hepta remains byte-identical. The new wj_json_row
body is exactly original wj_row after two name substitutions: its own name and
the final wj_close callee. New wj_json_close emits only the closing brace;
the original closer emits brace and LF. No field, presence, integer, UTF-8,
escaping or exact-frame decision changes.

Explicit component includes reuse the original owners of field keys, slot
reads, complete string measurement, JSON escaping, integer formatting, UTF-8
validation and bounded word operations. The retained internal display path
keeps its original dependencies for independent Core admission. The public
mask rejects both prefix and raw-display flags, so this entry always emits
all 18 already-typed fields and performs no projection. The companion measure
component explicitly includes the new owned row/close functions and each
original helper owner; imports are never implicit transitive re-exports.

## WJL1 frame

All fixed header words are little-endian:

| Offset | Bytes | Value |
| --- | ---: | --- |
| 0 | 4 | ASCII WJL1 |
| 4 | 4 | Fifteen optional presence bits; higher bits zero |
| 8 | 56 | Seven u64 slots: task, delta, tier, weight, score, rank, gap |
| 64 | 44 | Eleven u32 UTF-8 payload byte lengths |
| 108 | remaining | Exact concatenation of the eleven text payloads |

Text slots are request_id, status, provider_request_id,
provenance_schema_version, provenance_fingerprint, provider, model, adapter,
agent_protocol, compliance_profile and reputation_label, in that order.
Bits 0..8 describe the nine optional texts; bits 9..14 describe the six optional
numbers. Request ID, task ID and status are required. Required empty strings
are valid.

Absent values require a zero numeric payload or zero text length and emit
explicit null. Some("") has its presence bit set and emits two quotes.
Present zero integers also retain their option presence. Task accepts every
u64. Delta, score and gap carry the low 32 two's-complement i32 bits with a
zero high word; sign-extended u64 values are invalid. Tier and rank must fit
u8; weight must fit u16. No floating point conversion occurs.

Each text must be complete valid UTF-8. A sequence split across two fields is
invalid even when concatenated bytes form a valid code point. There is no
padding or trailing data.

## Results and atomicity

Success returns the exact JSON-only byte count. The last byte is the closing
brace. All 18 keys follow the original Rust declaration order; missing options
remain explicit null. Original JSON helpers preserve non-ASCII UTF-8,
including U+2028/U+2029, and use the exact original escape spelling for controls,
quote and backslash.

| Result | Meaning |
| --- | --- |
| 0xffffffff | Invalid frame, UTF-8, presence or typed value |
| 0xfffffffe | Nonrepresentable input/result or insufficient emit output |
| 1..0xfffffffd | Complete successful JSON byte length |

The entry checks header size, magic and mask first, then input size.
An input longer than 0xfffffffd returns capacity before deeper field validation.
For representable input, complete row validation and measurement precede the
output-capacity check. Thus an invalid final field returns invalid even when
output capacity is zero. Emission starts only after the entire valid result
fits. Both refusals leave all output unchanged. Success changes exactly the
returned prefix. Input and the complete scratch span never change.

A valid record is never empty. Zero is not a successful JSON line length.
The measure companion uses identical validation but requires no output capacity
and changes no output or scratch bytes.

## Complete actual exporter domain

The original journal reader admits at most B = 67108864 raw bytes and 100000
candidate rows. These are ingress rules, not a new native line/output cap.
The original JSONL branch still handles selected records one at a time.

Request ID and status are decoded from two distinct source JSON string tokens.
Their combined UTF-8 byte length cannot exceed B. The other nine texts have
these bounds in the existing exporter normalization/projection functions:

| Optional text | Maximum bytes |
| --- | ---: |
| provider_request_id | 128 |
| provenance_schema_version | 6 |
| provenance_fingerprint | 64 |
| provider | 64 |
| model | 128 |
| adapter | 64 |
| agent_protocol | 3 |
| compliance_profile | 64 |
| reputation_label | 23 |
| Total | 544 |

The fingerprint is an existing opaque projected string; this component does
not compute or alter that mechanism. No complete original string is duplicated
into multiple output fields.

For the sum T of eleven text payload lengths:

    T <= B + 544 = 67109408
    WJL1 bytes = 108 + T <= 67109516

The 18 key names contain 280 bytes. Keys, quotes around keys, colons, commas
and braces total 353 bytes. String quote/null overhead is at most 40 and
integer/null overhead at most 66. Each input UTF-8 payload byte contributes at
most six JSON escape bytes, giving the conservative whole-row bound:

    JSON-only bytes <= 6*T + 459 <= 402656907 < 0xfffffffd

This proves every admitted original exporter row is representable. It does
not impose these smaller derived bounds on the general typed API. Broader
typed strings remain valid when input and result fit the private ABI.
In particular, a long typed provider/model must not be rejected merely
because ordinary exporter projection usually normalizes that field.

Native scratch usage is zero. Caller-owned input, measured output, guard
storage, the existing decoded journal/exports and returned String are
separate process-memory costs. Scratch is not a total-memory estimate.
The Direct wrapper and NativeModule retain their existing 1 MiB fixture
limits; large Selfhost validation uses a separate isolated utility.

## Integration and tests

The selected call replaces only the original per-row serialization expression,
after output file creation. JSON write_all and LF write_all stay separate and
in their original order. No batch pre-materialization, merged write, fallback,
selection or sorting belongs here. The seventh native index build/query/
serialization phase remains after all primary writes.

test_worker_audit_jsonl_line.py compares actual machine results with the
byte-identical active Rust struct and locked serde_json serializer. Its 647
typed rows include all 512 text-option masks with present-empty values, all
64 numeric-option masks with present-zero values, all control characters,
Unicode boundaries and numeric extremes. Both Direct and Selfhost measure
and emit must match complete original bytes, reject malformed rows before
capacity, and preserve full input/scratch/output suffixes. The original row
source and original test remain unchanged.

worker_audit_jsonl_line_large.py retains full input, original Rust output,
actual native output and subprocess observations for multiple fields above
1 MiB, six-byte control escaping, and a typed row close to the journal extent.
Both sealed library descriptors remain open throughout execution. It checks
distinct handles/entrypoints, complete loaded text and actual R-X PT_LOAD
backing, then checks atomic late-field refusal. Typed ABI success alone does
not claim whole Worker CLI or persistence equivalence.
