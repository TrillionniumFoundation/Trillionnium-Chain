# Native typed Release Finality V2 committee

`release_finality_committee.hepta` performs the complete typed committee stage
of the [retained release reader](../../../trillionnium/crates/trnm-pon-node/src/release_finality.rs).
It checks the original schema, integer range, roster size, canonical Ed25519
point decoding, small-order rejection, strictly increasing members and quorum
inequalities, then derives the committee identity with the existing HIA SHA-256
implementation. No host-provided admission flag, public-key verdict or
committee digest participates in the result.

The original public-key contract rejects noncanonical compressed encodings,
invalid points and all small-order points. It accepts valid nonweak mixed-order
points; this component preserves that distinction. Quorum arithmetic first
bounds `f < n` and `q <= n`, then checks `n > 3*f`, `2*q > n+f` and `q <= n-f`.
Those preliminary bounds do not exclude an admissible original committee and
keep the original wide-integer inequalities exact in the native u64 path.

Identity is SHA-256 over `TRNM-RELEASE-FINALITY-V2\0` followed by the complete
original canonical sorted JSON object. HIA emits every field name, decimal,
member key and separator. The supplied raw point encoding, without point
normalization, is preserved in the member identity.

## Private typed ABI

`f0(readbuf input, mutbuf output, mutbuf scratch) -> u32` delegates to
`rfm_validate` for explicit composition by another HIA component. Input is the
following header followed by complete 32-byte member keys in the supplied order.
All numbers are u64 little endian.

| Offset | Width | Meaning |
| --- | ---: | --- |
| 0 | 8 | ASCII `RLFM0001` |
| 8 | 8 | Schema tag: 1 exact V2 committee schema; 0 incorrect schema |
| 16 | 32 | Genesis digest |
| 48 | 8 | Epoch |
| 56 | 8 | Fault bound |
| 64 | 8 | Quorum |
| 72 | 32 × count | Complete committee member compressed Ed25519 keys |

Count is derived from the exact input extent and must be in 1–32. Epoch and
fault bound must be below `2^63`; quorum must be positive and below `2^63`.
A nonmultiple key extent, unknown schema tag or wrong magic is a local frame
error; tag 0 is the original Committee refusal. The tag does not express any
public-key or policy validation result.

On success, the first 88 output bytes contain genesis[32], computed committee
identity[32], epoch u64, quorum u64 and count u64. The first 72 bytes directly
supply the independently admitted committee facts for the existing typed
context/statement binding stage. Output beyond byte 88 is unchanged. Status
codes are 0 success, 1 malformed local frame, 2 short output, 3 short scratch,
16 original Integer and 17 original Committee. Every refusal leaves the entire
output unchanged.

Scratch must hold 140,800 bytes, the existing shared Ed25519 group extent. Its
suffix is unchanged. Schema, integer and roster-count refusals precede scratch
admission and leave scratch unchanged. Key checks may mutate scratch before a
later refusal. After key admission, canonical JSON is staged from byte 1536,
and shared SHA-256 uses its existing work offsets and digest slot at 1280.

This is a typed value validator, not a trusted committee discovery mechanism.
A caller must hold the correct independently trusted committee and context.
Raw JSON field shapes, lexical parsing, trust provenance, full certificate
phases, durable Node ownership and production activation remain separate
obligations. This local input frame changes no signed or stored wire schema.

## Qualification

The differential adapter is appended to the complete unchanged original Rust
reader, marshals typed fields into its canonical JSON, and invokes its public
`verify_certificate` path. An intentionally empty trusted context stops the
original immediately after complete committee admission; the original private
identity function supplies the expected digest. The adapter implements no
committee policy or elliptic-curve acceptance logic.

The suite checks both native emitters against original-generated keys, the
retained signed fixture's committee, all roster sizes through 33, quorum and
integer edges, every noncanonical y tail with both sign bits, both negative
zero encodings, all eight torsion points, accepted mixed-order points, arbitrary
compressed points, decimal boundaries, order/duplicates and ABI refusal
atomicity. It preserves the entire immutable input and every output/scratch
suffix in each call.
