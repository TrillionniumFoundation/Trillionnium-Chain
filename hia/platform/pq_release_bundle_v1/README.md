# Same-call V0 bundle acceptance bridge

This additive component connects full-count unsigned HIA to the existing native
rotation authority. The entry borrows that same authority exclusively, obtains
its actual current root, verifies the real callback quorum once, runs HIA state
admission and checkpoint construction, and updates the same inner authority.
The original rotation, recovery and current-query APIs remain unchanged.

The original method is `PqReleaseAuthorityV1::accept_bundle` in
[`pq_release.rs`](../../../trillionnium/crates/trnm-release-bundle/src/pq_release.rs),
with its private observation in
[`bundle_quorum.rs`](../../../trillionnium/crates/trnm-release-bundle/src/pq_release/bundle_quorum.rs).
The callback precedes owner clock, expiry, checkpoint, version and history checks.
Calling ordinary `accept` after a separately verified callback would evaluate
signatures twice and does not establish this continuation.

## Actual business and ownership boundary

Seven private phases execute real HIA: complete unsigned checks, stable role
identity, signature-set ordering and digest, metadata encoding, actual ML-DSA-65
equations for every supplied signature, state/checkpoint admission, and binding
guards. The final guard includes original outer role/content and missing-role
checks, callback identity/count/length/locator binding, and private same-call
quorum consumption. C17 handles typed borrows, actual-size allocations, byte
projection, phase sequencing, transport status mapping and state publication.
It does not calculate business digests, compare authorization identities, decide
signature counts or determine history membership. This is explicitly a mixed
HIA/native-glue boundary, not a pure-HIA owner claim.

The current NodeSoftware roster is copied from the actual validated root owned
by the same authority. It is not supplied as a second caller roster. The existing
HIA quorum primitive completes cheap signer checks before actual signature
equations. Its successful result stays internal to this synchronous call. The
private observation retains the root digest, canonical message and ordered copied
signature bytes. After state admission, HIA compares those against the same live
owner and borrowed metadata/signatures. No token, success flag, constructor or
reuse capability crosses the public ABI.

The original native owner stores unique role/content history in insertion order.
The private `pq_bundle_owned_state_v1.hepta` therefore scans the complete internal
history, including NodeSoftware entries after another role's entry. Original
history/event limits, state-check order and checkpoint transcript remain in HIA.
Its 64-byte private output contains checkpoint[32], a HIA-computed membership bit
at byte 32, and 31 zero bytes. The bridge performs no duplicate membership scan.
This projection comes only from the same live owner, never a public snapshot.
Its two checkpoint fields must agree. The private copy removes the shadow
snapshot's extra nonzero-anchor condition because the original acceptance method
requires checkpoint equality and defines no nonzero-checkpoint rule. Its source
binding identifies all four adapted functions and the remaining 27 unchanged
function bodies.

The unsigned scratch requirement follows the actual roster counts; the call
allocates its maximum with the existing 32,896-byte quorum workspace. History,
the current roster, ordered signatures and private consumption input use their
actual extents. The large bundle remains one stable borrow. All fallible work
and the complete result are ready before publishing owner changes.

## ABI and actual build states

[`pq_release_bundle_v1.h`](pq_release_bundle_v1.h) defines the synchronous entry.
The complete 248-byte success projection contains the 168-byte unsigned result
and the original role, version, content and resulting checkpoint. Refusal leaves
the authority and output unchanged. Existing original business error numbers are
separate from local allocation/argument/internal statuses. Live-handle and
exclusive-access obligations match the unchanged owner APIs.

`layout-pins.json` binds private offsets to unchanged exact original source bytes.
The builder checks those bytes, independently compiles all HIA phases and the
bridge, and retains actual compiler inputs/outputs. Static symbol binding must
preserve native instruction bytes. The bridge must import all seven HIA phases
and the actual owner-kind queries.

```sh
HIA_TOOLCHAIN_ROOT=/absolute/exact/hepta \
python -B hia/platform/pq_release_bundle_v1/build.py \
  --repository /absolute/original --backend selfhost \
  --compiler /absolute/exact/E3.elf --output /absolute/fresh/build
```

Without `--rotation-build`, the result is `NEW_OBJECTS_BUILT`. Supplying a real
unchanged original rotation-build directory verifies that dependency and links
the final shared image; a successful link reports `LINKED_NOT_EXECUTED`. Reused
dependencies are identified as reused. Neither build state claims an accepted
release or a completed original integration gate.

`observe_normal.py` separately exercises actual signed native behavior using
public deterministic fixture keys. Its retained ordinary observation contains
five new bundle acceptances, two existing ordinary acceptances, a genuine root
rotation replacing NodeSoftware keys, and recovery of all eight accepted events.
It includes an approved return to historical content, renewal of current content,
mixed-role insertion history, and a 257-row bundle after rotation. Complete
248-byte new results and public state agree with independent original transcript
framing and a separate existing native authority. Input bytes, allocation guards
and output tails remain unchanged. These observations execute real native
signatures; they are not execution of the original Rust crate.

The observer writes an input-only `corpus.json` with the full initial root and
pin, canonical typed metadata, exact public signature bytes, complete bundle
wires, root-rotation material and event ordering. Expected/actual output fields
remain in a separate result report, so a later original Rust observer need not
receive candidate answers as its input.

A fresh build of the complete original `pq-root-v3` crate has now replayed this
input-only corpus through its public APIs. The independent comparison matches
all five actual 248-byte bundle returns and all ten public states, including
rotation and the eight-event recovery. The two ordinary calls contribute public
state comparisons; their native return bytes were not captured. Exact source,
execution and comparison records are in the
[original API evidence](../../qualification/pq-release-bundle-v1/original-api-acc7/README.md).

The complete original crate test suite, full owner integration,
prepared-verifier work equivalence, allocation/panic parity, durability, Node
integration, service budgets, other targets, production and retirement remain
pending. This callback currently uses existing HIA quorum mathematics over the
same current public keys. The separate prepared-key implementation must complete
its own runtime and owner integration before it can supply this callback.
Successful acceptance grants no persistence or installation capability.
