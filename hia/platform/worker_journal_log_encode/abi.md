# Worker log record serialization ABI

The component serializes one complete original WorkerEvent, ProgressRecord or
SubmissionRecord. It implements the to_string stage in main.rs::append_event,
append_progress and append_submission. The caller supplies the constructed
record. Time acquisition, workflow command construction and subsequent durable
append remain separate stages.

## Entry and statuses

The sole public f0 follows x86_64 SysV with six scalar arguments: input pointer
and byte length, output pointer and capacity, scratch pointer and capacity.
The low 32 return bits are the function status; high 32 bits are the foreign ABI
status and must be zero. All memory ranges must be live, caller-owned and
disjoint. Qualification uses valid backing memory even for empty ranges.

| Status | Meaning | Output | Scratch |
| --- | --- | --- | --- |
| 0 | Complete JSON emitted | Header and JSON written; suffix unchanged | First 128 bytes may change |
| 100 | Scratch shorter than 128 bytes | Unchanged | Unchanged |
| 102 | Invalid private DTO or UTF-8 | Unchanged | Unchanged |
| 103 | Encoded length overflows u64 | Unchanged | First 128 bytes may change |
| 101 | Output shorter than complete result | Unchanged | First 128 bytes may change |

This is the admission order: scratch, private record, full measurement, output
capacity, emission. No semantic byte cap is added. The stock Direct wrapper
retains its independent 1 MiB limit per declared foreign span; the Selfhost
product accepts the complete ordinary caller spans.

## Input: WJLOGR01

The packet begins with 32 little-endian u64 words, followed by the UTF-8 arena
at byte 256.

| Word | Meaning |
| --- | --- |
| 0 | Eight ASCII bytes WJLOGR01 |
| 1 | Exact total input bytes, equal to 256 + word 28 |
| 2 | 1 = WorkerEvent, 2 = ProgressRecord, 3 = SubmissionRecord |
| 3 | WorkerEvent commit_rc encoded as zero-extended u32 bits; otherwise zero |
| 4 | WorkerEvent reveal_rc encoded as zero-extended u32 bits; otherwise zero |
| 5 | SubmissionRecord nonce presence, 0 or 1; otherwise zero |
| 6 | SubmissionRecord nonce u64; zero when absent or for other kinds |
| 7–11 | Zero |
| 12, 13 | ts_unix_ms, low and high u64 halves of u128 |
| 14 | task_id, full u64 |
| 15 | Exact string mask: 15 for WorkerEvent, 7 for ProgressRecord, 63 for SubmissionRecord |
| 16–27 | Six offset/length pairs, relative to the arena |
| 28 | Arena byte length |
| 29–31 | Zero |

The two WorkerEvent return-code words must be at most U32_MAX; their low
32 bits represent the complete i32 domain in two's-complement form. They are
serialized as signed decimal values, including I32_MIN. The optional nonce
retains None versus Some(0) and every u64 value. Present nonce values do not
depend on task_id; the active append_submission caller currently supplies
Some(task_id), while the complete original derived type permits all values.

The string slots are fixed by record kind:

| Slot | WorkerEvent | ProgressRecord | SubmissionRecord |
| --- | --- | --- | --- |
| 0 | run_id | run_id | worker |
| 1 | event_type | state | commit_hash |
| 2 | status | note | result_hash |
| 3 | reason_code | Unused | salt_hex |
| 4 | Unused | Unused | commit_cmd |
| 5 | Unused | Unused | reveal_cmd |

All used strings are required. Used spans must lie within the arena and contain
strict UTF-8. Unused pairs are exactly zero. Nonempty spans must not overlap, and
their lengths must sum to the complete arena length. Physical field order is
otherwise arbitrary. Present empty strings may use any in-bounds zero-length
position. Admission completes before any scratch or output write.

## Output: WJLOGJ01

Success writes eight ASCII bytes WJLOGJ01, one little-endian u64 JSON length,
and exactly that many bytes of compact JSON. It appends no LF. Rust declaration
order is preserved separately for all three types:

- WorkerEvent: ts_unix_ms, run_id, event_type, task_id, status, reason_code,
  commit_rc, reveal_rc.
- ProgressRecord: ts_unix_ms, run_id, task_id, state, note.
- SubmissionRecord: ts_unix_ms, task_id, worker, nonce, commit_hash, result_hash,
  salt_hex, commit_cmd, reveal_cmd.

Complete u128, u64 and i32 decimal formatting is genuine HIA. Strings retain
the exact original Serde escaping: quote and backslash, short escapes for
backspace/tab/LF/form-feed/CR, lowercase Unicode escapes for remaining C0
controls, and unchanged valid non-ASCII UTF-8 and forward slash.
The optional nonce is null when absent.

The measure pass accounts for every output byte before emission. These
serializers intentionally have no journal-sized 64 MiB refusal. The original
three callers serialize before appending; SubmissionRecord uses
commit_salt::append_private_manual_submission, while the other two call the
general journal append path. Those later owners retain their independent
validation, filesystem and capacity ordering.

## Genuine code and composition

Record admission, kind dispatch, field ordering, optional nonce handling and
signed integer conversion are authored in journal_log_record_encode.hepta.
The seven explicitly named ja_* helpers are selected from the frozen genuine
AckRecord encoder for byte reads, scratch words, counting, decimal-byte copying
and JSON-string escaping. bt_u64, bt_u128, value_utf8 and value_word are also
selected explicitly. The Ack f0 entry and its record admission are not included.

The Selfhost object has no imported symbols or relocations. The native product
does not call Rust, Python, the Ack decoder or a host business proxy.
Python authoring and original Rust observers are build/qualification tools.
This ABI does not claim whole-worker activation, Rust retirement, or closure
of the independent historical held loader gate.
