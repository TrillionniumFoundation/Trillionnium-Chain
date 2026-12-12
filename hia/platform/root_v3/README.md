# RootV3 roster verification and private budgets

This component implements the original `DualFamilyRosterV3` value and its
actual signature checks, together with persistent `VerificationBudgetV3`
objects. Its [private RootState extension](STATE.md) now supplies original
bootstrap, complete canonical state/checkpoint snapshots, independent clones,
all five original transitions, retained-intent checks and destruction in the
same native process. Successor actions retain the old four-signature quorum and
all six actual successor possessions under the same budget. This component does
not establish trusted current-root enrollment, restore authenticated history,
or activate a release. A trusted external owner must retain its roster, construct the
complete original statement, carry the same budget through the operation, and
accept only the completed result. A decoded roster or a successful generic
quorum over a caller-selected message is not an authorization token.

## Native execution and custody

`build.py` composes explicit imports from `includes.json`, checks every Core
program, and compiles four images using the repository's pinned compiler.
Three callable images contain the owner, the existing ML-DSA-87 verifier with
a small frame wrapper, and the existing full SLH-DSA-SHA2-256s verifier. A
fourth HIA program emits a static Linux x86-64 ELF with the exact three images
and a fixed mechanical carrier. No host compiler or assembler constructs the
runtime artifact. The qualification separately assembles the reviewed
`adapter_linux_x64.S` as an independent comparison with that fixed carrier.
The production executable has no dynamic loader, foreign cryptography call,
Python loop, or callback supplied by a caller.

The carrier captures each entire request into a private one-MiB mapping and
protects it read-only before native entry. It supplies a private 256-KiB
work/output mapping and a separate 256-KiB initial heap. The owner uses offsets
and its own allocator; the mechanical carrier performs actual `mremap` when
the owner requests growth. Serial handles identify owned objects in this
process, never caller pointers. Roster clones hold independent complete bytes.
Budgets have no clone, import, serialization restore, or counter-reset
operation. A newly created budget has a distinct serial and is a different
object; the later transition owner must not substitute it midway through an
operation. Dropped handles never revive. Closing drops every object, verifies
allocator reclamation, clears the entire private heap, and checks those zero
bytes before publishing the terminal response.

The owner prepares each cryptographic frame from the held complete roster and
the same captured command. It dispatches family 1 or 2 internally. The carrier
checks that exact private phase, protects the full 64-KiB frame read-only,
calls the corresponding bound native image, and stores its actual return code
before resuming the owner. No command field supplies the budget's current
monotonic clock reading, an arithmetic result, a success flag, or a private
continuation. State bootstrap retains the original explicit Unix `now` argument;
that argument is not a trusted time observation. An incomplete dispatch is
not a verification result. A successful response is published only after all
selected mathematical checks and all required budget checkpoints succeed.

## Original invariants

All six canonical SPKIs are validated, including keys unused by a quorum.
There are exactly three ML-DSA-87 and three SLH-DSA-SHA2-256s keys. Key IDs use
the original SHA-512 domain and length framing. Keys are sorted by family and
ID, with duplicate IDs rejected. The complete canonical wire is 8,152 bytes;
decode enforces the fixed domain and rules, exact length, fixed family order,
canonical SPKI prefixes and sizes, uniqueness, and ascending key IDs. Its
commitment hashes every canonical byte using the original domain. These
structural checks do not replace either signature algorithm.

`verify_quorum` reserves four attempts before checking message or signer
shape, requires exactly two signatures per family, and performs real native
ML-DSA-87 and SLH-DSA-SHA2-256s verification. `verify_possessions` reserves six
attempts and requires all six distinct keys. Every possession message binds
the entire statement, complete successor roster commitment, exact signer ID,
and suite name using the original length-framed domain. Returned IDs follow
the original canonical order. Invalid lengths are checked in input order
before the later duplicate/family checks, preserving original error priority.

Budgets preserve the original limits: a maximum of 1 through 4,096 attempts,
u16-saturating actual attempted work, u64-saturating charged bytes, at most
524,288 charged bytes per reservation, and at most 67,108,864 cumulative bytes.
Failed or already-cancelled calls still charge. Per-call excess cancels the
budget permanently. The byte formula includes the complete 8,152-byte roster,
each 64-byte signer ID and signature, and the original message/possession
allowance. An oversized signature collection charges `u64::MAX` without
iterating. Cancellation is irreversible for that object.

