# Release Finality V2 raw envelope spans

[release_finality_bundle_spans.hepta](release_finality_bundle_spans.hepta)
admits the exact outer four-field order and object delimiters for the
[original V2 finality reader](../../../trillionnium/crates/trnm-pon-node/src/release_finality.rs).
It returns four pairs of little-endian u32 offsets and lengths in a 32-byte
output for availability, commit, context and statement on the same raw loan.
It never parses to mutable JSON or normalizes signed bytes.

Input is privately bounded to 32,768 bytes. Even 32 accepted votes per phase
with all fixed-width hexadecimal and maximal decimal digits fit that bound;
the original generic input cap is unchanged. The span scanner understands
object nesting and quote state. It rejects whitespace, escapes and non-ASCII
bytes outside the supported canonical V2 lexical projection. Each selected
object must still pass its own exact native decoder and typed checks. A span
success is not any form of JSON acceptance, signature evidence, or trust.
Scratch/output need 32 bytes each; refusal preserves output. Status 101 is
private framing and 102 capacity. An SSA collision was corrected before tests.

The [raw orchestration test](../../tests/test_release_finality_raw_pipeline.py)
uses the original retained three raw inputs and compares the original Rust
public verifier against actual native projection, key gate, committee digest,
context/statement bindings and both raw-to-typed certificate verifiers. Test
Python only marshals exact native result spans and constant frame fields.
Negative controls reject altered signature, noncanonical input and wrong
independent context. This is not one native runtime owner or live Node wiring.

The current integration uses one linked native committee admission call for
the identity, and the native phase-frame assembler for the verified typed
certificate frames. No host-calculated committee ID or phase frame is used.
