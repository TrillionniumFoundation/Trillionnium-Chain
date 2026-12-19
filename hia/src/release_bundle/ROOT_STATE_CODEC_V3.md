# Complete RootStateV3 canonical value codec

This component emits the full original RootStateV3 canonical bytes and their
original checkpoint digest. It covers the current policy, all retained nonces,
all revocations and every complete retained release intent, including its four
approver identifiers. It never substitutes a digest for a retained bundle or
contract.

The source is a new candidate reconstructed after the previous development
filesystem was lost. No earlier source hash or earlier execution result
qualifies these bytes.

## Original behavior and authority boundary

The original implementation is
trillionnium/crates/trnm-release-bundle/src/root_recovery_v3.rs. RootStateV3
exposes encode and checkpoint, but it has no public state decoder. Its fields
are private and normal production construction goes through bootstrap and
authenticated apply.

Accordingly, this component is an **untrusted canonical value projection**.
A successful result means the supplied bounded projection has canonical
serialization and a computed checkpoint. It does not mean that an enrollment,
signature, quorum, nonce history, current policy, temporal condition or state
transition was authenticated. It does not restore a production RootState,
issue an authorization capability or permit an external effect.

The projection preserves original scalar bytes, including the full u64 range.
For example, a zero scope or a mismatched generation can be serialized by the
original private encoder; this value codec retains those bytes. The production
bootstrap/apply admission rules belong to the future authenticated state owner
and are not replaced by this codec's status 0.

The current policy uses the already implemented original policy/roster
admission. Every retained intent uses the already implemented original
ReleaseIntent codec. Both go through the existing named
root_statement_identity parser using a fixed, valid, temporary statement
header; its operation digest is discarded. The temporary header is a parser
composition detail, never a signed statement or a successful verification.

Nonce, revoked-key and operation collections have the original independent
bounds of 128. The retained-approver field has exactly four nonzero, distinct
identifiers in ascending byte order, as retained by the original verified
quorum path. This checks the value shape; it does not prove that those four
keys signed anything.

## Complete original state bytes

All length and count fields in the state bytes are big-endian u32. Scalar
generation, sequence and Unix time values are big-endian u64. Domain strings
include their final zero byte.

| Field | Encoding |
| --- | --- |
| Domain | TRNM/RootRecovery/State/v3 followed by zero; 27 bytes |
| Scope | 64 bytes |
| Generation, sequence, time floor | Three complete u64 values |
| Current policy | u32 byte length, then complete canonical RootPolicyV3 |
| Retained nonces | u32 count, then ascending 32-byte values |
| Revoked identifiers | u32 count, then ascending 64-byte values |
| Retained intents | u32 count, then records in ascending 64-byte operation order |

Each retained-intent record contains its 64-byte operation identifier, u64
generation, 64-byte policy commitment, u64 valid-from and expiry, u32 intent
byte length, complete canonical intent, and four 64-byte approver identifiers.
No record has an omitted bundle, contract, artifact identity, artifact size,
attempt or approver.

The conservative complete projection bound is 2,189,443 bytes. It is the
maximum obtained from the original field capacities, including 128 complete
maximum-size release intents. It is not a claim that every simultaneous
combination of those independent capacities is a reachable authenticated
history.

The checkpoint remains exactly:

    SHA512(
        BE64(32) ||
        "TRNM/RootRecovery/Checkpoint/v3\0" ||
        BE64(full_canonical_state_length) ||
        full_canonical_state_bytes
    )

## Private observation ABI

The named core root_state_codec and the mechanical f0 byte export take
input, output and work buffers. They retain no references after returning.

Input contains a one-byte mode, a big-endian u64 window offset, a big-endian
u64 window length, and the **complete** state projection. Mode 0 requires
already canonical set/map ordering. Mode 1 canonicalizes unique nonce,
revoked-key and operation collections. Duplicate keys are rejected in both
modes. The four retained approvers must already meet their fixed ordered shape
in either mode.

The complete state is admitted before a private canonical buffer is allocated.
Every collection is copied from the same immutable input into that buffer.
The native code hashes the complete private canonical buffer, then copies the
requested output window from that same buffer, and finally drops it.

Output contains the 64-byte checkpoint, the full canonical state length as a
big-endian u64, and the requested canonical window. The window may be empty at
any valid position, including the state end. Offset and count must fit within
the complete state. A window is at most 1,000,000 bytes.

This window bound belongs only to the borrowed observation transport. It does
not shorten state encoding, checkpoint input, retained release bytes or the
original protocol capacities. Independent calls do not retain a shared owner;
clients combining windows must bind the identical full state length and
checkpoint. A future persistence owner must hold its private snapshot across
its own observation API.

Work requires 135,488 bytes. Below offset 132,256 it reuses the existing SHA
and nested-codec scratch. Three 128-entry offset tables follow that region.
The remaining work contains bounded count/position metadata and the exact
checkpoint domain prefix. No input row is represented solely by a hash.

Every return preserves input. Success writes exactly 72 plus the requested
window length bytes and preserves the output suffix. Every refusal preserves
the complete output. Bytes beyond the required work extent are always
unchanged. Invalid private framing and short output/work buffers return
before any mutable-buffer write.

| Status | Meaning |
| --- | --- |
| 0 | Complete canonical value/checkpoint/window produced; no authority granted |
| 1 | State domain, shape, ordering, uniqueness, retained approvers or canonical nested encoding refused |
| 2 through 8 | Existing original policy/capacity/roster value error |
| 9 | Existing original statement context error, propagated if encountered |
| 10 | Existing original release-intent value error |
| 100 | Malformed private mode, total extent or output-window frame |
| 102 | Output or work capacity too short |
| 103 | Internal owned allocation or native hash failure |

## Independent original and native observations

The test adapter appends a new fixture after a byte-identical copy of the
complete original Rust module. It uses the original Reader and public nested
decoders to reconstruct bounded private value fields, then calls the actual
original BTree-based encode and checkpoint. It does not replace any original
method, signature verifier, budget check or transition branch. Fixture rows
and digest identifiers are inert values, not authenticated history.

The suite compares 82 original observations, including canonical and sorted
encoding, duplicate collections, count limits, nested errors, truncations,
trailing bytes, four-approver shape, complete u64 fields and invalid windows.
It independently checks checkpoint framing with Python hashlib.

The maximum complete state is reassembled from two 1,000,000-byte windows and
one 189,443-byte window. The suite also checks a crossing window, a final empty
window, reordered maximum collections and a change outside the observed
window that leaves those returned bytes identical while changing the full
checkpoint.

Direct's existing shared test transport accepts read-only input up to 1 MiB.
It executes all 75 observations within that transport bound. Selfhost uses
the existing explicitly selected 3 MiB read-only input profile and executes
all 82, including every complete maximum-state observation. No mutable span
or global harness bound is widened. Both backends check unchanged input,
refused output and suffix canaries; additional private controls cover exact
short capacities and malformed framing. This describes the finite test
scope, not a complete RootState authorization or persistence gate.
