# Complete private automatic submission owner

This private Linux x86-64 candidate composes the complete active
`commit_salt.rs::journal_automatic_submission` operation with the already
qualified private manual owner. The final image exports the unchanged manual
API, its context getter, and the new automatic API. Both operations use exactly
one hidden `wpm_context`, one futex mutex, one immutable File image, and one
statx availability cache. Loading two independent owner images does not create
one process-wide owner and is outside this contract.

## Ownership and execution order

All business admission, complete replay, commitment, templates, JSON encoding,
capacity decisions and timestamp conversion execute as actual native code
compiled from genuine HIA source. The reviewed assembly adapter owns Linux
system calls, C ABI calls, live allocations, spans, file descriptors and cleanup.
`emitter.hepta` constructs that reviewed ISA object; its object-byte literals
are not claimed to be business HIA. No Rust, Python, subprocess, interpreter,
or successful placeholder runs on the transaction path.

The automatic operation preserves the original order:

1. Validate the whole private request and original worker, digest and proposed
   salt arguments before creating a parent directory.
2. Create the parent, acquire the same manual/automatic singleton, open the
   path with the pinned rustix flags including `O_LARGEFILE`, then take the
   retained inode's exclusive flock. The mode for creation is `0600`.
3. Read actual retained metadata; apply regular-file, link-count, effective
   owner and permission checks, then the initial 64 MiB bound.
4. Seek to the beginning and read at most 64 MiB plus one byte. Apply the real
   read-length bound, final LF check and complete UTF-8 admission before any
   row decode. Replay every row in order, including rows after a matching
   record. There is no 100000-record limit.
5. For a retained record, recheck the named device/inode before publishing its
   exact 64-byte salt. This branch does not read the clock, append, file-sync
   or parent-sync.
6. For a new record, compute the commitment before reading the actual clock.
   Supply that commitment, the full u128 timestamp and the initial retained
   metadata length to the genuine HIA new-record finisher. It verifies the
   binding, constructs both templates and serializes the whole record before
   applying the original late append-capacity check.
7. Seek to the end, write all JSON and then LF, sync the file, check the named
   inode, and open and sync the parent. Publish the proposed salt only after
   these operations finish.
8. Close the parent if owned, drop transient allocations, close the retained
   File and release the one singleton. Preserve the primary outcome and record
   actual ignored close failures. No `flock` unlock before final File close is
   introduced.

The ordinary append API is not reused: its JSON/value/count semantics differ
from both private operations. Empty or non-JSON manual lines remain valid
manual inputs and may correctly cause a later automatic replay to fail.

## Private ABI and native provenance

[worker_private_automatic_submission.h](worker_private_automatic_submission.h)
specifies the borrowed request and complete 320-byte result. The empty-history
`WARPQ001` request is a private value transport, not a signed or stored schema.
The owner accepts live disjoint ordinary caller allocations. Borrowed path and
request bytes remain unchanged; pointers must remain valid for the entire call.
The returned status classifies standard IO, rustix IO, domain, private-ABI,
allocation, clock and composition errors. A salt is published only on success.

[dependency-pins.json](dependency-pins.json) binds all 24 frozen manual sources,
15 clock sources, five new-record sources and the explicit new-record helper
closure. The builder also captures the full recursive HIA source graph and all
qualification helpers before and after construction. It preserves every byte
of each genuine HIA text section in the final image, allowing only the exact
reviewed external allocation call relocations. It verifies actual dynamic
imports, non-executable stack, RELRO, segment permissions, one owner/cache and
the unchanged immutable File image. This inspection is separate from execution.

The sole final external runtime imports are `calloc`, `free`, `clock_gettime`
and `__errno_location`. Allocation and system/libc boundaries are explicit.
The private C ABI is not a production Worker activation mechanism.

## Independent complete original qualification

The default test builds the unchanged complete Rust manual and automatic
functions together with their one unchanged `LOCAL_OWNER`, exact DTO,
commitment, real `now_ms()` body and workflow templates. It requires real
Rust 1.95.0, the exact retained Cargo lock graph, archive hashes and features.
The additional Rust code only transports arguments and captures complete
returned errors, salts and UTF-8 diagnostics. It does not replace function
bodies, filesystem operations, clocks, locks or business decisions.

The C clients use the already qualified clock transport only in qualification:
explicit valid `timespec` values enter the actual C ABI consumed by both
products, so the entire persisted record can be compared byte-for-byte. The
clock-call count distinguishes pre-clock errors and the retained branch from
new-record construction, including a late capacity refusal. The fixture is
never linked into the runtime owner. Native clock OS refusal has a separate
check and is not reported as original Rust returned-error parity.

The complete gate includes the source-owned replay roster through the full
filesystem function, actual error and partial-write controls, complete 64 MiB
files around both bounds, 100001-row histories, two-way mixed API mutex waits,
actual retained inode flock waits, and C11/C++17 clients at `O0` and `O2`.
Named-file changes follow observed real metadata, EOF or successful fsync
events; the controller never writes registers, target memory or syscall
results. Early unlink remains a separate privacy failure. Growth after
metadata tests the actual read bound; shrinkage tests the original initial
length used by the late capacity check. Every full file before and after,
including an unlinked retained inode, is retained without prefix sampling.

Each child keeps its 60-second budget. Failures and timeouts remain failures.
The full readback checks source intervals, actual objects, complete process
streams, whole file contents and actual control traces; it does not rerun
native code or manufacture a passing execution result.

```sh
python3 -B -m unittest -v hia.tests.test_worker_private_automatic_submission
```

Set `TRNM_PRIVATE_AUTOMATIC_SUBMISSION_EVIDENCE` to a fresh evidence directory.
Use the retained pinned compiler environment. Build-only output does not
qualify transaction behavior. Test results are recorded separately from this
source document.

## Remaining boundary

The candidate covers ordinary returned operation behavior on the reviewed
platform and valid caller lifetimes. Whole Worker activation, allocator failure
equivalence, panic/unwind and mutex poisoning equivalence, performance parity,
and production activation remain unqualified. In particular, the native clock
owner returns an explicit error where the original's infallible clock helper
may panic. It never converts that failure to a successful timestamp of zero.
The fresh namespaces and private object do not grant consensus or deployment
authority.
