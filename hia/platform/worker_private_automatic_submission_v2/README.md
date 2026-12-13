# Automatic replay diagnostic v2

This candidate preserves the diagnostic produced by the **first** failing
SubmissionRecord decoder invocation inside the original complete retained-row
scan. The original automatic operation maps that failure to
"invalid submission log row"; the v1 native replay returned only status 8 and
discarded the classified decoder output.

The new pure boundary is named
`trnm_worker_automatic_replay_diagnostic_v2`. It retains the original
`WARPQ001` input representation and publishes new `WARPD002` success or
`WARDS002` diagnostic namespaces. The original v1 source, ABI, declared
dependencies, tests, and consumers remain byte-identical. No global component
manifest is changed.

## Ownership and retained data

The actual HIA scan retains the same admission order, complete row iteration,
replay checks, duplicate checks, commitment and template helpers. It replaces
only the four entry/row propagation functions and adds one diagnostic copier.
The generator independently admits the pinned original composition and checks
every other complete helper body byte-for-byte.

The v2 private decision owner is 176 bytes. Each row retains the original line,
decoder and workspace allocation lifetimes. On a decoder failure, the new
copier publishes the unchanged 256-byte `WJSUBD01` header and, for an unexpected
string, copies its already decoded bytes directly from that same decoder's
live scratch. An empty unexpected string remains present with length zero.
The decoder is not called again. No filesystem path, read, reopen, search for
another failing row, or Rust business parser is involved.

The 64-byte v2 diagnostic prefix contains:

| Byte | u64 field |
| --- | --- |
| 0 | `WARDS002` |
| 8 | Exact published bytes, 320 + decoded string bytes |
| 16 | Physical row number, starting at 1 |
| 24 | Row offset within the complete retained history |
| 32 | Row bytes, excluding LF and one preceding CR |
| 40 | Complete retained history bytes |
| 48 | Decoded unexpected string bytes, otherwise zero |
| 56 | Active declared field, or U64_MAX |

The original decoder header follows at byte 64; its field, kind, numeric bits,
token span, category, line, column and sequence length are preserved verbatim.
Only types 44–46 need the additional active-field observation from the
decoder's still-live context. The decoded string follows at byte 320.

Output capacity must be at least history bytes + 320, after original argument,
terminal-LF and whole-history UTF-8 admission. Success writes exactly 80 bytes.
A Serde failure writes only its complete diagnostic extent. All other refusals
preserve the complete output. Input, scratch, and every suffix stay unchanged.
All spans are live, disjoint caller allocations; no pointer escapes this entry.
See [the C header](worker_automatic_replay_diagnostic_v2.h).

## Genuine Rust error boundary

[serde_error.rs](serde_error.rs) accepts only the native diagnostic fields.
It receives no original record or journal. Syntax/Eof errors use fixed public
Serde diagnostic fragments. Data errors use the original public
`serde::de::Error` methods for missing fields, duplicate fields, sequence
lengths, invalid types and invalid values. A custom Visitor returns those real
errors through the normal JSON deserializer, which applies the requested
position. Binary64 payloads go through `f64::from_bits` and Serde's formatter;
decoded strings remain exact Rust strings.

The function returns a real `serde_json::Error`, including downcast identity,
category, display, debug, line, column and error source behavior. The consumer
adds the original Anyhow context. No private Error layout is accessed, and no
replacement exception is labelled as a Serde error.

Automatic journal rows have no LF, so the original Serde line is 1 and the
column lies strictly below 64 MiB. Invalid raw UTF-8 is rejected before any
row decoder call; the decoder's raw invalid-Unicode category cannot enter this
particular original domain. Position reconstruction uses constant prefix
memory and O(column) reads. Error-string allocation, diagnostic-time parity,
allocator failure, panic and unwind parity remain open.

## Reproducible pure qualification

With the repository's pinned Rust 1.95 and actual native compiler configured:

```sh
python3 -B -m unittest -v hia.tests.test_worker_private_automatic_diagnostics_v2
```

`HIA_WORKER_AUTOMATIC_DIAGNOSTIC_V2_EVIDENCE` selects a fresh output directory.
The ordinary original replay vectors and complete ordinary SubmissionRecord
parser corpus are retained. Inputs containing LF or invalid UTF-8 are passed
through the real complete history guards, without filtering. Additional cases
cover later-row diagnostics, CRLF, escaped controls, Unicode and unexpected
strings/positions exceeding 1 MiB.

The gate builds the actual selfhost object, independently reruns the held
compiler, binds the fresh public symbol, verifies every final text byte and
allocator relocation, then compares native results with the unchanged original
Rust guards and replay prefix. The real Serde factory tests, strict Clippy,
formatting, all short-output extents, frame refusals, original source refusals
and live-span canaries are required. Every command retains raw output,
exit/timeout and source before/after observations. TaskLock 109, Ack 138 and
Log 167 source manifests are checked without modification.

This gate qualifies the pure replay/error consumer. It does not execute the
ptrace-dependent tests or qualify the complete filesystem operation.

## Complete automatic owner candidate

`trnm_worker_private_automatic_submission_v2` composes the genuine replay v2
entry with the frozen complete automatic platform operation. The new image
also exports unchanged automatic v1, raw manual and typed manual entries.
All operations share exactly one process mutex, File image and statx cache.
Constructor object literals are platform ISA, separately bound to genuine
HIA admission, replay, hashing, record and clock-conversion functions.

The new `WPAUTO02` result preserves the original 320-byte layout through word
34. On the first JSON decoder failure, words 35–38 carry the owned diagnostic
address, mapped extent, published extent and `WADOWN02` tag. The same replay
invocation writes these bytes before history cleanup. Other outcomes retain
no diagnostic allocation. No reopen, second replay or host parser obtains
the error. See [the owner ABI](worker_private_automatic_submission_v2.h).

`trnm_worker_private_automatic_diagnostic_release_v2` releases this move-only
owner. It clears ownership only after successful `munmap`; an actual OS error
preserves the record. Releasing a valid empty/already-released v2 result
succeeds. Release before reusing a result and serialize access. Copied owner
records are not independent owners.

```sh
python3 -B -m unittest -v hia.tests.test_worker_private_automatic_owner_v2
```

`HIA_WORKER_AUTOMATIC_OWNER_V2_EVIDENCE` selects a fresh evidence directory.
The separate gate retains all 421 full-original ordinary cases, 42 actual I/O
faults, 13 real capacity/count cases, inode/metadata/mutex controls and ordinary
C11/C++17 consumers. Nine extra histories exercise owned first-failure bytes,
later rows, CRLF and strings/positions over 1 MiB. Its test observer validates
the actual v2 ABI, retains diagnostics, executes release, then normalizes only
version fields for the unchanged original semantic/filesystem comparator.

Lifetime clients keep diagnostics across journal overwrite and later v1/v2
calls, test move/release and idempotence, observe actual unmapping, and deny
`munmap` in an isolated child to verify preserved ownership on OS failure.
All eleven genuine HIA text bodies and exact allocator fixups are inspected.
The pure qualification remains the independent typed Serde diagnostic gate;
the owner's pure/published payload comparison proves transport identity.

Source presence does not establish a passing gate; retained native build and
qualification receipts are required. Production three-entry selection, whole
Worker, allocator/panic/unwind and latency parity remain open.
