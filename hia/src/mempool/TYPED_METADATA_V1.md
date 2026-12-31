# Typed M05 metadata decisions

[The HIA program](typed_metadata_v1.hepta) implements the data-dependent part of
the original `TypedAdmissionGate::metadata_from` and `validate_duplicate`.
It consumes one bounded immutable observation and publishes the exact admitted
metadata/body only after all checks pass. The original methods and public
`canonical_metadata_v0`/`admit_signed` interfaces remain in
`trillionnium/crates/trnm-mempool/src/typed_admission.rs`.

The input carries the original probed digest, the subsequent digest and signer
observations, both original adapter results, the configured body bound, all
candidate metadata, and the queued record for a duplicate probe. All 21 existing
`AdmissionReject` variants have distinct private codes, so an adapter error is
propagated unchanged instead of being collapsed into a generic rejection.

The native checks preserve this sequence:

1. Canonical adapter result, changed digest, and zero digest.
2. Signer adapter result and nonzero typed signer identity.
3. For a duplicate, existence of the queued metadata and exact digest/signer.
4. Nonempty body, configured body limit, nonzero nonce, nonzero resource bounds,
   and the declared body resource limit.
5. For a duplicate, exact body, nonce, complete unsigned 128-bit fee and both
   resource bounds.

The same original field order is used in successful output. Every refusal leaves
output and scratch unchanged; a successful call writes only its declared prefix.
The frame verifies lengths by subtraction before converting or adding them, so
host-sized or u64 length overflow never turns into a memory read or a trap.

## Private borrowed ABI

[The ABI manifest](typed_metadata_v1_abi.json) gives every offset and result code.
The entry is `f0(readbuf, mutbuf, mutbuf) -> u32`; zero means success. Input is
`TMDV0001`, a 304-byte header, the candidate body and the queued body. Modes are
0 for new metadata and 1 for a duplicate observation. A missing queued record
must have a zero 112-byte record and no queued payload. Mode 0 always uses that
empty queued representation. Frame errors and insufficient output capacity have
private results 1 and 2, before any original semantic result is considered.

Success writes `TMDR0001`, 112 bytes of candidate metadata, then the candidate
body. Therefore the caller provides at least `120 + candidate_body_length`
output bytes. Scratch is unused. The three buffer regions must be disjoint and
remain live for the synchronous call.

The adapter-result fields are observations supplied by the owner. This program
does not perform canonical encoding authentication, signature verification,
nonce reservation, queue mutation or durable persistence. A caller-provided
zero status is not evidence that any of those actions occurred. The private
queued observation is not a replacement for ownership of the original queue.

## Original public-API comparison

```sh
python3 -B -m unittest hia.tests.test_mempool_typed_metadata_v1 -v
```

The test requires the three original locked HIA toolchain variables and Rust
1.95.0. It compiles the complete, unmodified default M05 library, then separately
links the [public-API observer](../../tests/rust_mempool_typed_metadata_v1_reference.rs).
No source method is reimplemented or replaced in the original library. The
default crate has no dependencies; the test refuses if that condition changes.

The original observer uses `canonical_metadata_v0` for new records. Every
duplicate case first admits a genuine queued record through `admit_signed`,
with observed fixture signature/replay/recheck calls. It then submits the
candidate through the same public method, checks that no candidate authority
hook runs, compares the complete lane snapshot, and pops the unchanged original
record. Canonical and signer callback counts also check the original ordering.
These callbacks are explicit test fixtures; they do not authenticate a real
transaction.

The complete corpus is compared against both freshly emitted Direct and
Selfhost machine images. It includes full-width nonce, fee and resource values,
every original adapter error, simultaneous failures, all body-byte positions,
every fee bit, digest/signer mutations and deterministic mixed records.
Separate native controls cover malformed framing, corrupt private snapshots,
all truncated header lengths, exact output capacity and untouched buffer tails.
Their framing semantics have no corresponding Rust public wire API and are not
reported as original transaction behavior. Test output records actual native
invocation counts and exact original/native executable identities.

## Ordinary static caller integration

The current component is not selected by an ordinary Cargo feature. A static
caller must preserve the original lazy callback order, rather than eagerly
calling `canonical_signer_id`, `canonical_body` or `fee_limit` to fill a frame
that an earlier check would have rejected. The original methods permit mutable
views, so those calls are observable.

The next caller therefore needs explicit native digest, queued-identity and
body-policy phase entries. The Rust owner should perform each real adapter
callback only after the preceding native phase succeeds, retain its original
error, and create the immutable final snapshot after the original resource
checks. It then uses the native exact duplicate comparison/publication entry.
The existing queue, signature/replay/recheck hooks and reservation lifetime stay
with their actual owner. A selected static archive requires independent symbol,
source, machine-byte and complete original crate checks, followed by the
combined QoS/durable/typed feature profiles. Historical QoS and durable archive
manifests must retain their original source intervals.
