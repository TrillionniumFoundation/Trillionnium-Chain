# Owned typed Witness transport v25

This additive owner connects the independent V23 physical-result HIA unit to
the frozen V17 native key owner and V16 authenticated request state machine.
The physical callback records actual I/O facts. It does not authenticate a
checkpoint, choose availability, resolve CAS ambiguity or reset a deadline.

## Exact original protocol

The GWB15V1 constructor, independent binding and key pins, WRQ1 packet168 and
checkpoint72 are unchanged. The signed request is PWR1 body245 plus native
ML-DSA-65 signature3309, exactly3554 bytes. The complete reply is PWS1 body172
plus signature3309, exactly3481 bytes. The adapter removes only the existing
little-endian deadline8 prefix before invoking the typed transport.

V16 chooses the effective deadline from the original immutable clock epoch:
min(first actual clock +250000000ns, an inherited deadline when present).
The adapter passes that exact value. The physical syscall implementation must
check the deadline after every successful send, including the final send.
Per-call DONTWAIT and send NOSIGNAL preserve aliases' O_NONBLOCK flags. EINTR
and EAGAIN are retries; poll events are wakeup hints. Partial read still checks
the deadline; a complete read enters authentication before any final deadline.
Real terminal errno110 remains an OS error, not a synthesized Witness deadline.

## Two native decisions around frozen authentication

The carrier constructs V23 input from owner-controlled operation, previous
availability, actual callback entry and the original absolute deadline. It
initializes a private48-byte descriptor to NOT_CALLED and a private reply span.
After the callback it bounds the live payload extent while preserving the raw
reported counts for V23 to validate. The actual V23 HIA classifies the result.
Only decision198/action5 with exactly3481 complete bytes returns bytes to V16.
That decision is pending authentication and cannot publish a checkpoint.

For terminal physical failures the adapter returns no bytes to V16. The new
terminal HIA unit requires the actual V16 result114 and unavailable1 before
publishing119 deadline,2301 EOF,2302 write-zero,2303 errno or107 invalid descriptor.
It retains the original V16 code for context, signature, malformed checkpoint,
rollback, final-clock and CAS errors after a complete reply. A matching verified
CAS can therefore succeed late; Current retains its final deadline.

Every entered failed Advance monotonically sets requires_cas_reconciliation.
No subsequent local-validation or unavailable refusal clears it. No diagnostic
includes reply bytes, and no unverified point becomes an authenticated head.
An impossible inner/typed contract disagreement makes the outer owner unusable
with107 and unavailable1 while preserving an ordinary close path.

## Ownership and evidence

[api.h](api.h) declares the new owned descriptor, two physical callbacks and
unchanged constructor authority inputs. The native PQ value and physical
context transfer except on199. The inner request owner closes first, then the
actual native PQ values, then the physical context, then the outer private
allocation. Reentrant owner operations fail while a request or release runs.
The whole transient request/reply area is erased after each completed request.

The carrier must be emitted by an actually executed HIA emitter and match an
independent assembler reference. Build readback covers all12 native objects,
their entire linked machine text and each native/libc relocation. The explicit
dependency baseline is frozen V17 PQ; V24 signing-cache adoption is separate.

The terminal unit tests execute both native backends and the real V23 unit.
Their supplied underlying results test reconciliation only; those unit inputs
do not claim an actual authenticated exchange. Actual owned Unix callback
execution and original differential qualification require their own retained
observations. This source does not assert complete error-domain qualification,
deadline-performance closure, production syscall-provider retirement, Node
retirement, whole-chain replacement or production activation.

## Fresh source-pair qualification

The [qualification driver](qualify.py) now builds the complete Selfhost and
Direct images and a separate original Node library tree in empty output
directories. The original revision and Rust subtree are pinned in
[source-inputs.json](source-inputs.json); every retained Rust, configuration and
required formal input is checked against its original Git blob and mode. Cargo
runs locked and offline with the pinned Rust 1.95.0 toolchain, and its artifact
stream must report every selected library as freshly compiled.

Run the ordinary domain and fixed fourteen Unix errors with the repository's pinned HIA toolchain,
native compiler and Rust environment configured:

```sh
python3 -B -m hia.platform.generation_witness_owned_transport_v25.qualify \
  --original-root /absolute/path/to/genuine-original-44741f8 \
  --output /absolute/path/to/fresh-v25-evidence
```

The five native terminal unit tests run first. Then each freshly linked owner
executes seven Current and three matching Advance calls through real Unix
sockets against its own DurableWitness database, including a cold reopen from
its actual authenticated checkpoint. Each backend then executes EOF, partial
EOF, EPIPE, deadline, partial deadline, complete wrong context and rejected
signature through real Unix sockets, once each for Current and Advance. All
native scenarios finish before separate original public-method processes
receive only the common inputs.
Each owner closes once and records all reentrant refusals. Every successful
native call retains its complete transient area after erasure.

The [observation reader](observations.py) rechecks the complete 72-byte
checkpoints, six-column durable rows, signed wire contexts and challenges,
actual per-syscall byte counts, unchanged descriptor flags, the absolute
250 ms deadline, native decision states and the final authentication order.
The [independent readback](readback.py) also checks actual command streams,
fresh Cargo artifacts, all 24 linked native objects and both complete images.
Its readback adds no native calls. Failed processes retain their original raw
returns and stderr and keep the overall qualification failed.

The [error observation reader](error_observations.py) separately checks all
fourteen cases per implementation, actual send/receive and poll traces, raw
SQLite bytes before and after, complete V16/V23/terminal stages and the
unmodified 250 ms absolute deadline. Invalid local checkpoint requests must
still return117 before unavailable109. Both followups preserve caller output,
perform no transport and retain an entered failed Advance's CAS latch. Each
failed owner closes once and records five actual reentrant refusals. Partial
reply bytes remain physical evidence and never become published checkpoints.

The dedicated CI workflow performs these fresh executions on the exact push
commit and then rejects altered scope, reuse, source, image, original-build,
process-order, checkpoint and census receipts. It also rejects missing error
cases, changed errno, a cleared followup CAS latch, fake clocks, a changed close
census and claims that all error domains passed. Acceptance of these fixed
cases does not claim write-zero, inherited deadlines or all physical errors,
production syscall-provider retirement, V24 cache adoption, deadline-performance
closure, Node activation or retirement of the original Rust packages.
