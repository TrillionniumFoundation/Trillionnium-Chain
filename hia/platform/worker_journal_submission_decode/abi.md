# Complete SubmissionRecord decoding ABI

This component implements the complete original derived SubmissionRecord parser
at commit_salt.rs::journal_automatic_submission. The active function converts its
journal bytes with std::str::from_utf8, parses each nonempty line with
serde_json::from_str::<SubmissionRecord>, and later serializes a newly constructed
record with serde_json::to_vec. This component handles one record. The caller
continues to own line iteration, outer anyhow context, filesystem operations,
private-journal locks, replay and commitment checks, and record construction.

## Entry and admission

The sole f0 follows x86_64 SysV with six scalar arguments: input pointer and
length, output pointer and capacity, scratch pointer and capacity. Low 32 return
bits are the function status. High 32 bits are the foreign ABI status and must
be zero. All spans must be live, caller-owned and disjoint, including zero-length
spans.

Output capacity must be at least input length + 1024. Scratch capacity must be
at least input length. Capacity checks precede UTF-8 admission and parsing.

| Status | Meaning | Output and scratch |
| --- | --- | --- |
| 0 | Complete SubmissionRecord accepted | Successful wire published; workspace may change |
| 100 | Output or scratch capacity is insufficient | Both declared spans unchanged |
| 101 | Input cannot be represented as the original Rust str | Both declared spans unchanged |
| 1–19, 40–46 | Exact classified Serde parsing error | Error header published; workspace may change |

Input is always unchanged. For parsing calls, the unused output capacity and
declared scratch are workspace and may change. Bytes outside the declared
capacities remain unchanged. The stock Direct wrapper has its independent
1 MiB limit per declared foreign span. The Selfhost entry adds no semantic
input-length or unknown-value nesting cap.

UTF-8 status 101 is a private admission result, not an invented Serde diagnostic.
The original private journal performs UTF-8 conversion before from_str. Invalid
UTF-8 therefore cannot enter that parser, even inside an ignored string.
The byte-span ABI validates this original precondition before any state write.

## Successful output: WJLOGR01 kind 3

The result is the complete existing worker log serializer input packet. It has
32 little-endian u64 words followed by a UTF-8 arena at byte 256. It contains no
outer decoder wrapper.

| Word | Meaning |
| --- | --- |
| 0 | Eight ASCII bytes WJLOGR01 |
| 1 | Exact published length, equal to 256 + word 28 |
| 2 | Record kind 3, SubmissionRecord |
| 3–4 | Zero |
| 5 | Nonce presence: 0 or 1 |
| 6 | Full nonce u64 when present; zero when absent |
| 7–11 | Zero |
| 12–13 | ts_unix_ms low/high u64 halves, preserving full u128 |
| 14 | task_id, full u64 |
| 15 | Required string mask 63 |
| 16–27 | Six arena-relative offset/length pairs |
| 28 | Arena bytes |
| 29–31 | Zero |

The six string slots are worker, commit_hash, result_hash, salt_hex, commit_cmd
and reveal_cmd. They contain decoded strict UTF-8 without JSON escaping. Their
nonempty spans do not overlap and their lengths sum to the complete arena.
Physical arena order follows actual parsing and may differ from declaration
order. The complete packet is accepted directly by worker_journal_log_encode
f0 without a host-side DTO reconstruction or repacking step.

Use the f0 return value to distinguish success. On success, word 5 is nonce
presence and can be 1. It is not an error code.

## Error output: WJSUBD01

Errors publish exactly 256 bytes with these little-endian words:

| Word | Meaning |
| --- | --- |
| 0 | Eight ASCII bytes WJSUBD01 |
| 1 | 256 |
| 2–3 | Original Serde line and column |
| 4 | Category: 1 Syntax, 2 Data, 3 Eof, 4 Io |
| 5 | Error code, equal to the low 32 f0 return bits |
| 6 | Unexpected token kind |
| 7 | Unexpected numeric bits or boolean value |
| 8–9 | Source token begin/end, within the input |
| 10 | Field index 0–8, or U64_MAX when no field applies |
| 11 | Observed sequence length for a missing sequence element |
| 12–31 | Zero |

Field indices follow the declaration: ts_unix_ms, task_id, worker, nonce,
commit_hash, result_hash, salt_hex, commit_cmd, reveal_cmd.

| Code | Original classification |
| --- | --- |
| 1 | EOF while parsing a list |
| 2 | EOF while parsing an object |
| 3 | EOF while parsing a string |
| 4 | EOF while parsing a value |
| 5 | Expected colon |
| 6 | Expected comma or closing bracket |
| 7 | Expected comma or closing brace |
| 8 | Expected identifier |
| 9 | Expected value |
| 10 | Invalid escape |
| 11 | Invalid number |
| 12 | Number out of range |
| 13 | Invalid Unicode code point |
| 14 | Unescaped C0 control character |
| 15 | Key must be a string |
| 16 | Lone leading surrogate |
| 17 | Trailing comma |
| 18 | Trailing characters |
| 19 | Unexpected end of hex escape |
| 40 | Missing named field |
| 41 | Duplicate named field |
| 42 | Sequence shorter than all nine declared elements |
| 43 | Invalid type; expected struct SubmissionRecord |
| 44 | Invalid type; expected u64 |
| 45 | Invalid value; expected u64 |
| 46 | Invalid type; expected a string |

Unexpected kinds are 1 null, 2 boolean, 3 unsigned integer, 4 signed integer,
5 binary64, 6 string, 7 sequence, and 8 map. Integer and binary64 payloads retain
the original complete bit representation. Exact human-readable unexpected-token
formatting and the outer "invalid submission log row" anyhow context remain
caller concerns; this component exposes classified data and source spans.

## Original derived semantics

The full original u128 timestamp is retained, including U128_MAX and the exact
original overflow and number syntax ordering. task_id and nonce cover full u64.
All six strings are required. Map input may omit nonce, which defaults to None;
explicit null also produces None, while Some(0) remains distinct. Sequence
input requires all nine elements, including the nonce slot. Unknown fields use
the original IgnoredAny behavior, including its permissive ignored escape
behavior and deep values. No serde_json::Value depth-128 admission is substituted.

The parser preserves field-name escapes, arbitrary map order, duplicate-field
priority, missing-field declaration order, sequence length errors, trailing
input checks, strict known-string surrogate handling, and exact line/column
and numeric diagnostic classification. It reuses explicitly selected genuine
HIA grammar, IgnoredAny and number helpers plus ak_u128 and value_utf8.
The private parser context fits below 1024 bytes; decoded arena data is compacted
forward only after the successful metadata has been published.

The fixed Selfhost product contains no undefined symbol or relocation and
calls no Rust, Python or host business parser. Python generation and Rust
observers are build and qualification tools. This component does not activate
the complete worker or close historical independent held-loader gates.
