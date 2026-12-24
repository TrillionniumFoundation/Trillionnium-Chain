# HIA Witness request v16

This additive owner moves Current and advance request decisions into persistent
private HIA state. It retains the original signed protocol, full checkpoints,
monotonic last_verified checks, inherited absolute deadlines, authenticated
matching CAS late receipts and the post-transport unavailable latch. The
constructor takes the existing independently authenticated WCN1 boundary. Actual
cryptography, entropy, monotonic Instant clocks and bounded transport remain
physical effects. Provider custody and authenticated constructor retirement are
separate work; this component does not claim whole-chain replacement.

## Exact ordering and time

Advance validates previous, then next, then consecutive sequence, then local
last_verified contradictions before checking unavailable or reading a clock.
The effective deadline is min(first actual clock + exactly 250000000 ns, the
optional inherited absolute deadline on the same immutable Instant epoch).
A present zero timestamp is expired; it is never interpreted as absent. Adapter
conversion saturates an Instant before the epoch to zero and a future nanosecond
overflow to UINT64_MAX. HIA still owns all availability and deadline decisions.

A context-checked and cryptographically verified matching CAS receipt updates
last_verified and succeeds without another deadline read. Every other receipt
keeps the original final deadline. A timely mismatching CAS records the verified
observed checkpoint and then latches CAS failure. A late mismatching CAS fails
the deadline without replacing last_verified. Current never supplies a lease.

## Ownership and ABI

[api.h](api.h) specifies the exact 168-byte WRQ1 request. The Linux x86-64 SysV
carrier copies input before invoking any borrowed effect. It keeps semantic
decisions in the actual HIA core and bounds the protocol to at most nine HIA
steps and eight physical effects. A matching CAS takes eight steps and seven
effects because it omits the final clock. Successful calls publish checkpoint72
after clearing transient state. Refusals leave caller output unchanged.
Close clears and frees the private allocation; it never destroys borrowed
providers or contexts, which must outlive the owner.

The carrier has no writable static state. Its HIA emitter must emit the linked
object, with independent assembler comparison and complete linked-text and
relocation readback. Both actual native compiler backends use the same bounded
carrier. The unchanged original Rust request and advance implementation and the
v13 owner/carrier remain frozen lineage inputs.

## Qualification boundary

`qualify.py` constructs both real native images and a fresh locked, offline Node
libtest. In a separate private checkout it appends only one module declaration
to the original tests.rs. The original request implementation and the original
crate's forbid(unsafe_code) remain byte-identical. The safe in-crate oracle calls
the original private deadline methods. A separate FFI executable exercises the
native images with actual signing and self-verification, actual reply
verification, /dev/urandom, UnixStream and DurableWitness.

The fixed corpus has 26 operations per profile: normal Current/advance and exact
retry; another real writer; complete cold reopen; malformed local checkpoint,
sequence and known-head contradictions; expired, pre-owner and capped inherited
deadlines; a real completed matching CAS receipt delayed past its deadline;
and a real completed Current receipt delayed past its deadline. After the
Current failure it checks local validation ordering before the unavailable
refusal. Native and original profiles execute in separate processes and compare
all checkpoint, availability and complete six-column durable-row outcomes.

A successful corpus contains 52 native calls, 48 actual service exchanges across
all three profiles, and six real delayed complete receipts. Qualification checks
full source and Git intervals. Actual invocation records and failures remain in
the requested evidence directory. These counters are requirements, not a claim
that any particular invocation passed.

The original Node libtest also includes the original consensus-arithmetic-v1
and consensus-domain-v2 vectors under formal/pon-nakamoto-v1/vectors. A sparse
qualification checkout must materialize these originals. The new source guard
checks their frozen byte hashes and their actual HEAD Git blob identities before
and after execution; it leaves the existing exact-CI source admission unchanged.
The actual copied compiler inputs, both observer modules, Cargo configuration,
and selected build environment are checked separately from the donor checkout.

This corpus does not qualify all error domains, signed mismatching CAS fault
receipts, service rollback experiments, independent service administration,
production activation, provider-owner retirement, or an unchanged release-tree
build. The explicit test-only source delta is retained in every qualification
receipt. Normal and selected real-deadline results do not certify those scopes.
