# Native generation readback and Witness Current v14

This additive profile composes the unchanged v11 current-readback owner with the
unchanged v13 authenticated Current owner. The candidate's readback path calls
native HIA Current through a private native bridge. Its public constructor accepts
only the original trusted constructor inputs and real physical effects; it does
not accept a caller-supplied authenticated Current callback or nested owner handle.

The original v11 and v13 profiles and their normal gates remain unchanged. This
profile has its own build, original comparison, source intervals and result.

## Ownership and actual work

One 64-byte private wrapper owns both opaque native handles. It constructs
Current first and readback second. The readback owner's private Current callback
calls the genuine v13 owner. A new HIA packet adapter converts that operation's
actual full 64-bit status and checkpoint into the original v11 response shape:
80 bytes for status zero and the 72-byte point, or 8 bytes for an actual nonzero
status. It does not verify signatures, choose checkpoints, or manufacture an
acceptance decision. Those operations remain in the unchanged native Current
and readback implementations.

The resulting operation retains all original ordering:

1. v11 acquires, closes and fully validates the first physical journal snapshot.
2. v13 constructs the Current request, uses actual entropy, signs and self-verifies,
   exchanges over the real Unix transport, verifies the reply and admits the
   complete checkpoint under its unchanged monotonic state and deadline.
3. The HIA adapter passes that invocation's actual point to v11.
4. v11 checks the point, acquires and validates its second actual snapshot, then
   projects the original complete nine-field GRB8 readback.

Readback and Current keep their separate private quarantine/unavailable words.
The wrapper enforces synchronous exclusive use. Unknown-record readback retains
the original no-publication result and does not add quarantine. Close retires
readback, then Current, and explicitly clears and frees the wrapper last.
A nested close refusal retains remaining ownership; it never authorizes freeing
a callback context still held by a nested owner. An exceptional close refusal
during partial construction retains that allocation rather than returning a
successful constructor or freeing a live context.

The wrapper's two transient callback spans are initialized and explicitly erased.
The original nested owners retain their own erasure and inner-allocation scope.

## Constructor and trust boundary

The private frame is GC14, LE32 length of the original GCN1 input, LE32 132,
LE32 zero, the complete original GCN1 input, and the complete original WCN1 input.
GCN1 remains 236 plus a 1–512-byte path; WCN1 remains 132 bytes.

Both inputs must come from the same independently authenticated generation
context. The normal fixture constructs the actual original WitnessBinding from
the same context put into GCN1, checks the independent binding pin, and supplies
that actual binding ID and real writer identities in WCN1. The native constructor
checks framing and invokes both actual original native constructors. It does not
replace canonical SPKI admission, original binding-ID construction, independent
authority pinning, or authentication of caller-provisioned constructor inputs.
Two self-declared matching byte strings do not establish authority.

Real physical callbacks retain the v13 ABI and actual original operations:
one immutable Instant epoch, actual entropy, ML-DSA signing including original
self-verification, real ConnectedWitnessTransport and exact-message signature
verification. No Rust WitnessClient::current call supplies the native readback
result. Rust remains the actual crypto/transport provider, independent durable
service and Node mutation fixture.

Current retains its original 250 ms cap, original=None and no CAS. The native
composition does not add inherited-deadline support, advance, matching-late CAS,
independent service administration or a live-use lease.

## Source and linked machine evidence

carrier_linux_x64.S is the independently reviewable SysV ownership transport.
Compiled HIA must execute carrier_emitter.hepta to produce the linked ELF object.
A separate GNU assembler output is compared byte for byte and is never used as
the delivered carrier. callback.hepta is a genuine HIA program using the canonical
control-plane byte helpers through its explicit include fragment.

The builder invokes both unchanged native builders on the actual selected
backend and links their fresh object files into one final image with the new
carrier and HIA callback. It does not load their intermediate shared objects at
runtime. Only the five v14 public entries remain dynamically exported.
The complete text, public extents and relocation targets of all three carriers,
plus the actual SQLite provider call targets, are read back from that final image.
All source, object, provider and tool intervals are checked.

Authoring the candidate Rust fixture uses an explicit checked adaptation of the
frozen v11 fixture and the frozen v13 physical-effect implementation. The old
oracle source is never edited. The unchanged original build helper compiles its
actual original public adapter. A recording command adapter additionally compiles
the candidate fixture from the same fresh original library outputs before the
helper retires its private target. Both real compiler commands and exact inputs
are retained. The original public oracle receives only the original input files;
it receives no candidate image, source, selector or result.

## Complete normal qualification

Run with the actual pinned HIA compiler, pinned Rust tools and locked dependencies:

    python3 -m unittest hia.tests.test_settlement_generation_sqlite_readback_native_current_v14

Set HIA_GENERATION_NATIVE_CURRENT_V14_EVIDENCE to an absolute fresh directory to
retain output at a chosen location. Otherwise the gate uses the runner evidence
directory or a retained new temporary directory.

The normal roster remains prepared, repeat, append, cancel, cold, unknown and
known-after-unknown. Each backend must perform seven complete readbacks, fourteen
closed physical snapshots and seven actual Current exchanges. Across Selfhost
and Direct this requires 14 readbacks, 56 readback HIA stages, 126 Current HIA
stages, 112 real physical effects and 28 full snapshots. A separate unchanged
original-public process supplies seven complete readbacks and all nine fields.

The qualifier reads the real v13 audit's raw state intervals, real sign/verify
inputs, actual transport request/reply bytes, same-epoch deadlines and actual
v11 callback packet. It checks that both complete snapshot checkpoints equal
that invocation's actual signed point. It retains provider lifetime observations,
input/output guards, unknown-then-known continuity and real cold recovery.
A callback count alone cannot establish this composition.

LINKED_NOT_EXECUTED describes a successful build. NORMAL_DOMAIN_PASS requires
both complete native profiles, the independent original comparison and final
source/tool/image intervals. Missing inputs and failed observations remain
failures. This source addition does not itself assert an executed normal result.

All-error equivalence, allocation/unwind and concurrent lifetime qualification,
rollback/fault or pressure campaigns, cross-target behavior, complete Node
replacement, package retirement and production activation remain separate.
