# One-call raw Release Finality V2 committee verification

`release_finality_committee_wire.hepta` accepts the original canonical committee
JSON bytes and returns the complete checked committee value in one HIA call.
It composes the existing [canonical JSON parser](RELEASE_FINALITY_COMMITTEE_JSON.md)
with the [complete typed committee verifier](RELEASE_FINALITY_COMMITTEE.md).
There is one canonical grammar implementation and one set of cryptographic
helpers. The host supplies raw bytes and empty result/work buffers; it cannot
supply parsed fields, a key-acceptance verdict or a precomputed identity.

HIA first calls `rcr_parse` into a private 1088-byte owner. It then moves the
parser's complete `RLFI0001` fields into the existing `RLFM0001` layout, derives
the exact 1–32-member extent, and invokes `rfm_validate` over a private immutable
loan of that exact frame. The original keys, ordering, quorum and identity are
checked by the existing typed component. All temporary owners are dropped on
success and refusal, including either allocation failure.

The raw acceptance grammar is the original sorted six-field ASCII JSON:
`epoch`, `fault_bound`, `genesis`, `members`, `quorum`, `schema`. It requires
canonical unsigned decimal below `2^63`, fixed-width lowercase hexadecimal,
1–32 keys, exact punctuation, the original schema string and exact end of input.
It does not normalize whitespace, escaped names or values, duplicate fields,
extra fields, numeric lexical forms, trailing content or non-ASCII strings.
Lexical parsing alone does not admit a committee: the subsequent native
verifier still checks curve points, small-order rejection, ordering and quorum.

## Interface and ownership

`f0(readbuf input, mutbuf output, mutbuf scratch) -> u32` directly consumes the
complete original committee JSON, without a local envelope. The original raw
input limit of 2,097,152 bytes is retained. Scratch requires 140,800 bytes.
Success writes the same 88-byte value as the typed entry:

| Output offset | Width | Meaning |
| --- | ---: | --- |
| 0 | 32 | Genesis |
| 32 | 32 | Natively derived committee identity |
| 64 | 8 | Epoch, little endian |
| 72 | 8 | Quorum, little endian |
| 80 | 8 | Member count, little endian |

The remaining output and scratch suffixes are unchanged. Every refusal leaves
the entire output unchanged. Parsing uses only private buffers, so a grammar
refusal leaves all external scratch unchanged as well. A later key or quorum
refusal may change the declared scratch prefix.

Status codes are 0 success, 1 local raw admission refusal, 2 short output,
3 short scratch, 4 allocation failure, 16 typed Integer and 17 typed Committee.
Code 1 intentionally does not claim to reproduce the original distinctions
between JSON Canonical, Shape, Digest and Integer errors. The acceptance set
and successful result are compared with the complete original public verifier.
The original per-case rejection categories remain visible in qualification.
The entry checks nonempty/original size, then output and scratch capacity,
then performs native parsing and verification.

For composition, `rfw_parse(raw, typed_output)` emits only the exact typed frame
and returns `(status, extent)`. It requires a 1096-byte destination, owns its
parser scratch privately and preserves its destination on refusal. It does
not itself perform key or quorum checks. `rfw_parse_span` applies the same
projection to an explicitly bounded span in a larger immutable request. The
fixed v8 toolchain has no borrowed subview operation, so this adapter makes an
owned copy of exactly that span before calling the same parser. It checks the
original size limit and never reads adjacent request fields as committee bytes.
The full wire entry calls `rfw_parse` and then completes `rfm_validate` before
publishing anything.

## Qualification boundary

The test adapter is appended to the unchanged original Rust release reader.
It gives the public verifier a well-shaped context with an intentionally wrong
profile, so the original `Context` refusal is a unique observation that the
complete committee stage succeeded. A malformed committee's `Shape` refusal
cannot be mistaken for admission. Only after that original public check does
the adapter use the original identity function and checked fields for the
88-byte expected value.

Tests compare both native emitters with the raw retained fixture, the complete
typed semantic corpus represented as raw JSON, invalid root/field types,
missing/extra/duplicate fields, noncanonical numbers and hex, escapes, Unicode,
every fixture truncation, whitespace at every position and trailing data. The
original 2 MiB and over-limit refusal controls execute on the selfhost byte ABI;
the generic direct test wrapper has a separate 1 MiB input limit. A successful
component observation does not establish trusted committee discovery, a raw
full-bundle verifier, durable Node authority or production activation.
