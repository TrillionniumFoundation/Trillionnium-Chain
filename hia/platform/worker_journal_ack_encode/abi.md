# AckRecord serialization ABI

This component implements the exact serialization operation in
trillionnium/crates/trnm-worker-agent/src/main.rs::append_ack:
serde_json::to_string(&rec), for the complete derived AckRecord.
The caller supplies the already constructed record. Clock acquisition and
append_json_line remain separate operations. The result has no terminal LF.

## Entry and spans

The sole public symbol is f0. On x86_64 SysV, its six scalar arguments are input
pointer and length, output pointer and capacity, and scratch pointer and capacity.
The return value has the function status in its low 32 bits and the foreign ABI
status in its high 32 bits. Ordinary callers require the latter to be zero.

All three ranges must be valid live caller-owned memory and disjoint. Empty
ranges still use valid live backing memory in qualification. This component does
not provide an independent untrusted dynamic-loader acceptance gate.

Scratch capacity must be at least 128 bytes. Only the first 128 bytes can change.
There is no semantic input or output byte ceiling. The Selfhost product takes
the complete caller spans. The stock Direct wrapper retains its independent
1 MiB limit on each declared foreign span; it is not used for larger fixtures.

## Input: WJACKR01

Input is the exact successful private packet published by
worker_journal_ack_decode. It consists of a 256-byte header of 32 little-endian
u64 words and an arena of decoded UTF-8 strings.

| Word | Meaning |
| --- | --- |
| 0 | Eight ASCII bytes WJACKR01 |
| 1 | Exact input length, equal to 256 + word 26 |
| 2–9 | Zero; successful parse has no error attributes |
| 10 | U64_MAX |
| 11 | Zero |
| 12, 13 | ts_unix_ms, low and high halves of u128 |
| 14 | task_id, complete u64 |
| 15 | Presence mask, less than 32; status bit 0 must be set |
| 16, 17 | status arena offset and byte length |
| 18, 19 | commit_tx_hash offset and byte length |
| 20, 21 | reveal_tx_hash offset and byte length |
| 22, 23 | reason_code offset and byte length |
| 24, 25 | run_id offset and byte length |
| 26 | Arena byte length |
| 27–31 | Zero |

A missing option has its presence bit clear and both span words zero. Present
spans must be within the arena and contain strict UTF-8. Nonempty spans cannot
overlap, and the sum of their lengths must equal the arena length. Thus no bytes
are unowned, but the five strings may appear in any physical arena order.
Present empty strings can point to any in-bounds zero-length position.
Admission is performed before scratch or output changes.

## Output: WJACKJ01

Success publishes eight bytes WJACKJ01, the exact JSON byte length as one
little-endian u64, and that many bytes of compact JSON. The encoded fields retain
their Rust declaration order: ts_unix_ms, task_id, status, commit_tx_hash,
reveal_tx_hash, reason_code, run_id. Every optional field is emitted, with null
for None. Some("") remains an empty JSON string.

The numeric formatter retains the complete unsigned 128-bit timestamp and
unsigned 64-bit task ID. Quote and backslash are escaped. Backspace, tab, LF,
form feed and CR use their short JSON escapes; other C0 controls use lowercase
four-digit Unicode escapes. Forward slash, valid non-ASCII UTF-8, DEL and Unicode
line separators retain the exact Serde serialization behavior.

The encoder measures the full output before emitting it. It appends no LF and
does not impose the journal's 64 MiB limit. In the original append_ack,
serialization precedes append_json_line; premature refusal here would change
the order of the later Value, filesystem, history and journal-capacity checks.

## Status and preservation

| Low status | Meaning | Output | Scratch |
| --- | --- | --- | --- |
| 0 | Complete JSON emitted | Header and JSON written; suffix unchanged | First 128 bytes may change |
| 100 | Scratch shorter than 128 bytes | Entire range unchanged | Entire range unchanged |
| 102 | Invalid private record or invalid UTF-8 | Entire range unchanged | Entire range unchanged |
| 103 | Measured encoded length overflows u64 | Entire range unchanged | First 128 bytes may change |
| 101 | Output shorter than the full encoded result | Entire range unchanged | First 128 bytes may change |

Scratch admission precedes private-record validation, which precedes output
capacity refusal. Qualification covers these precedence cases with ordinary
live buffers. The overflow guard is retained; impossible huge allocations are
not simulated with invalid spans.

## Product boundary

The business implementation is genuine HIA: record admission, UTF-8 validation,
integer formatting, JSON escaping, measurement and emission. Its Selfhost object
contains one exported f0 wrapper, no imported symbols and no relocations.
Python authoring and the Rust oracle are qualification tools only. Neither is
called by the native product. This component alone does not retire Rust,
activate a whole worker, replace time acquisition or perform durable I/O.
