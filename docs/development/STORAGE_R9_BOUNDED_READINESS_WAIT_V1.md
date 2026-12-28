# R9 bounded readiness wait for ordinary Cell storage

Date: 2026-12-21, America/New_York. Status: explicit implementation candidate
with scoped native functional gates passed. The six helper tests and five
ordinary TCP/SQLite tests passed in both default and normal-phase-observer
configurations. Strict scoped Clippy passed in both configurations. No R9
benchmark has started and no throughput improvement is established.

## Lineage and explicit API

Parent: `1ab63b0a50e50c9690b5dd2e92a51447332e99db`. Frozen R8 source, runner,
experiment identity and results remain separate. R7 sleep totals are diagnostic
motivation only, not estimates of wholly recoverable latency.

The crate keeps `#![forbid(unsafe_code)]`. Its existing Unix dependency
`rustix = 1.1.6` enables event/fs/net/process/time and its setup cursor already
uses safe poll with borrowed PollFd. No dependency, feature or lockfile changes,
raw descriptor reconstruction, socket clone, worker or payload buffer is added.
Existing TCP_NODELAY settings remain. This is ordinary byte transport work.

Unix-only `fetch_cell_bep52_storage_parallel_ready_wait_v1` accepts a caller-owned
`CellBep52StorageWaitV1` selecting an existing service schedule and a wait kind:

- `bounded-sleep-1ms-v1`: a new observed control clipped to existing deadlines.
- `socket-readiness-1ms-with-cooldown-v1`: safe readiness with the same maximum
  requested interval and the finite guard below.

The caller retains `wait.report()` after Ok and Err. Reuse accumulates observation
without changing the original session. The bounded-sleep control is a fresh R9
arm, not an old R8 result relabelled under a new schema.

All eight old dispatch choices use compile-time OBSERVE_WAIT=false. Their old
entry points, one-millisecond sleep block and no-new-timestamp path remain.
Non-Unix old APIs retain existing serial setup; the new API is Unix-only.

## Wait boundary and descriptor interests

Only a complete original outer round without setup/data/assignment/publication
progress reaches the wait. It never waits to fill a batch, assigns another
chunk, or converts a notification into progress.

| State | Interest | Deadline |
|---|---|---|
| Pending connect | OUT | Original setup phase |
| Pending send handshake/extension/metadata/interested | OUT | Original setup phase |
| Pending receive handshake/extension/metadata | IN | Original setup phase |
| Active without queued output | IN | Existing request/choke/session minimum |
| Active with queued output | IN and OUT | Same existing minimum |

Active plus pending sockets have at most eight entries total. Fixed eight-slot
arrays hold borrowed descriptors and metadata. A pending Ready entry should
already have moved by original setup advancement. Empty/oversized retained sets
or an unadvanced Ready entry are explicit local invariant errors.

`PendingPeer::wait_target` reads the original phase and deadline.
`ChunkStaging::existing_deadline` reads the earliest queued request or existing
choke timer, or None. It never calls mutable deadline/request_deadline and cannot
manufacture a fresh timer.

## Global and peer-local deadlines

Before and after waiting, the original session check latches cancellation and
checks the global absolute deadline. A peer-local deadline only caps waiting.
If already due, return to the original step so that peer is refused and healthy
peers can continue. Never check a peer deadline as a new global failure path.

Requested waiting is at most one millisecond and the remaining earliest original
deadline. Cancellation is an AtomicBool without a pollable wake descriptor, so
this cap preserves the existing local polling interval. OS scheduling can overrun
a requested wait; post-wait owner checks prevent treating a late wake as new I/O
permission. No thread or eventfd is introduced.

