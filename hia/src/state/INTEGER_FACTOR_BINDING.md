# Complete native ILF2 derivation caller

This component executes the value computation of original
[`integer_factor_candidate_v2::derive`](../../../trillionnium/crates/trnm-mvcc-fee/src/integer_factor_candidate_v2.rs)
from a complete canonical parent and complete raw factor witness. It constructs
the original canonical adapter JSON itself, invokes the existing complete
[integer-linear verifier](../verification/INTEGER_LINEAR_VERIFY.md), and keeps
the actual checked result in a private owned buffer until it finishes the
model and identity computation.

The public input has no checked-result buffer, delta, fingerprint, work count,
validity bit, candidate model or caller-supplied verifier-success flag. The
parent artifact, candidate artifact, normalized update and contribution hashes
in ILF2 are comparison targets. All four are independently recomputed from the
actual canonical parent and the actual native result.

The context is supplied by the caller. It does not authenticate an installed
profile, a live parent, the sender or a State owner. This is a complete native
caller for the bounded value relation; the ordinary Node still uses its
original runtime and ownership paths.

## Private FDCB0001 frame

The input is `canonical ILF2 || canonical ILM2 || context`. ILF2 is exactly
762 or 1,282 bytes under its original rank-one/rank-two grammar. The parent is
the complete 7,756-byte ILM2 model. The trailing context is exactly 168 bytes:

| Context offset | Bytes | Meaning |
| --- | --- | --- |
| 0 | 8 | `FDCB0001` |
| 8 | 32 | Network domain |
| 40 | 32 | Parameters domain |
| 72 | 32 | Family |
| 104 | 32 | Caller-pinned current parent reference |
| 136 | 32 | Sender |

The complete input must fit the exact 8,686–9,206-byte envelope and its derived
ILF2 prefix must pass the original canonical decoder. There are no optional
extensions or trailing bytes. This is a fresh private composition frame, with
no change to original signed domains or stored schemas.

On success, the result is exactly 9,426 bytes:

| Output offset | Bytes | Actual native value |
| --- | --- | --- |
| 0 | 32 | Parent content ID |
| 32 | 32 | Candidate content ID |
| 64 | 32 | Normalized function update ID |
| 96 | 32 | Sender contribution ID |
| 128 | 1,542 | All 771 normal coordinates as row-major signed LE16 |
| 1,670 | 7,756 | Complete rebuilt canonical ILM2 |

Every refusal leaves the public output unchanged. Successful output suffixes,
all input bytes and scratch bytes beyond 40,000 remain unchanged. Scratch can
change after parent hashing starts, including on a late refusal. Capacity
checks precede any scratch write or private allocation.

## Native verification and result custody

HIA first validates ILF2, checks the supplied family and parent reference,
decodes the full parent, and recomputes its original v2 content ID. The witness
parent ID must match before any factor calculation proceeds.

The caller then constructs an exact private ILV1 request. Its original v1
family comes from the shared context implementation; its parent ID comes from
the newly computed parent hash; its slot comes from the canonical witness.
The multiplication budget is the original `ROWS * COLUMNS * 2`, or 1,542.
HIA constructs the contract ID and writes every signed factor into the exact
original ordered `A`, `B`, `contract`, `schema` JSON. It measures decimal widths
before allocating the exact request extent. No host JSON serializer runs.

The shared verifier's `ilv_context`, `ilv_parse`, `ilv_multiply` and
`ilv_finish` execute in their original order. These are the same functions
called by the independent complete verifier entry. Its complete parser,
rank-specific budget, coordinate bounds, artifact hash, canonical normal
report and fingerprint all execute; none is substituted with a caller claim.
The private ILV1 header is constructed internally with exact reserved bytes.

Only a successful verifier result can reach `ifc_apply`. The checked output
is a newly allocated HIA-owned buffer, not an exported handle or an incoming
parameter. HIA reads its actual 771 signed coordinates, emits the normal LE16
bytes, checks the original all-zero no-op predicate, and adds them to exactly
one delta slot in the copied parent. The unchanged original model range is
`[-32767,32767]`. Base, router and other delta slots remain the original bytes.
The candidate ID is then recomputed and compared with the original parent ID
for the original final no-op predicate.

The implementation uses two private `buffer.try_new` allocations: an exact
748–3,870-byte generated request and an 8,823-byte checked-result buffer. All
ordinary success and refusal paths drop both owners. An allocation failure
returns local status 104. The emitted shared artifact uses the compiler's
ordinary `calloc`/`free` allocation imports; it has no Rust, Python or external
verification call at runtime. These imports are allocation services and do not
perform the model computation.

## Unchanged v2 identities

All hashes retain the original framing: `TRNM-PON1\0`, LE16 domain length,
the exact domain, and each ordered part with its LE32 length and complete bytes.
Model IDs use `integer-linear-model-artifact-v2` over the complete ILM2 bytes.

