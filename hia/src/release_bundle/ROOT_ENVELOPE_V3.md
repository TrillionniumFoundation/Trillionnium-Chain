# Original RootEnvelope V3 native codec

`root_envelope_v3.hepta` admits and serializes the complete original
`RootEnvelopeV3` value for Normal, Rotate, Revoke, Recover and PolicyChange.
Its single native call parses the embedded statement, both complete signature
vectors and their actual bytes. The statement uses the shared
[`root_statement_identity`](ROOT_SUCCESSOR_IDENTITY_V3.md) implementation;
the envelope owns no second statement parser or cryptographic hash core.

The original approval vector contains four signatures. Rotate, Recover and
PolicyChange require six successor-possession signatures; Normal and Revoke
require an empty successor vector. Each signer is a nonzero 64-byte identity,
and each signature value has exactly 4,627 or 29,792 bytes. The codec preserves
all signature bytes. Signature mathematics, signer enrollment, the two-family
quorum, possession verification and root authority remain with their actual
verifier and state owner.

## Two private entry modes

The immutable input begins with one mode byte followed by the original
`TRNM/RootRecovery/Envelope/v3\0` framing:

| Mode | Input interpretation | Successful native serialization |
| --- | --- | --- |
| `0` | The complete original canonical wire value. | Exact original bytes after all nested decoding and canonical-order checks. |
| `1` | A private framing adapter for typed values: canonical original statement bytes, then the two typed signature vectors in caller order, with the original field widths. | Complete original canonical bytes, with each vector independently sorted by unsigned signer identity. |

Mode 1 represents the typed inputs to the original encoder. Its framing is
local to this qualification entry; it introduces no signed or network domain.
The native insertion sort moves only private offset/length descriptors, then
copies each whole original signer/length/signature row into the final output.
Duplicate identities refuse. Unequal signature lengths and permutations
therefore cannot separate a signature from its signer or change its bytes.

The input can contain the full original 524,288-byte envelope extent, plus
the mode byte. The original 32,768-byte statement bound, all original release
intent part sizes, and both original signature widths are retained. No smaller
row, signature or statement profile replaces these bounds.

## Borrowed-buffer contract

`f0(input: readbuf, output: mutbuf, scratch: mutbuf) -> u32` requires separate
borrowed regions. If the input length is `N`, the output requires `N + 63`
bytes and private scratch requires 132,560 bytes. Success returns zero and
writes exactly:

1. The original 64-byte statement operation identity, computed by native HIA.
2. The complete original canonical envelope, of length `N - 1`.

Output and scratch tails are preserved. Failure publishes no output. Scratch
is private and may hold partial work or the staged statement identity after a
later refusal. The immutable input never changes.

The statement is copied once into a private HIA-owned buffer bounded by the
original statement limit. A second private buffer holds the 64-byte identity.
The existing statement entry admits these actual bytes, and both temporary
owners are released on success and every explicit failure path. Allocation
failure is a private refusal, not a successful empty result. No host parser,
host signature-order decision, precomputed statement digest or supplied
validation verdict enters the computation.

| Status | Meaning |
| --- | --- |
| `0` | Successful codec operation and complete output. |
| `1` | Original Codec refusal, including wrong vector counts, noncanonical decoder order, duplicate/zero signers, and invalid typed signature widths. |
| `2` | Original Policy refusal from the embedded statement. |
| `3` | Original Capacity refusal; an oversized decoder signature blob is distinguished from a typed encoder's invalid signature width. |
| `4`–`8` | The existing classified original roster errors from the embedded statement. |
| `9` | Original Context refusal. |
| `10` | Original Intent refusal. |
| `100` | Invalid private mode or overall private input extent. |
| `102` | Insufficient private output or scratch capacity. |
| `103` | Private allocation or computation failure. |

The original decoder first parses a whole signature group and then checks its
strict order. It delays nonzero-signer and typed signature-width checks until
both groups and the outer input have been exhausted. The typed encoder checks
approval validity before the possession vector. The native code retains this
difference. For example, a zero approval followed by an oversized possession
blob produces the original decoder Capacity error, while the equivalent typed
encoder input produces Codec at its approval check.

## Independent qualification

[`rust_root_envelope_reference.rs`](../../tests/rust_root_envelope_reference.rs)
links the unchanged, source-pinned original release and crypto crates. Its
decoder observations use the actual `RootEnvelopeV3::decode`, `encode` and
statement `operation_id`. The separate encoder adapter only frames typed
input fields without sorting them; the original `encode` supplies the expected
canonical bytes and refusal. It uses inert public values and never requests
signing or root-state application.

The native comparison covers all actions and release uses, every permutation
of four unequal-length approval records, six possession rotations, complete
release part limits, ten maximum-width signatures, unsigned signer ordering,
duplicate and zero identities, bad counts, wrong signature widths, truncation,
trailing bytes and overlapping failure conditions. Both Direct and Selfhost
machines must match complete bytes and exact status. Private capacity and
extent checks additionally require unchanged input/output/scratch and guard
tails. A changed signature is intentionally preserved as data by both codecs;
the test separately verifies that a changed statement changes its identity.

The completed differential contains 117 original observations, including 52
successful canonical outputs. Both native backends match every status and
every complete output. Each backend also executes nine private buffer/mode
refusals. These results qualify this finite codec suite; they do not replace
the independent mathematical signature verifier or the root-state owner.

After the repository preflight and pinned compiler/Rust setup, run:

```sh
python3 -B -m unittest hia.tests.test_root_envelope -v
```

This component supplies the complete envelope codec at the original value
boundary. Authenticated root-state transitions, freshness, replay custody,
revocation, persistence, runtime activation and production routing remain
separate integration obligations.
