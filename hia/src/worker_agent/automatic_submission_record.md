# Automatic private submission: complete new-record values

This genuine HIA component constructs the new-record values used by the active
`commit_salt.rs::journal_automatic_submission` operation. It binds the commitment
prepared before the clock call, consumes the already acquired full `u128`
timestamp, creates both complete workflow display strings, sets
`nonce = Some(task_id)`, serializes the complete original `SubmissionRecord`, and
performs the original late journal-capacity check. Native execution supplies all
hashing, UTF-8 admission, decimal conversion, quoting, record construction, JSON
escaping, measurement, and capacity decisions. Python is authoring and
qualification tooling only.

This is a value component. It neither opens a journal nor acquires a clock,
mutex, inode lock, salt, or file authority. The surrounding automatic operation
still needs the already qualified complete replay component and the shared
private filesystem owner. It must compute the commitment before acquiring the
timestamp, matching the original order. The timestamp and pre-clock commitment
are a private caller handoff; rehashing here detects an inconsistent handoff.
That check is not a replacement for retaining the same inode and singleton lock.

## Private six-scalar entry

The sole public `f0` uses the existing x86-64 SysV three-span ABI: read-only
request pointer and length, mutable output pointer and capacity, mutable scratch
pointer and capacity. All spans must be live, owned, and disjoint; zero-length
spans also have valid backing storage in qualification. The low 32 return bits
are the component status. The high ABI status must be zero.

The entire caller scratch span is unused and preserved. All working state,
template frames, command strings, typed records, and JSON use private owned HIA
buffers. Every normal return ends loans and drops all allocated buffers.
Allocator failure is a private refusal, not an assertion that the original Rust
allocator has the same failure behavior.

### Request: WANSUB01

The first 128 bytes hold little-endian scalars and the prepared commitment.
The three string spans follow immediately, in the order worker, result hash,
proposed salt. There are no trailing bytes.

| Byte offset | Meaning |
| --- | --- |
| 0 | Eight ASCII bytes `WANSUB01` |
| 8 | Complete `u64` task ID |
| 16, 24 | Timestamp low and high `u64` halves |
| 32 | Initial retained journal byte length, `u64` |
| 40 | Worker UTF-8 byte length |
| 48 | Result-hash UTF-8 byte length |
| 56 | Proposed-salt UTF-8 byte length |
| 64–127 | Exact 64-byte lowercase commitment prepared before the clock |
| 128 onward | Exact worker, result, and salt bytes |

Transport checks establish exact extents and the original typed `&str`
preconditions. Domain admission then preserves the original ordering: worker
byte length 1–4096, result exactly 64 ASCII hexadecimal bytes, proposed salt
exactly 64 ASCII hexadecimal bytes. Input case is retained. Worker values may
include NUL, delimiters, controls, quotes, and any valid UTF-8 within the original
byte bound. No smaller character or payload cap is added.

The saved commitment must equal the existing HIA commitment operation over
`task_id|result_hash|proposed_salt|worker`, including decimal task formatting and
the literal delimiters. The full timestamp is already supplied and is never
rounded, clamped, or narrowed by this component. Actual time acquisition and its
failure behavior belong to the shared clock owner.

### Output: WJLOGJ01

Success emits the existing serializer's exact frame: eight ASCII bytes
`WJLOGJ01`, a little-endian `u64` JSON byte length, and that many compact JSON
bytes. It emits no LF. The following filesystem append stage owns the LF and
durable write. JSON field order remains:

1. `ts_unix_ms`
2. `task_id`
3. `worker`
4. `nonce`
5. `commit_hash`
6. `result_hash`
7. `salt_hex`
8. `commit_cmd`
9. `reveal_cmd`

The complete output is privately serialized before checking
`initial_length.checked_add(json_length + 1) <= 64 MiB`. The final extra byte is
the later LF. Overflow refuses. Only after this late check does the component
check caller output capacity and copy the completed frame. Output bytes after
that exact frame are preserved. Every normal refusal preserves the complete
caller output and scratch, including a refusal after full serialization.

