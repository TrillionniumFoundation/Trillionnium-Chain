# ILM3 parent, candidate, update, and contribution value bindings

This component rebuilds an integer-evolution candidate from the complete supplied
parent and factors, recomputes its original content and identity hashes, and
checks the corresponding ILF3 fields. It binds these values to an explicit
caller-supplied context. The context is not an authenticated State owner or a
proof that the supplied parent is the live chain parent.

The implementation reuses the complete
[native coefficient derivation](INTEGER_EVOLUTION_DERIVE.md), the canonical
ILF3/ILM3 decoders, and the existing native streaming SHA-256 implementation.
There is one implementation of the coefficient calculation. Hashes are computed
from the actual canonical parent and newly rebuilt candidate bytes; declared
artifact or update hashes are used only for comparison.

## Private EVCB0001 frame

Input is the complete canonical ILF3 witness, the complete 7,758-byte canonical
ILM3 parent, and this fixed 168-byte local context:

| Context offset | Bytes | Value |
| --- | --- | --- |
| 0 | 8 | `EVCB0001` |
| 8 | 32 | Network domain |
| 40 | 32 | Parameters domain |
| 72 | 32 | Model family |
| 104 | 32 | Caller-pinned current parent reference |
| 136 | 32 | Sender |

The exact combined input extent must be 8,168–9,734 bytes. The final fixed
sections determine the exact ILF3 length, which must independently pass the
original canonical decoder. No optional trailing bytes, offsets, caller-computed
deltas, candidate bytes, or native-success flags are accepted. `EVCB0001` is a
new private composition frame; no original signed domain or stored schema changes.

The successful output is exactly 7,886 bytes:

| Output offset | Bytes | Computed value |
| --- | --- | --- |
| 0 | 32 | Parent content ID |
| 32 | 32 | Candidate content ID |
| 64 | 32 | Normalized update ID |
| 96 | 32 | Sender contribution ID |
| 128 | 7,758 | Complete canonical candidate ILM3 |

The output suffix and input never change. Every refusal preserves the entire
public output. Scratch requires 9,200 bytes and its suffix is preserved. Scratch
may change after parent hashing begins, including when a later value binding or
numeric check refuses. Short-capacity refusals occur before any scratch write.

## Computation from actual bytes

First, HIA validates the original witness grammar, compares its family with the
supplied context, validates the complete parent against that family, and compares
the witness parent reference with the context reference. It then computes the
original parent content ID from the full ILM3 bytes and checks `parent_artifact`.
Only after this parent binding does it execute all the original low-rank numeric
checks. It stages the complete rebuilt model privately, computes its content ID,
and derives the remaining identities with the unchanged PON hash framing.

The normalized update domain is `integer-linear-model-update-v3`, with these
seven ordered parts: network, parameters, family, parent reference, recomputed
parent content ID, round as LE64, and the complete rebuilt candidate ILM3.
Equivalent factor bases and ranks that produce the same model therefore retain
the same normalized update. The sender and allocation root do not enter it.

The contribution domain is `integer-evolution-contribution-v3`, with nine ordered
parts: network, parameters, sender, family, parent reference, recomputed parent
content ID, recomputed candidate content ID, recomputed update ID, and round as
LE64. The allocation root remains excluded to preserve the original self-leaf
circularity boundary. HIA compares the three computed candidate/update/contribution
IDs with the witness only after all computations finish, then publishes the
complete result atomically.

The original hash framing remains `TRNM-PON1\0`, the LE16 domain length and
domain bytes, followed by each part's LE32 length and exact bytes. Every model ID
uses the original `integer-linear-model-artifact-v3` domain. Streaming preserves
all supplied domain bytes and the full round, including zero and u64::MAX.

## Refusal order and limits

| Code | Meaning |
| --- | --- |
| 0 | All local value bindings match the actual rebuilt result |
| 11–14 | Original ILF3 length, version, canonicality, or limit refusal |
| 22–25 | Original ILM3 version, context, mask, or coefficient refusal |
| 31–34 | Original delta range, model range, operation no-op, or model no-op |
| 40 | Witness family differs from the supplied context family |
| 41 | Supplied parent reference or recomputed parent content ID differs |
| 42 | Computed candidate, update, or contribution ID differs |
| 100 | Malformed private context tag or combined extent |
| 102 | Insufficient output or scratch capacity |
| 103 | Native hash operation failed; no fallback |

Codes 40–42 are local composition codes corresponding to the original family,
parent, and computed-hash predicates. They are not a claim that the whole
original `admit` method ran. In this raw-byte composition, canonical witness
decoding necessarily precedes the typed family check; parent decoding precedes
reference comparison; capacity checks precede hashing. Parent artifact binding
precedes numeric errors, while computed candidate/update/contribution binding
follows them. Tests cover these boundaries and preserve late-error output
atomicity. No original factor, rank, geometry, or compiler bound is increased.

## Complete original producer comparison

The [tests](../../tests/test_integer_evolution_binding.py) compile and link the
complete unchanged original M06 library and its locked dependencies with the
pinned Rust compiler. The
[reference fixture](../../tests/rust_integer_evolution_binding_reference.rs)
uses the original installed development configuration, canonical decoders,
`build_witness`, and public `contribution_id`. The original private `derive`
and actual parent loader compute the expected model and identities. There is no
source overlay, copied numeric loop, or copied hash implementation.

The fixture creates inert State rows containing the actual parent bytes. The
original parent loader independently validates those rows, complete chunks,
family, and content ID. Network, parameter, sender, and parent-reference domain
variations are explicit fixture inputs. The local reference comparison wraps
the full original producer with the documented input-binding predicates; it
does not claim to execute signed transaction admission or a live State owner.

Both native emitters must reproduce all four original identities and identical
complete candidate bytes. Controls cover equivalent rank-one/rank-two factors,
allocation-root exclusion, author and round separation, network/parameter
domains, every byte of the four declared identities, changed parent bytes,
caller-context mismatches, source-error precedence, and exact capacities. A
separate check feeds the same raw numeric input to the prior native derivation
and compares its entire model with this module's actual staged result.

```sh
python3 -B -m unittest -v hia.tests.test_integer_evolution_binding
```

## Remaining authority boundary

Replacing the parent, context reference, and all consistently recomputed witness
identities produces another valid value tuple. An explicit test requires this
behavior. It demonstrates consistency of supplied values; it does not establish
which tuple is authorized by the Node. No declared hash is accepted as evidence
for missing parent or candidate bytes.

Private State ownership, installed-profile authority, authenticated sender,
height-to-round admission, duplicate-update storage, evidence, independent
evaluation, adoption, persistent commit, rollback floors, and reorganization
remain separate integration requirements. Allocation-root verification remains
with its original settlement/admission path. A successful result does not grant
transaction acceptance, model quality, work credit, reward, package retirement,
or a whole-project production gate.
