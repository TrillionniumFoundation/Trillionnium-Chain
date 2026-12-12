# Strict typed release-finality V2 vote check

The private `release_finality_vote_verify.hepta` component ports one nested
vote check in the
[retained release certificate reader](../../../trillionnium/crates/trnm-pon-node/src/release_finality.rs).
It validates the original typed body policy, checks equality to the already
validated enclosing body, looks up the signer in the typed roster, checks
the previous signer ordering, derives the exact original signed JSON
transcript in HIA, and runs the existing native strict Ed25519 equation.

The caller is responsible for canonical JSON parsing, roster shape,
cryptographic key and quorum validation, trusted pins and prior vote
admission. This kernel checks the roster is ordered and unique but does not
recompute its committee identity or authenticate those pins. A pass says
only that the supplied typed nested vote fits its supplied context and
signature. It is not an accepted certificate, a verified owner context,
a finality verdict, a vote cast, or any authority to deploy.

## Local ABI

`f0(readbuf input, mutbuf output, mutbuf scratch) -> u32` consumes exact bytes.
The output is always untouched. It checks frame and typed body/vote refusals
before scratch capacity; the first 140,800 scratch bytes are allowed to
change only during strict signature verification. The input and scratch
suffix remain unchanged.

| Offset | Width | Field |
| --- | ---: | --- |
| 0 | 8 | ASCII `RLFS0001` |
| 8 | 1 | Actual phase (0 availability, 1 commit) |
| 9 | 1 | Expected phase |
| 10 | 1 | Whether a previous verified signer precedes this vote |
| 11 | 5 | Reserved, zero |
| 16 | 8 | Actual view, u64 LE |
| 24 | 64 | Actual context and statement IDs, 32 bytes each |
| 88 | 64 | Expected context and statement IDs, 32 bytes each |
| 152 | 8 | Already admitted enclosing view, u64 LE |
| 160 | 32 | Decoded current signer |
| 192 | 32 | Decoded previous signer, ignored if absent |
| 224 | 64 | Decoded Ed25519 signature |
| 288 | 32–1024 | Prevalidated lexicographically ordered roster keys |

The signed prefix and canonical JSON encoding reuse the native transcript
helpers. SHA-512 hashes the original Ed25519 challenge bytes `R || A ||
message`. Point decoding rejects noncanonical encodings and weak points for
both public key and R; the scalar must be strictly below the group order.
The existing joint verification equation balances the original strict
verification result. Binary signature/key values are already decoded from
canonical original strings at this typed boundary.

| Status | Meaning |
| --- | --- |
| 0 | This typed vote passes the checked predicate |
| 1 | Malformed local ABI or non-increasing roster |
| 2 | Scratch capacity |
| 3 | Unexpected internal hash refusal |
| 16 | Original `Integer` |
| 17 | Original `Certificate` |
| 18 | Original `Vote` |
| 19 | Original `Signature` |

Qualification appends only a test harness to the complete byte-for-byte
original Rust module and invokes its original certificate path against both
native emitters. Retained signed fixture and test-only deterministic signatures
exercise both phases, valid predecessor votes, opposite role/body or context,
view boundaries, duplicate/reordered or absent signers, weak/noncanonical
points, altered signatures and scalar bounds. Fixture signatures or public
keys supplied to the harness carry no production identity.