Checkpoints first short-circuit on cancellation, exhausted attempts or
exceeded cumulative bytes, exactly as the original method does. A per-call
byte overrun charges and cancels immediately without observing time. Only a
remaining live budget reads actual Linux `CLOCK_MONOTONIC` through a fixed
syscall inside the executable. The default deadline is 60 seconds. The
explicit-deadline constructor accepts an absolute monotonic deadline, as the
original caller can select a future `Instant`; it cannot supply the current
time. The native owner checks the deadline during reservation and before and
after every successful signature. An invalid signature returns the original
signature error immediately, without adding a post-failure checkpoint. Clock
errors fail closed. No host observation is used to manufacture a successful
arithmetic result or refund a reservation.

## Transport and private ABI

`abi.json` specifies the little-endian length-prefixed command and response.
The transport carries complete values and performs no protocol truncation.
All originally accepted roster, signature, and message inputs fit its
one-MiB request maximum. Messages retain the original 33,024-byte generic and
32,768-byte statement limits. A count above six uses a failure-only oversized
collection representation: the original method reserves `u64::MAX` before
iterating such a collection. This representation never creates an accepted
signature vector. The original Rust test adapter uses a bounded seven-element
vector to exercise that exact early refusal.

The callable owner and arithmetic frames are implementation-private, not an
untrusted heap import API. The ELF carrier provides separate nonoverlapping
buffers and a complete request of at least 64 bytes. Before native entry it
rejects short/oversized transport frames and invalid/nonblocking/aliased pipe
descriptors. The owner requires 262,144 bytes of work/output and at least
131,072 bytes of private heap; insufficient capacities return internal fatal
dispatch 6 without touching either buffer. Cryptographic wrappers check their
entire frame, message extent and work/output capacities before writing. The
ML wrapper clears its 32-KiB work region around each real verification.

The Linux carrier returns exit 64 for transport precondition failure, 72 for
an actual mapping/protection/allocation failure, 73 for a private invariant or
clock-observation failure, and 74 for pipe I/O failure. These process failures never become a
successful response. Resource limits are physical observations, not new
protocol size limits. The failed development attempt to compile an owned
buffer variant remains separate evidence; this component does not bypass
that refusal or claim that unavailable profile is qualified.

## Qualification

Run from a preflighted sparse checkout, with the repository's exact HIA and
Rust environments and the existing prepared OpenSSL 3.5.9 environment and
receipt selected through `TRNM_HIA_SLH_PROVIDER_ENVIRONMENT` and
`TRNM_HIA_SLH_PROVIDER_RECEIPT`:

```sh
python3 -m hia.platform.root_v3.qualify --output /absolute/outside/repository
python3 -m hia.platform.root_v3.verify --directory /absolute/outside/repository --output /absolute/new-reader-report.json
```

The gate fails if the exact provider is unavailable; it does not skip, accept
a different system provider, or replace original verification. It builds the
original crypto crate from the locked source graph, appends only an inert
pipe fixture to the complete byte-identical `pq_root_v3.rs`, verifies actual
static OpenSSL links, and calls the original roster and budget objects.
Original ML verification uses the original Rust candidate verifier; original
SLH verification uses the original EVP method. Fresh signing uses the exact
prepared EVP provider. Private keys exist only in a temporary directory and
are deleted; retained evidence contains public SPKIs, messages and signatures.

The suite compares complete canonical values, all nine two-of-three mixed
quorums, all successor possessions, full original message limits, tampered
signatures, wrong statements/domains/signer roles, unused malformed keys,
duplicate/order errors, cloned custody, and error precedence. It executes
16,385 actual reservations to reach u16 saturation and 128 actual maximum
byte reservations to reach the exact cumulative bound. It also observes real
deadline expiry, read-only guarded inputs and output canaries, complete heap
clearing, real syscall traces, a delay at the post-arithmetic checkpoint, an
actual clock syscall error, and injected kernel ENOMEM/protection refusal.
Four additional syscall traces arm a future real clock error and require it
never be reached after cancellation, attempt exhaustion, cumulative-byte
exhaustion, or a per-call overrun; counters remain charged and the process can
close naturally. The original failed candidate that unnecessarily observed
time after cancellation is retained separately from the corrected result.
Kernel fault injection is explicit test instrumentation, not a claim of real
host-wide memory exhaustion.

Every native and original process keeps exact input/output streams and a
natural-exit receipt. Public source, tool, provider, image and executable
identities are bound before and after the run. A developer observation is
distinct from a hosted CI result and does not close the repository's remaining
RootState apply, trusted root, recovery, persistence, activation or production
qualification gates.

The separate reader recomputes current source identities, binds every emitted
image and the exact original module prefix, and walks actual original/native
input and response streams independently of their summarized case tables. It
requires complete naturally terminated processes, guarded refusal bytes and
the exact kernel-control roster. It is an evidence-integrity reader, not a
replacement signature verifier or a hosted service qualification.