The primary [Linux poll manual](https://man7.org/linux/man-pages/man2/poll.2.html)
documents event/timeout/interrupt returns, scheduling overrun, and error/hangup
flags that may accompany buffered input. Readiness therefore remains a hint for
original nonblocking I/O and original connect SO_ERROR/peer_addr admission.

## Finite guard and failure behavior

A ready or interrupted return retains the end of its original wait slice. Only
original setup/data/publication progress clears it. If the next complete round
is still unproductive, sleep at most once for the remainder of that same slice,
clipped again to existing deadlines. Do not renew a one-millisecond interval.
The report explicitly counts this actual guard sleep.

There is at most one poll attempt per wait call and no inner retry. This prevents
an unlimited immediate retry loop after persistent readiness or INTR. It bounds
call structure, not process CPU; an extra round can still cost CPU and requires
measurement before performance advancement.

- Poll Ok(0) is a wait timeout, not a failed request or session.
- INTR records one interrupted attempt and retains the original slice boundary.
- ERR/HUP/NVAL are event counters and wake hints. Original code handles admission,
  I/O and refusal; the helper does not discard buffered input.
- Other poll errors return local Err with retained observation, with no silent
  sleep fallback or peer fraud verdict.
- Global cancellation and expiry retain original latched owner behavior.

The helper performs no read, write, frame/connection reservation, source work or
publication. Byte/frame/connection/source/staging/storage budgets stay cumulative.
Original full chunk checks, FULL publication, final ordered readback and completed
fetch recording remain. A late Err does not imply prior SQLite commits rolled back.

## Observation namespace

`trnm-bep52-idle-wait-observation-v1` carries explicit wait_kind and
legacy_no_progress_sleep_applicable=false. Old consumer_no_progress_sleep is
not used to disguise poll time. The separate caller-retained idle report owns
all new sleep/poll/guard timing.

Both new arms use the same fixed projection and helper clock sites. Whole-helper
wall and current-thread CPU include projection and owner checks, not exclusive
kernel wait. Intrinsic costs remain measured and are never subtracted. Fifteen
bounded counters distinguish calls, actual sleeps, guard sleeps, poll attempts,
ready/early-ready/timeout/INTR/error returns, local-deadline skips, nonzero FD
events, ERR/HUP/NVAL and clock failures. Early-ready means a nonzero return
observed before its original slice end, including error events; it never means
received bytes or an accepted chunk.

Overflow is sticky None. Clock failure marks observation incomplete. Observation
completeness is separate from fetch success, and the report survives Err. It
contains no payload copy or remote identity.

## Functional checks and evidence

Six helper tests cover real empty/readable sockets, no byte credit from readiness,
local expiry, deterministic INTR/error branches, cancellation at the wait boundary,
the original guard remainder and pure timer projection. Injected syscall results
test local branches; they do not claim an OS signal actually occurred.

Five TCP/SQLite tests cover both modes, all four schedules, exact bytes/reopen/cache
reentry, local timeout while a healthy supplier finishes, partial-transfer
cancellation, capacity refusal after prior commit, and setup expiry followed by
valid work with the same spent owner. Loopback waits retain finite owner/read
timeouts. No speed assertion in these tests is a throughput gate.

The candidate was applied to a new isolated sparse Git clone of the fixed parent,
with an independent Cargo target, Rust 1.95.0, two CPU quota and 4 GiB memory.
The complete materialized Cargo subtree contained 1,790 parent blobs with no
missing or mismatching bytes before the overlay. An excluded historical evidence
blob warning is retained; this is not a claim of a complete repository checkout.

| Gate | Default | normal-phase-observer |
|---|---:|---:|
| New wait helper and TCP/SQLite tests | 11 passed | 11 passed |
| Existing scheduled positive tests | 6 passed | 6 passed |
| Existing service-quantum positive tests | 3 passed | 5 passed |
| Existing composition positive test | 1 passed | 1 passed |
| Existing deadline/timing tests | 3 passed | 3 passed |
| Scoped Clippy, lib and tests, -D warnings | passed | passed |

These are 50 ordinary native test executions, including 22 executions of the
11 new cases. The independent source-integrity negative suite passed 43 tests.
Project preflight and formatting/diff checks passed. Cargo commands used locked,
offline dependency resolution; the lockfile and manifest were not changed.
Raw command arguments, stdout/stderr, source hashes and preparation observations
are in the [retained preparation archive](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/728e813b9900dedf448ed0be2a083cc34afbb70d/evidence/chain-storage-r9-readiness-20261221-518996/preparation.tar.gz).
Native jobs `1a29bdc4fe4-d253-79c2` and `1a29be065f9-d253-7a08` both ended with
exit 0, complete durable output, no cancellation and no timeout. Documentation
was then updated to record these results; the ten Rust source files stayed exact.

These scoped results do not qualify broad CI, production use, other operating
systems, or performance. R8 trees, targets, frozen experiments and defaults were
not modified. A later performance study requires its own reviewed source, binary,
preregistration, process identity and resource allocation.


## Retained-source scope

This original bounded-storage research document and the associated runner and
read-only analysis methods are retained from
`728e813b9900dedf448ed0be2a083cc34afbb70d`. Historical preparation archives,
raw observations, failed runs, preregistration and measured binary identity
remain in their exact ancestor, rather than being copied into this maintained
checkout. The old R8 cancelled cohorts remain incomplete. The original R9
24-process performance cohort had not started; neither restored source nor a
functional gate completes that cohort or establishes a throughput benefit.
The maintained native source has its own independently gated current identity.
