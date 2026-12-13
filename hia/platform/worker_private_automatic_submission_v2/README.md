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

This first increment is a pure replay/error consumer. The complete
`trnm_worker_private_automatic_submission_v2` OS owner, its separately owned
diagnostic mmap/release API, the production three-entry selection, and the
whole Worker gates remain separate work. No ptrace-dependent test is executed
by this gate; previously rejected inode-observation gates remain open. The
unchanged original full-capacity suites are retained and are not replaced by
these new ordinary diagnostic observations.
