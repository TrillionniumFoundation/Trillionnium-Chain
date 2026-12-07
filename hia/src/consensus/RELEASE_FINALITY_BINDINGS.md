# Typed Release Finality V2 context and statement binding

`release_finality_bindings.hepta` implements the typed context and statement
binding of the
[retained release-finality reader](../../../trillionnium/crates/trnm-pon-node/src/release_finality.rs).
It checks the already validated committee's independent facts against a
caller-pinned context, requires the presented typed context to equal that
pin, computes the context identity, checks that the statement names that
identity and meets the retention-height floor, and computes the statement
identity. Both hashes are SHA-256 over the exact original domain
`TRNM-RELEASE-FINALITY-V2\0` followed by canonical sorted JSON. The HIA
artifact emits the actual canonical numerics, lowercase digest hex, and
optional next-committee value; no host-supplied serialization, digest or
acceptance flag participates in these two derived identities.

The caller still owns canonical raw JSON admission, provenance for the
independent committee and context pins, the committee identity and
quorum validation, and the two original certificate phases. A successful
binding does not authenticate an arbitrary caller's pins, validate a
signature, combine certificate phases, or grant release/finality/activation
authority. This local typed frame changes no signed or stored schema.

## Fixed private interface

`f0(readbuf input, mutbuf output, mutbuf scratch) -> u32` uses exactly 576
immutable input bytes. Word fields are u64 little endian and hashes are
32 raw bytes.

| Offset | Width | Meaning |
| --- | ---: | --- |
| 0 | 8 | ASCII `RLFB0001` |
| 8 | 1 | Trusted context profile tag: 1 exact V2, 0 an incorrect profile |
| 9 | 1 | Presented context profile tag with the same values |
| 10 | 1 | Next-committee presence flag |
| 11 | 5 | Reserved zeros |
| 16 | 72 | Independently admitted committee genesis, identity and epoch |
| 88 | 144 | Independently pinned trusted context |
| 232 | 144 | Presented bundle context |
| 376 | 128 | Statement's context, model, evaluation, availability identities |
| 504 | 8 | Retention height |
| 512 | 32 | State root |
| 544 | 32 | Next-committee digest, ignored when absent |

Each context block contains genesis, committee, parent, parent model, epoch
and height in that order. Profile tag 0 cannot pass; it represents any
non-V2 profile without retaining arbitrary raw JSON content. Epoch is
unsigned and strictly below `2^63` and height is positive and strictly below
`2^63`. Retention height is no lower than the trusted context height
and remains strictly below `2^63`.

Status 0 writes the 32-byte context ID then the 32-byte statement ID. Status
1 rejects malformed local input, 2 insufficient output, 3 insufficient
scratch, 16 the original Integer error, 17 the original Context error, and
18 the original Statement error. All refusals preserve the entire output.
The 2304-byte scratch prefix may change only after the typed context is fully
admitted. Its suffix is untouched.

Qualification passes the typed values through the complete, unchanged
original Rust verifier using exact locked dependencies. A deliberately
missing first certificate halts after the original public path has checked
the preceding bindings; the original unmodified identity function yields
the two comparison identities. Both pinned emitters execute retained signed
fixture bindings, numeric edges, null/present commitments, trust-pin
negative and immutable-buffer controls. Certificate verification is tracked
separately.
