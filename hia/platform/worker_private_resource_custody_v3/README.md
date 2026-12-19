# Private resource custody v3 prerequisite

This package adds a real owned File/context continuation across a Rust clock
call. It is an unselected prerequisite. It does not replay history, construct
or append a submission, perform durable commit, or replace a frozen v1/v2 entry.

## Ownership and ordering

The unchanged original automatic function acquires `LOCAL_OWNER`, opens and
flocks its File, reads history, and computes `commit_hash` before the first
record field calls `now_ms`. Its panic hook runs with that File and guard still
held. Unwinding drops the File before the real Rust guard poisons and releases
the mutex. The original typed-manual function samples the clock before it
enters the raw manual owner, so its clock panic cannot poison that owner.

The [Rust facade](rust_boundary.rs) uses one private static custodian for its
raw, typed-clock, and automatic-clock resource roles. Its real `MutexGuard`
exists before the [native resource adapter](adapter_linux_x64.S) acquires the
existing native singleton and a File. The adapter uses the unchanged qualified
File close/metadata helpers and leaves the File, flock, and native context live
in an owned mapping. No completed native call is reclassified as pending.

The automatic-clock role invokes its caller's original Rust clock once while
those resources remain held. The typed-clock role invokes it before acquiring
resources. The facade never calls a frozen native submission entry while
holding its native context. A clock panic remains entirely within Rust.

The continuation is neither Clone nor Send nor Sync. Its fields and constructor
are private. The borrowed File cannot outlive its owner in safe Rust. During
actual unwind its destructor closes the native File and releases the native
context before Rust drops the still-held guard. No poison bit is set or cleared
by this package, and no second clock is sampled to manufacture a panic.

The [ABI](worker_private_resource_custody_v3.h) is explicitly versioned. Its
opaque token is move-only under the raw ABI's ownership contract. Arbitrary
pointer validation, intentional `mem::forget`, process abort, and corrupted
descriptor handling are not turned into safe ownership guarantees.

A valid raw release consumes its token before cleanup begins. A later close or
mapping-release error does not permit retrying it. In particular, a failed
`munmap` leaves an inactive mapping with its descriptor/context ownership
cleared. Early ABI refusals leave a live token unchanged. No caller may use an
already-unmapped pointer; the ABI does not promise arbitrary stale-pointer
validation.

## Source and execution evidence

The [constructor generator](generate.py) reuses the frozen source-owned HIA
platform-object constructor. The emitted object contains resource-only platform
ISA, not business HIA. [build.py](build.py) rebuilds the unchanged complete v2
owner, adds this object, binds the complete existing genuine HIA instruction
bodies, and verifies one native context, one File cache, unchanged runtime
imports, immutable File bytes, RELRO, and non-executable writable data.

[qualify.py](qualify.py) compiles byte-exact original bodies and this separate
facade. Fresh ordinary processes use the unmodified clock fixture and capture
the actual panic payload, read-only hook observations, live File descriptors
and kernel flock information, same-owner followups, cleanup observations,
complete filesystem bytes, raw command streams, and source/artifact intervals.
It also checks normal resource release, an actual open failure, C11/C++17 ABI
refusals, and Rust compile-fail ownership controls. The clock value keeps the
original `u128` type; a valid wide-timespec control exercises milliseconds above
`u64::MAX` without an intermediate narrowing conversion. No ptrace is involved.

The release-consumption control restricts only its own fresh test process with
a Linux seccomp filter matching its own token's exact `munmap` call. It observes
that real syscall error, reuses the already-closed descriptor for a task-owned
replacement, and verifies that the inactive token cannot close it. This
restriction grants no privilege and changes no host setting. A refused setup
fails the gate and is retained; it is not skipped or retried on another host.

## Open integration work

The new Rust custodian and retained native futex have distinct responsibilities;
this is not a claim that an arbitrary two-lock program equals the original.
Frozen v1/v2 calls bypass the new custodian and do not inherit its Rust poison.
Mixed-entry compatibility therefore remains open. Complete automatic history
replay before suspension, commit construction after a sampled clock, append and
fsync resumption, original error types and allocation ordering, arbitrary panic
and abort behavior, and production Worker selection remain open as well.

Successful resource acquisition returns a continuation, not a submission
success. In the typed-panic recovery control, complete original followups write
records while the resource-only followups merely open and release empty Files;
the evidence retains that difference. The earlier complete v2 clock/poison
non-equivalence and failed full Worker gate are not superseded by this package.
