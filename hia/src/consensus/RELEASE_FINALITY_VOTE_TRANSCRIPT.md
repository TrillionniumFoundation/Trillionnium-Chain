# Typed release-finality V2 vote transcript

The `release_finality_vote_transcript.hepta` component implements the exact
message applied by the
[retained release certificate reader](../../../trillionnium/crates/trnm-pon-node/src/release_finality.rs)
to an already shape-admitted typed vote body. It emits the original domain
`TRNM-RELEASE-FINALITY-V2\0` followed by the canonical JSON object, in sorted
key order: context, phase, value, view. Identifiers are lowercase 64-digit
hex; the view is unpadded canonical decimal. The output is not a digest.
The original network signature domain and stored schema are unchanged.

This boundary compares the typed context, statement and phase to expected
values supplied by the owning caller. It does not authenticate those
expectations, parse incoming JSON, check an enclosing certificate's body,
process votes or signer rosters, verify a signature, or grant release or
finality authority. Callers still need the retained trust and authority
checks. An output from this kernel does not authorize signing or installation.

## Private ABI

`f0(readbuf input, mutbuf output, mutbuf scratch) -> u32` takes exactly 152 bytes.

| Offset | Width | Field |
| --- | ---: | --- |
| 0 | 8 | ASCII `RLFV0001` |
| 8 | 1 | Actual phase: 0 availability; 1 commit |
| 9 | 1 | Owner-expected phase: same phase tags |
| 10 | 6 | Zero reserved bytes |
| 16 | 8 | View, unsigned little endian |
| 24 | 32 | Actual typed context identity |
| 56 | 32 | Actual typed statement identity |
| 88 | 32 | Owner-expected context identity |
| 120 | 32 | Owner-expected statement identity |

The original numeric check uses the **expected** phase: it first checks
`view < 2^63`, additionally requiring a nonzero commit view. Then the
original Certificate policy requires the matching phase and both identities
and permits only view zero for availability. Both identity fields are
already fixed-width typed values, so raw-JSON Digest and Shape errors
are outside this boundary.

Return status 0 publishes an unsigned two-byte little-endian message length
and then exactly that many canonical message bytes, preserving all the
remaining output. Status 1 is malformed local framing, 2 is output capacity
after typed checks, 16 is the original Integer refusal, and 17 is the
original Certificate refusal. All refusals preserve the entire output.
Scratch is unused and all inputs are immutable.

The differential builds an adapter after copying the complete original Rust
module byte-for-byte, uses its actual original `body`, `canonical` and
`PREFIX` and its actual locked dependencies, and compares both emitted HIA
artifacts. It also verifies two untouched original fixture signatures against
the native transcript with the original strict signature primitive.
