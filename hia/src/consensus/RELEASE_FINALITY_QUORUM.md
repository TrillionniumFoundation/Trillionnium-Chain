# Release Finality V2 typed committee policy

`release_finality_quorum.hepta` is the private M08 ordered-roster and quorum
stage of
[the retained release certificate reader](../../../trillionnium/crates/trnm-pon-node/src/release_finality.rs).
Call only with keys already decoded and admitted by the original strict Ed25519
point semantics. This component does not parse JSON, validate points, pin a
committee, bind a context, verify votes/signatures, or grant any release,
installation, finality or network authority. Its status is not a certificate
verdict and establishes no Node integration or production activation.

## Local ABI

`f0(readbuf input, mutbuf output, mutbuf scratch) -> u32` takes nonoverlapping
private buffers. Input is the eight ASCII bytes `RLFQ0001`, the fault bound and
quorum as two `u64le` words, then the contiguous 32-byte validated member keys.
The member count is derived from the exact input length, not a separately
trusted field. Output and scratch are unused, may be empty and remain unchanged.
The input is immutable.

| Status | Meaning |
| --- | --- |
| 0 | Ordered roster and quorum predicate succeeded |
| 1 | Invalid local frame length, alignment or magic |
| 16 | Original `Integer` for fault bound or quorum |
| 17 | Original `Committee` for count, ordering or quorum |

For `n` members the retained rule is `n > 3f && 2q > n + f && q <= n - f`.
The original uses wide arithmetic; HIA rejects the impossible `f >= n` and
`q > n` cases first, then computes the same relation over bounded integers.
Canonical lowercase hex order is exactly the lexicographic order of the
decoded fixed-width byte arrays, including matches that differ only at the
last byte. Equal keys are rejected. The bound of 32 members is the original
local development profile, not an externally attested operator count.

The differential test builds the original locked, default-feature Node library
and sends each typed committee through its actual public certificate reader.
A canonical empty context stops the original immediately after successful
committee admission; all integer/committee errors must still come from the
actual original stage. The HIA calls execute via both pinned native emitters.
Neither the test-only adapter nor the local HIA ABI is a network endpoint.
