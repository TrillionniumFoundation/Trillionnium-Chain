# Single-entry typed Release Finality V2 verification

`release_finality_bundle.hepta` executes the retained Release Finality V2
committee admission, context and statement binding, availability certificate,
and commit certificate in one HIA invocation. The entry derives the committee,
context, and statement identities from the actual typed values, applies the
original canonical domain, and verifies the original strict Ed25519 signatures.
The externally visible result is published only after both certificates pass.

This is the typed, bounded computation behind the retained
[Rust reader](../../../trillionnium/crates/trnm-pon-node/src/release_finality.rs).
The caller must obtain the committee and context pins independently of the
untrusted bundle. Those pins are carried beside the presented fields in the
private input below; proximity in a buffer does not establish their provenance.
The [raw entry](RELEASE_FINALITY_BUNDLE_WIRE.md) adds canonical JSON admission.
Input custody, live Node integration, vote/lock
ownership, storage, and activation remain separate obligations. Success carries
the same statement facts as the retained reader. It does not establish model
quality, retention, installation permission, independent committee operators,
or production finality.

## Composition and publication

The formal component manifest imports `rfm_validate`, `rfb_bind` and
`rfc_verify_phase`, together with their explicitly selected canonical helpers.
`rfb_bind` and `rfc_verify_phase` are the original component entry bodies with a
named callable entry; their existing `f0` interfaces remain thin HIA wrappers.
There is no host-language success decision or alternate hash/signature route.

1. The entry copies the committee frame from the immutable loan into a private
   owned buffer and runs the full committee validator. Its native result contains
   the committee identity, genesis, epoch, quorum, and roster length.
2. It constructs the existing binding frame in private memory, using the actual
   committee result. The context and statement identities are computed by the
   binding component, including the trusted-context comparison and retention
   height floor.
3. It constructs the availability certificate frame in private memory. The
   expected phase, both expected identities, quorum, and member count come from
   native results; the roster comes from the same admitted immutable committee.
4. It repeats that construction and verification for the commit certificate.
   Availability failure wins over any later commit failure, as in the original.
5. It copies the complete 120-byte result to the external output and releases
   both remaining private result buffers.

The external output is never used as intermediate state. All refusal paths
leave it unchanged, including a late invalid commit signature. Child component
results and frame construction remain private. Every allocation failure drops
the returned owner and any already-created owners. The scratch prefix may change
after admission begins; bytes beyond the declared 140,800-byte working extent
remain unchanged.

## Private input

`f0(readbuf input, mutbuf output, mutbuf scratch) -> u32` accepts the following
local frame. All word fields are little-endian u64. Hashes and keys are raw
32-byte values; signatures are raw 64-byte values. This transport changes no
signed domain or stored schema.

| Offset | Bytes | Field |
| --- | ---: | --- |
| 0 | 8 | ASCII `RLFU0001` |
| 8 | 8 | Committee-frame byte length `m` |
| 16 | 8 | Availability vote count `a` |
| 24 | 8 | Commit vote count `c` |
| 32 | 1 | Trusted context profile tag: 1 for exact V2, 0 for incorrect profile |
| 33 | 1 | Presented context profile tag with the same values |
| 34 | 1 | Next-committee presence tag, 0 or 1 |
| 35 | 13 | Reserved zeros |
| 48 | `m` | Complete [committee frame](RELEASE_FINALITY_COMMITTEE.md) |
| `48+m` | 144 | Independently pinned trusted context |
| `192+m` | 144 | Presented bundle context |
| `336+m` | 200 | Statement fields |
| `536+m` | `80+176a` | Availability body and votes |
| `616+m+176a` | `80+176c` | Commit body and votes |

Each context is `genesis[32], committee[32], parent[32], parent_model[32],
epoch:u64, height:u64`. The statement is `context[32], model[32], evaluation[32],
availability[32], retention_height:u64, state_root[32], next_committee[32]`.
The final 32 bytes are ignored when the presence tag is zero, matching the
existing binding contract.

Each certificate body is `phase:u64, view:u64, context[32], value[32]`.
Phase 0 is availability and phase 1 is commit. Each vote is that full 80-byte
body followed by `signer[32], signature[64]`. The actual nested body remains in
the input and is independently checked; it is never replaced with the enclosing
body. Votes and members retain their original ordering requirements.

The committee frame length is 72 through 1,096 bytes in steps of 32. Counts
`a` and `c` are at most 32. The exact input length must be
`696 + m + 176(a+c)` (768 through 13,056 bytes). Zero members and zero votes
are representable and receive the applicable original semantic refusal.
An incorrect local phase tag cannot inject the private expected-phase flag.

The input contains no caller-provided acceptance flag, precomputed replacement
identity, copied expected certificate identity, duplicated roster, or duplicated
quorum. The statement's own context commitment and the signed bodies' actual
commitments are original protocol data and must equal the native derivations.

## Output and statuses

The output requires at least 120 bytes. Success writes exactly:

| Offset | Bytes | Result |
| --- | ---: | --- |
| 0 | 32 | Derived committee identity |
| 32 | 32 | Derived context identity |
| 64 | 32 | Derived statement identity |
| 96 | 8 | Commit view |
| 104 | 8 | Availability signer count |
| 112 | 8 | Commit signer count |

The output suffix is preserved. Scratch requires at least 140,800 bytes; the
same prefix is reused sequentially by the original computation components.

| Status | Meaning |
| ---: | --- |
| 0 | Complete typed bundle verified |
| 1 | Malformed local frame or phase tag |
| 2 | Insufficient external output |
| 3 | Insufficient scratch |
| 4 | Private buffer allocation refused |
| 5 | Internal cryptographic component contract refused |
| 16 | Original Integer error |
| 17 | Original Committee error |
| 18 | Original Context error |
| 19 | Original Statement error |
| 20 | Original Certificate error |
| 21 | Original Vote error |
| 22 | Original Signature error |

Outer framing and output/scratch capacity are local preconditions checked before
the original semantic sequence. The full original semantic refusal order is
preserved within a well-formed frame with sufficient buffers.

## Qualification

The dedicated test compiles the complete unchanged retained Rust reader with
its exact locked dependencies and appends a test-only typed marshaling adapter.
The adapter calls its actual `verify_certificate` function. It also creates
fresh signatures from explicit public test seeds for maximum 32-member,
exact-quorum, single-member, full-width numeric, and optional next-committee
cases. Test fixtures confer no authority.

Both pinned backends execute every complete native request through `f0`.
Controls cover mismatched trusted and presented contexts, changed statements,
each enclosing/nested certificate role and identity, signature failures at both
ends of each phase, vote order and duplication, spliced independently signed
commits, and failures across the original phase order. Local controls cover
length/count overflow, reserved bytes, attempted phase-flag injection, exact
capacity, short buffers, and unchanged output on refusal.

Run the dedicated qualification with the locked HIA compiler and Rust 1.95.0
environment:

```bash
python3 -B -m unittest -v hia.tests.test_release_finality_bundle
```

Run the existing binding and certificate suites after changing their callable
entries. The local typed result does not close any of the repository's whole
chain readiness or package-retirement gates.