The normalized update domain is `integer-linear-function-update-v2`, with
ten parts in this exact order:

1. Network.
2. Parameters.
3. Family.
4. Current parent reference.
5. Recomputed parent content ID.
6. Round as LE64.
7. Slot as one byte.
8. Scale 1,024 as LE16.
9. The exact original `exact-i16-BA-add-delta-scale1024-v2` bytes.
10. All 771 newly computed normal coordinates as row-major signed LE16.

Equivalent factor bases and ranks therefore preserve the normalized function
identity. The contribution domain is `integer-factor-contribution-v2`, with
network, parameters, sender, family, parent reference, recomputed parent ID,
recomputed candidate ID, recomputed update ID, components root and round as
LE64. The components root is included in this original v2 contribution domain.
Tests distinguish this from the separate v3 evolution identity, where that
root is excluded.

The final candidate, update and contribution IDs must all match the witness.
Only after those comparisons does HIA publish the four identities, complete
normal coordinates and complete candidate model.

## Refusals and precedence

| Code | Meaning |
| --- | --- |
| 0 | Complete value computation and all witness bindings succeeded |
| 11–14 | Original ILF2 length, version, canonicality or limit refusal |
| 22, 23, 25 | Original ILM2 version, context or coefficient refusal |
| 31 | Original `FACTOR_ARITHMETIC` from the complete verifier |
| 32 | Original `FACTOR_MODEL_RANGE` |
| 33 | Original `FACTOR_NOOP` |
| 40 | Witness family differs from supplied context family |
| 41 | Parent reference or recomputed parent content ID differs |
| 42 | Computed candidate, update or contribution ID differs |
| 100 | Private frame tag or extent refusal |
| 102 | Output or scratch capacity refusal |
| 103 | Internal native hash or generated-adapter inconsistency; no fallback |
| 104 | Explicit private allocation failure |

Codes 40–42 are local mappings of the original family, parent and computed-hash
predicates. This raw-byte wrapper decodes ILF2 before comparing typed family
values, decodes the complete parent before reference comparison, and reserves
the outer output/work capacity before computing its hash. These are explicit
composition preconditions. The original parent binding still precedes numeric
errors; the complete verifier precedes the no-op and model-range checks;
candidate/update/contribution binding follows the full calculation.

The original defensive `FACTOR_RANGE` conversion/overflow path cannot occur
after the same verified delta bound and same model coefficient bound. No
factor, rank, coordinate, work-budget or compiler bound is widened here.

## Full original reference

The [differential](../../tests/test_integer_factor_binding.py) builds the entire
unchanged original M06 Cargo library and its locked dependency graph with the
pinned Rust compiler. The
[reference fixture](../../tests/rust_integer_factor_binding_reference.rs)
calls the actual installed v2 development configuration, public
`build_witness`, public `admit` and public `contribution_id`. No source overlay,
extracted arithmetic, copied model-update loop or copied hash function is used.

The fixture gives the original trait implementation a real inert
`BTreeMap<String, Value>` with canonical model metadata/chunks and a current
parent release. It runs admission on a distinct clone and verifies that the
producer's original State remains unchanged. The expected normal coordinates
come from the three rows written by actual `admit`; the expected candidate
comes from the actual model chunks it stores. The original decoder verifies
the resulting model and content ID. Both HIA emitters must match every byte
of all 9,426 output bytes.

The fixture uses the original public-evaluation v1 policy paired with the v2
factor profile. It explicitly sets an inert one-block round period so the real
public admission predicate can exercise every u64 round using `height = round`.
Network, parameter, sender and reference variations are also explicit local
fixture inputs. These fixtures do not certify an installed live profile or
height-to-round policy. The first development attempt with the incompatible
quorum policy was rejected by the original constructor and is retained as a
failed observation, with no parity claim from that attempt.

Controls cover all slots and ranks, signed random parents, large intermediate
cancellation, exact positive/negative model limits, the last coordinate,
equivalent bases/ranks, sender/round/domain separation, components-root binding,
all bytes of the four declared identities, actual parent/context changes,
original numeric error order, exact capacities and output canaries.

```sh
python3 -B -m unittest -v hia.tests.test_integer_factor_binding
```

## Remaining integration

Replacing the complete parent, reference and all consistently recomputed
witness identities yields another valid value tuple. An explicit test requires
that behavior. It does not identify the tuple owned by the Node.

Real State selection, authenticated installed profile and sender, height/round
admission, duplicate-update records, normal-row storage ownership, persistent
commit, evaluation, adoption, reward and reorganization remain separate.
The original package and its retained tests remain. Native success does not
confer transaction admission, work credit, model quality, economic authority,
package retirement or a whole-project production gate.
