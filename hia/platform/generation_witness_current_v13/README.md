# HIA Witness Current v13

This additive profile moves public WitnessClient::current, with original=None
and no CAS, into a persistent private HIA owner. It does not replace advance,
the CAS matching-late receipt exception, current_until with an inherited
deadline, original binding construction, independent authority pinning or
the durable service. Current is not a lease.

## Actual boundary

HIA constructs the PWR1 Current request with the original domain, binding,
zero previous/next points and a fresh nonzero challenge. It accepts the real
signing operation's full 3309-byte signature, selects actual transport,
checks the 3481-byte reply context, selects real signature verification,
decodes the full checkpoint, applies the original monotonic last_verified
condition, checks the final deadline and only then retains and publishes
the 72-byte point: big-endian sequence8 and the original opaque root64.

Canonical ML-DSA-65 SPKI admission, witness/writer separation, binding ID
construction and independent authority pin remain actual original APIs.
The 132-byte WCN1 constructor carries the real binding and both real writer
identities; HIA checks the original writer-identity equality. This does not
replace independently authenticating the constructor input.

Effects supply real bytes or real cryptographic operation results, not
protocol acceptance or checkpoint selection. Signing calls the original
PqNativeSigningKey::sign_exact_message, including actual self-verification.
Verification calls original PqNativeVerifier::verify_exact_message on the
exact supplied message and signature. Entropy comes from /dev/urandom.
Transport is original ConnectedWitnessTransport over a real UnixStream.

## Time and ownership

A physical adapter owns one immutable real std::time::Instant epoch.
Each clock returns checked elapsed nanoseconds from that epoch. HIA adds
exactly 250000000 ns to the first clock and compares the entry,
before-transport and final clock readings against that point. Transport
reconstructs that exact epoch + requested deadline. The original 250 ms
budget is neither reset nor extended at an effect.

Nine normal HIA calls select eight real effects: four clocks, entropy,
signing, transport and verification. Before transport, local preparation
failure leaves the owner usable. Failure after actual exchange entry
latches HIA-owned unavailable. A successful point updates last_verified
only after final clock admission.

The hand-authored Linux x86-64 SysV carrier owns 28736 bytes: header64,
state16384, work4096, request4096 and response4096. There is no writable
static state. External extents and returns use complete 64-bit values.
The busy word bounds synchronous exclusive use. Callback contexts and
the image must outlive close. Audit is a trusted read-only synchronous
borrow when supplied.

After each call the carrier explicitly clears transient state, work,
request and response before copying a successful point to the caller.
Binding, retained checkpoint and availability persist until close, which
clears the complete allocation before freeing it. This does not claim
erasure of allocations owned by retained Rust crypto, service or audit.

## Source and machine evidence

owner.hepta uses the frozen structured SSA authoring helper.
carrier_linux_x64.S is independently readable ISA. Its separate HIA emitter
must actually emit the linked object. An assembler reference is compared
byte-for-byte and is never the delivered runtime object. Whole linked
carrier text and every relocation target are read back. Selfhost and Direct
must emit the identical carrier from the same source interval.

Normal qualification uses actual ML-DSA, UnixStream and DurableWitness,
with independent original public Current calls for complete checkpoint
and durable-state comparison. It retains actual effect/transport elapsed
times, raw signed frames and HIA state intervals. It does not claim all
error domains, rollback experiments, independent service administration,
or whole-node replacement. A missing dependency fails; normal receipts
persist in the profile-specific CI evidence directory.