| Status | Meaning |
| --- | --- |
| 0 | Complete frame published |
| 1 | Invalid worker identity |
| 2 | Invalid result digest |
| 3 | Invalid proposed salt |
| 4 | Late journal capacity or representable addition refused |
| 5 | Private prepared commitment does not bind the supplied arguments |
| 100 | Private frame extent, tag, or typed UTF-8 precondition invalid |
| 102 | Caller output cannot hold the complete successful frame |
| 104 | Private allocation failed |
| 105 | Internal composed-component contract failed |

The actual automatic function admits retained journal metadata and history
before this stage. Standalone full-width initial-length controls test the late
arithmetic expression; they do not claim that a larger journal passes the
earlier original metadata or replay admission.

## Composition and finite extents

The canonical generator copies three already qualified HIA entry bodies with
only their function names changed: workflow templates, commitment hash, and
the complete log serializer. It pins each defining source and regression tests
require byte equality after reversing the alias. Their original helpers are
selected explicitly by the component manifest; no hidden import or host
business proxy supplies their behavior.

Template output allocations use the original token-size and full unsigned
decimal-size helpers. The exact commit size is `102 + 2 * task_digits +
worker_token_bytes`, including its eight-byte command length. Reveal size is
`165 + task_digits`. These identities follow the already admitted 64-byte ASCII
hex strings and the original template literals. Checked additions remain
explicit. The complete typed DTO allocation uses the actual command lengths.
The unchanged serializer measures before its private exact allocation and
emission. There is no hardcoded 64 KiB command or string workspace.

The resulting typed record is the existing `WJLOGR01` kind 3 with all reserved
words zero, full timestamp halves, task ID, nonce presence 1, nonce equal to task,
mask 63, and all six strings in a complete arena. The original serializer owns
Serde-compatible escaping and field formatting. The standalone serializer's
unbounded record contract remains unchanged; this later operation owns the
original 64 MiB journal bound.

## Actual original comparison

The default seven-method suite requires the actual fixed Rust 1.95.0 GNU
compiler and the project-locked `anyhow`, `hex`, `serde`, `serde_json`, and
`sha2` graph, including SHA-2 assembly. Missing tools are failures, never skips.
It authenticates complete defining Rust files, exact selected source fragments,
the projected lock, every cached registry archive and extracted source, compiler
identities, generated observer, and native/source intervals.

The real-clock observer inserts the exact original argument guards, complete
new-record construction and serialization, and late capacity fragment. It
retains the actual unchanged `now_ms()` body using `SystemTime::now()`. An
observational statement between serialization and the capacity check records
the exact timestamp, commitment and serialized bytes, including when capacity
refuses. Qualification supplies that observed timestamp and prepared commitment
to both native backends and compares every output byte. Real `File::metadata()`
on an ordinary private fixture supplies the original metadata length; a fake
metadata object does not stand in for it.

Arbitrary `u128` timestamps cannot all be acquired from an ordinary contemporary
clock. A separately labeled value mode changes only the record field's
`now_ms()` expression to the supplied timestamp; it retains the complete
original DTO and serialization. It covers the full value domain but is not
claimed as unchanged clock acquisition. Neither mode qualifies clock failure,
the complete original function, surrounding replay, append, fsync, named-inode
recheck, directory durability, panic/unwind, or whole Worker activation.

The suite executes both genuine native backends across full integer decimal
boundaries, every ASCII worker byte, UTF-8 widths, maximum admitted worker
lengths, case-preserving hashes/salts, NUL/quote/control escaping, exact late
journal limits, malformed private frames, stale commitments, output-capacity
refusals and suffix preservation. Actual owned Selfhost allocations exercise
64 MiB and larger invalid argument spans and a 64 MiB output suffix; the common
Direct fixture's independent 1 MiB span limit is unchanged. These large
observations use the same fixed 60-second case limit and are compared to the
actual original value mode.

Run from the repository root after its mandatory preflight:

```sh
python3 -B -m hia.tools.generate_worker_automatic_submission_record --check
python3 -B -m unittest -v hia.tests.test_worker_automatic_submission_record
```

`HIA_WORKER_AUTOMATIC_RECORD_EVIDENCE` selects a fresh retained evidence
directory. The pinned HIA toolchain and native compiler variables and real
Rust 1.95.0 binaries on `PATH` remain mandatory. No runtime compiler or loaded
business oracle is part of the native product. All whole-chain gates stay open.
