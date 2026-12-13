# Ack append Rust caller boundary

This note records the candidate typed interface, its required original
observations, and the remaining equivalence limits. It does not register a
completed Worker integration or authorize an original-operation fallback.

## Actual caller and source preservation

The active `trnm-worker-agent/src/flush_submission.rs::process_submission_record`
calls the complete `main.rs::append_ack` while its task-execution lock remains
alive. A selected native import can replace that one call without changing
`main.rs`, which remains the byte-for-byte original oracle. Ack failure must
still return before ingress update, event append and final progress append.

The new Rust wrapper places only 18 words of `WJAFB01` metadata on its stack:
the full task ID and five present/pointer/length triples. Optional presence is
independent of an empty value. All typed strings and the raw Unix path remain
borrowed through one synchronous native call. The native borrowed entry obtains
the real clock before summing string lengths or allocating and copying its
private `WJACKR01` packet. Thus the Rust wrapper performs no pre-clock DTO
allocation. It neither acquires time nor serializes JSON. No successful partial
result, reduced string limit or retry through Rust is permitted.

The static archive has nine global definitions and two external imports.
Its public operations are `trnm_worker_journal_append_ack_v1` and
`trnm_worker_journal_append_ack_borrowed_v1`; the other definitions compose the
admitted append/clock owners and three HIA objects. The final Worker
link must apply the retained reader section assertions, as dependency build
script linker arguments do not automatically reach a consuming executable.
The archive and script must be checked against their actual source manifest.

The ordinary append reader has one embedded statx cache in this product. Future
Ack/event/progress composition must share the ordinary append object rather than
silently duplicate its mutable image. This product does not contain the private
manual/automatic submission mutex and must not be used to split that separate
three-entry owner into independent process-local instances.

## What the current 160-byte result already preserves

The result contains the outer phase, full encoded length, encoder status,
complete 64-byte clock result and complete 64-byte append diagnostic.

| Native result | Required Rust behavior |
| --- | --- |
| Success | Return `Ok(())` after the complete append, sync and cleanup. |
| std I/O errno | Construct `std::io::Error::from_raw_os_error` with the exact errno. |
| std I/O WriteZero | Obtain std's exact WriteZero constant through a fixed empty-memory writer. |
| rustix errno | Preserve the original `rustix::io::Errno` category and number. |
| Journal semantic reason | Keep the exact original reason string and context. |
| JSON syntax/EOF | Keep the complete reason, line, column, category and proposed/history phase. |
| Reader UTF-8 | Keep `valid_up_to` and `error_len`, including incomplete sequences. |
| Initial private ABI refusal | Fail the wrapper invariant; do not retry or publish success. |
| Allocation or private composition refusal | Preserve the explicit native failure; do not label it original Rust allocation-panic equivalence. |

The append JSON diagnostic has one of the fixed 23 Value-parser reason codes.
Together with line, column and history phase, this is sufficient to render the
original diagnostic text. The code-to-string mapping exists in the retained
`worker_journal_append/rust_reference.rs::json_reason`; a caller implementation
must verify this mapping against the real original errors, including the
`invalid worker journal record` context for invalid history.

Those fields do not directly construct Serde's private error representation.
The candidate `native_ack_json_error.rs` instead parses fixed negative diagnostic
fragments through the pinned Serde public API. Synthetic newlines/spaces place
the genuine error at its reported location; no original field or journal bytes
enter that parser. A virtual `Read` supplies this prefix with constant storage,
but consumes time linear in the diagnostic position. Serde still allocates its
ordinary error and bounded fragment storage. This cost is explicit and does
not establish allocation or diagnostic-time equivalence.

The generic diagnostic factory exercises all 23 reasons. The Ack entry admits
only the 19 reasons reachable from prevalidated UTF-8 history parsed as
`serde_json::Value`: it refuses numeric map-key reasons 10/17, invalid raw UTF-8
reason 14 and serializer-only non-finite map-key reason 18. It requires history
phase, line one, and a positive column strictly below the unchanged 64 MiB file
cap. It also checks the real error's category, line, column and message before
returning it with the original `invalid worker journal record` context.

The UTF-8 bridge similarly creates a diagnostic-only witness to obtain an
actual `std::str::Utf8Error` through `std::str::from_utf8`. This preserves
`valid_up_to`, `error_len` and downcast type without replaying the file read.
Its witness allocation is bounded by the retained reader limit; resource
equivalence is not claimed. Neither bridge uses unsafe Rust-layout fabrication
or reopens a potentially changed journal.

This append diagnostic is less restrictive than the separate typed Ack reader:
the latter records an arbitrary unexpected string's length and raw offsets,
but destroys raw ownership on failure. Its existing 320-byte DTO cannot render
that arbitrary original string afterward. A future Ack lookup adapter would
need a separately owned diagnostic/token result to close that text boundary.

## Clock failure and Rust unwinding

The retained `main.rs::now_ms` uses `SystemTime::now`, then maps a pre-epoch
`duration_since` failure to zero. The native HIA converter already has the same
pre-epoch zero behavior. Do not mistake that normal result for OS clock failure.

On the pinned Rust 1.95 Linux target, `Timespec::now` in
`library/std/src/sys/pal/unix/time.rs` calls the clock and invokes `unwrap` on
the converted I/O result. OS clock failure therefore panics. The current native
clock instead returns `(6 << 32) | errno` in outer phase 1 before record/output
allocation or filesystem effects. The complete original suite deliberately
records these as different outcomes; static linking does not close that gap.

The Rust adapter uses the errno/phase fields to panic only after the native
frame returned, so Rust unwinding never crosses assembly. OS clock failures
unwrap an actual `std::io::Error::from_raw_os_error`; invalid nanoseconds carry
the pinned Rust 1.95 private constant's exact String panic payload. The tests
must compare those payloads to the real original, preserve the one-clock-call
count, and verify the original live task-lock guard releases even while another
descriptor for the same open file description remains held. Calling Rust
`SystemTime::now` again is not a substitute. The retained ordinary build uses
unwinding; other panic strategies and panic source-location equality remain
separate obligations.

The private native adapter also reports allocation errors instead of preserving
Rust allocation abort/panic behavior. Static consumer qualification makes no
claim about that remaining resource-failure boundary.

## Required consumer acceptance after integration

Run the unchanged seven-method complete Ack original suite on the exact
integrated source, the ordinary static consumers, and the original full Worker
tests under default and explicitly selected native profiles. Add actual
`process_submission_record` calls to verify the native path, because existing
tests that directly call `crate::append_ack` still exercise the retained oracle.
Check success and error effect ordering, all option states and full scalar
domains, late byte/record capacities, malformed history, lock release, raw Unix
paths and the outer task-lock lifetime. Preserve existing semantic deadlines.

`rust_qualify.py` compiles the complete original and retains its unchanged
classifier, including real Serde and UTF-8 downcasts. It compares the typed
bridge on all 117 ordinary requests, all original filesystem cases, the full
64 MiB boundaries and three clock-error/recovery pairs. Its separate Rust tests
exercise original error chains and held-guard unwind behavior. The actual
static native text is read back from the linked Rust executable as well.

The static packaging result leaves `whole_worker_native`,
`production_activation` and `panic_unwind_equivalence` false. The typed bridge
separately records its actual diagnostic and clock observations; its results
keep allocation-failure and panic source-location equivalence false. New test
results must be reported as their actual scope, not inherited component status.
