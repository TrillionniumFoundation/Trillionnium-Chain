# Live manual Pending error factories

This prerequisite creates genuine owned Rust errors from the sealed raw and typed
manual continuations. Its public inputs borrow the actual Pending or its actual
poisoned Rust owner. They do not accept copied result frames, caller paths,
descriptors, error strings, or synthetic native statuses.

The native producer is the separately versioned
[manual continuation v4](../worker_private_manual_continuation_v4/README.md).
Original business declarations, Cargo inputs, old native entries, and ordinary
Worker dispatch retain their separate source domains.

## Normal failure admission

    map_pending_failure(&BorrowedPendingFailure)
        -> Result<anyhow::Error, RefusedPending>

Raw loans require no typed stage. Typed loans require stage 6, the original
nested raw call. RequestError admits only original line admission or parent
creation. FailureHeld retains the same Rust guard, native context, and optional
File during error construction.

| Original failure | Raw stage | Genuine representation |
| --- | --- | --- |
| Line contains LF or CR | 1 | Anyhow with the original static string |
| Private journal policy | 7 | Anyhow with the original static string |
| Journal capacity | 8 | Anyhow with the original static string |
| Missing final LF | 11 | Anyhow with the original static string |
| Named journal replaced | 17 | Anyhow with the original static string |
| Parent mkdir, metadata, seeks, reads, writes, sync, named metadata, parent open/sync | 2, 6, 9, 10, 12–16, 18, 19 | Actual std::io::Error inside Anyhow |
| Original rustix open or flock | 4, 5 | Actual rustix::io::Errno inside Anyhow |

Every literal is bound to both its native detail and original raw stage.
Unknown details and stages are refused. Standard and rustix errno values remain
different concrete types. WriteZero, UnexpectedEof, and NUL representations use
real public standard-library operations and are restricted to their original
write, read, and path stages. The fixed impossible NUL path fails conversion
before a filesystem operation. The factory does not read the caller's journal
or add a new Anyhow context.

Manual length overflow has no admitted safe-string execution here. Typed
template, record, encoding, and allocation failures are not reclassified as
raw errors. Native Domain/7 is refused: actual Rust poisoning cannot be inferred
from a copied native category.

## Actual poisoned-owner loan

    map_poisoned_owner(&BorrowedPoisonedOwner)
        -> Result<anyhow::Error, RefusedPending>

This distinct loan retains the actual PoisonError<MutexGuard> in the Pending.
It requires raw lock stage 3, the authentic role and typed stage, an actual
Held lock observation, and the owner's poisoned state. It constructs the exact
original Anyhow static string while the genuine guard remains held.

Neither factory releases resources, samples a clock, retries an operation, or
changes poison state. Returned errors own their values. The producer owns the
two-stage cleanup: native resources, the real Rust guard, then typed outer
mappings. This factory does not approximate that order after return.

## Actual qualification

Run with the real producer source in the same genuine checkout and the pinned
toolchain, compiler, and isolated Cargo cache:

    python3 -B -m hia.platform.worker_private_manual_pending_error_bridge.qualify \
      --output /absolute/own-output --target-dir /absolute/own-target

The gate captures and compiles unchanged raw, typed, and automatic original
declarations. It calls the raw and typed originals directly. It requires the
original locked registry graph and crate bytes, exact source identities before
and after execution, an unselected build with no native dependency, and an
explicitly selected real Rust test image. It verifies all 11 complete HIA text
bodies, one native File image/context/cache, and final Rust runtime imports.

The required roster is seven new Rust tests plus eight unchanged safe-owner
tests. The assertions separately account for:

- 32 complete raw/typed original error pairs over 16 ordinary filesystem cases.
- 22 original literal-error pairs, including line/parent, private policy/capacity,
  and capacity/tail-check precedence.
- Four absent-path histories that retain actual resources while mapping, drop
  once, preserve the owned error, and reuse the same owner.
- Two original poisoned-owner error pairs in a fresh process. Both owners are
  poisoned by natural Rust guard unwinding in an explicit primitive fixture.
  This is not an original clock-error history or allocator-event counter.
- 323 copied status/stage refusals, three separate genuine standard-constructor
  controls, and five actual nonfailure phases that expose no failure loan.
- Ten real Rust compile refusals across both sealed loan types: premature owner
  drop, Send, Sync, cloning, and private-field construction.
- Strict Clippy and formatting of the selected actual composition.

Observations include full Display/Debug variants, every error-chain layer's
Debug/Display/source and concrete downcasts, root cause, owned downcasts after
actual release, and filesystem bytes or complete hashes. The poisoned-owner
test captures its child executable identity and complete stdout/stderr. That
child does not poison the main test process.

The unittest retains evidence on success and failure. Actual command streams,
original source copies, selected/unselected binaries, native build inputs,
observations, and failed attempts remain available. Completion is determined
by the actual retained gate result; this document is not a completion receipt.

## Remaining boundaries

This gate does not execute native zero-write or EOF syscall branches, manual
length overflow, or named-inode replacement failure. Their constructor or
literal bindings are not counted as executed whole-operation pairs. Original
clock histories and poison-error allocator counts belong to the producer's
separate real observations, not this primitive test.

Arbitrary allocation failure, timing beyond the qualified live guard scope,
exact backtrace/source locations, every cleanup failure, and full clock/panic
equivalence remain independent obligations. The frozen automatic poison-error
allocation mismatch and old v1/v2 entries bypassing the new Rust custodian
remain open. Ordinary Worker private selection, static consumer activation,
and retirement of original paths are not enabled by this package.
