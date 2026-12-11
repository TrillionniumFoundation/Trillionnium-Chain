# Complete typed ingress journal encoding

`journal_ingress_encode.hepta` implements the current concrete use of
`worker_journal::encode::<MessageIngressRecord>` in genuine HIA. It consumes
already typed records and emits the exact compact Serde JSON representation,
followed by one LF per record. It preserves all 22 fields, all five nested
provenance options, full `u128` timestamps, the `u64` task identity, and the
complete signed `i32` reputation range.

This is the encoding stage before `worker_journal::replace` acquires a snapshot
lock. Filesystem operations, snapshot digest comparison, journal decoding and
production dispatch are separate owners. The new private typed ABI does not
change a persisted schema or signed domain, and has no runtime Rust fallback
or host serializer.

## Private input format

ASCII `WJINGE01` is followed by a little-endian `u64` record count and exactly
that many records, with no trailing bytes. The record fields are ordered below.

| Field | Wire type |
| --- | --- |
| `request_id` | String |
| `task_id` | `u64` |
| `channel` | String |
| `user_id` | String |
| `session_id` | String |
| `text` | String |
| `idempotency_key` | String |
| `status` | String |
| `created_at_unix_ms` | `u128` |
| `assigned_worker` | Optional string |
| `assigned_at_unix_ms` | Optional `u128` |
| `model_output` | Optional string |
| `provider_request_id` | Optional string |
| `provenance_schema_version` | Optional string |
| `llm_provenance` | Optional provenance record |
| `result_hash` | Optional string |
| `verifier_status` | Optional string |
| `resolution_code` | Optional string |
| `commit_tx_hash` | Optional string |
| `reveal_tx_hash` | Optional string |
| `adapter_error` | Optional string |
| `reputation_delta` | Optional `i32` |

Integers use little-endian bytes at their full width. A string is a `u64` byte
count followed by exactly that many UTF-8 bytes. Embedded NUL, LF, CR and all
other Unicode scalar values are permitted. An option uses a zero byte for
absence with no payload, or a one byte followed by the present value. Other
tags are malformed private input.

Present provenance contains five optional strings in order: `provider`,
`model`, `adapter`, `agent_protocol`, `compliance_profile`. A present record
whose fields are all absent is distinct from an absent provenance record.
No strings are normalized, statuses restricted, metadata discarded, timestamps
narrowed, or application-specific field length caps introduced. Changed
original declarations require a fresh source review and transport revision.

## Borrowed ABI and output

The first function is exactly
`f0(input:readbuf, output:mutbuf, scratch:mutbuf) -> u32`, matching the stock
Selfhost borrowed interface. Callers own three disjoint live spans. The input
fits the supported native span range, at most `i64::MAX` bytes. Scratch requires
128 bytes; its suffix never changes. Control words occupy offsets 0 through 31,
and temporary decimal digits begin at offset 64.

Success returns the exact emitted byte length, from zero through 67,108,864.
Zero records emit zero bytes. Each record is one compact JSON object followed
by LF. All fields are emitted, including absent options as explicit JSON nulls,
in original declaration order. The caller's output suffix remains unchanged.

The encoder validates and measures before emitting. Malformed private input,
record/byte limits and short output refuse before changing output. Scratch may
change during a refused measurement; a short scratch span is refused before
any scratch write.

| Return value | Meaning |
| --- | --- |
| `0xffffffff` | Malformed private typed input, including invalid UTF-8 |
| `0xfffffffe` | Output cannot hold the complete admitted encoding |
| `0xfffffffd` | More than 100,000 records |
| `0xfffffffc` | Complete JSONL output would exceed 64 MiB |
| `0xfffffffb` | Scratch is smaller than 128 bytes |

Transport/buffer refusals belong to the private ABI. Record and byte capacity
outcomes correspond to the unchanged original `encode` errors. The record cap
is checked before records are decoded. The byte cap includes all quoting,
field names, separators, escape bytes and final LFs, accumulated across records.
A later malformed private field cannot clear an earlier capacity failure.

## Genuine HIA composition

HIA checks the header, advances bounded cursors, traverses every field, validates
UTF-8, processes options, measures output, checks capacity and emits bytes. It
imports only existing HIA helpers `bt_u64`, `bt_u128`, `value_utf8` and
`value_word`. No host parser, serializer or reference result participates.

The HIA `u128` formatter divides the two-word value using bounded base-2^32
steps without losing bits or requiring host big integers. Signed `i32` includes
-2,147,483,648. Escaping matches compact `serde_json`: quote and backslash are
escaped; backspace, tab, LF, form feed and CR use short escapes; other C0 bytes
use lowercase hexadecimal Unicode escapes. Slash and valid non-ASCII UTF-8
remain unchanged. Embedded string LFs are escaped, leaving one physical LF per
JSONL record.

## Qualification and source binding

[The test module](../../tests/test_worker_journal_ingress_encode.py) extracts
the complete original record declarations, both constants and the generic
`encode` body without rewriting them. Its inert Rust observer decodes only the
private typed transport, then invokes that exact encoder. Evidence retains
Rust 1.95.0, exact Cargo lock projection and dependency features, tool identities,
source hashes, build commands, observer input/output and native product receipts.

Ordinary comparisons check every byte through Direct and Selfhost machine code:
all fields, present/absent options, mixed provenance, empty strings, integer
boundaries, Unicode/control escaping, multiple records, short output and private
wire admission. Large tests call actual Selfhost once using live owned buffers:
100,000 and 100,001 records; exactly 64 MiB and one byte over; and the same byte
boundary accumulated over two records. Original/native outputs are retained.
The ordinary runner limits and 60-second native CPU budget remain unchanged.

Set `TRNM_JOURNAL_INGRESS_ENCODE_EVIDENCE` to an absent directory to retain the
observations. Earlier sparse-checkout setup and stock borrowed-entry ordering
failures remain separate failed attempts. Status belongs to the actual run
receipt; this document does not declare an unexecuted candidate passing.

Finite comparisons do not prove universal machine refinement, allocator-failure
equivalence, durable replacement, whole-journal ownership or retirement of the
original Worker package. Those broader gates remain open.
