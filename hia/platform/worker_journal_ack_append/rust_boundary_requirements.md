# Ack append Rust caller boundary

This note records the remaining interface work after static packaging. It does
not change the retained original, register a completed Worker integration, or
authorize a native-error fallback through the original operation.

## Actual caller and source preservation

The active `trnm-worker-agent/src/flush_submission.rs::process_submission_record`
calls the complete `main.rs::append_ack` while its task-execution lock remains
alive. A selected native import can replace that one call without changing
`main.rs`, which remains the byte-for-byte original oracle. Ack failure must
still return before ingress update, event append and final progress append.

The new Rust wrapper must pack the original typed arguments into `WJACKR01`:
all five string spans, exact optional presence, full task ID and valid UTF-8.
The original arguments and raw Unix path remain borrowed for the synchronous
native call. The native owner replaces timestamp words in its private copy;
the wrapper must not acquire time or serialize JSON itself. No successful
partial result, reduced string limit or retry through Rust is permitted.

The static archive has eight global definitions and two external imports.
Its public operation is `trnm_worker_journal_append_ack_v1`; the other definitions
compose the admitted append/clock owners and three HIA objects. The final Worker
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
| std I/O WriteZero | Preserve `std::io::ErrorKind::WriteZero`. |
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

That information does not by itself create a public `serde_json::Error` with
the original internal error kind. Likewise, the UTF-8 scalar fields do not
directly construct `std::str::Utf8Error`, whose fields are private. A custom
native diagnostic can preserve text and structured fields, but changes Rust
`anyhow::Error::downcast_ref` behavior. Do not claim that those error types are
unchanged. Before closing full caller equivalence, either the actual caller
contract must explicitly admit a typed native error, or an independently
qualified diagnostic bridge must preserve the required original behavior.
Do not use unsafe Rust-layout fabrication or reread a changed journal to
reconstruct the earlier failure.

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

The result contains enough errno/phase information for a Rust wrapper to take
an explicit panic path after native return. That must unwind the actual live
task-lock guard and match the retained panic payload behavior and selected
panic strategy. Returning a normal business `Err` changes the original behavior.
Calling Rust `SystemTime::now` again is not a substitute: the second clock may
succeed or return a different value. Actual caught-unwind and panic-abort
observations remain required before claiming this boundary is closed. Panic
source-location equality is not established merely by reproducing errno text.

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

The static packaging result leaves `whole_worker_native`,
`production_activation` and `panic_unwind_equivalence` false. New test results
must be reported as their actual scope rather than inherited component status.
