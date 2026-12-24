# Complete ILM3 coefficient derivation

This native HIA component implements the complete numerical model-rebuilding
step in the original
[`model_evolution_v5::derive`](../../../trillionnium/crates/trnm-mvcc-fee/src/model_evolution_v5.rs).
It applies the original ordered low-rank operations to all five 3-by-257
coefficient blocks: base, router, and the three existing expert slots. It also
updates the original three-bit nonempty expert mask. The output is one complete
7,758-byte canonical ILM3 model, suitable for the existing
[native model codec](INTEGER_MODEL_CODEC.md).

## Computation and publication

The private input contains the complete canonical ILF3 witness followed by the
complete canonical ILM3 parent. Its exact total extent determines the witness
length; no caller offsets or already-computed deltas are accepted. The existing
canonical ILF3 decoder checks all operations, dimensions, rank budget, target
ordering, factor ranges, and exact witness length. The existing model decoder
checks ILM3 geometry, expert mask, reserved bytes, all 3,855 coefficients, and
the family shared with the witness. Both decoders keep their original error
precedence and canonical implementations.

For each operation and each row-major coefficient, HIA computes the full rank-one
or rank-two product sum `B × A`, checks the original -32,767 to 32,767 delta
range, adds it to the actual parent coefficient, then checks that same model
range. It refuses an operation whose complete product is zero, even if its
individual factors are nonzero or the requested expert mask changes. With no
operations, a changed mask succeeds and an unchanged mask is the original
whole-model no-op. Strictly increasing targets prevent overlapping updates;
reading each target from the immutable parent therefore preserves the original
sequential semantics.

All parsing, numeric range, and no-op checks finish in a first pass before any
public write. A second pass copies the complete parent, changes the mask, and
writes the already-validated coefficients. Late errors, including the last
coefficient of the last operation, leave the entire output unchanged. The
minimum output extent is 7,758 bytes; any suffix is preserved. Input is immutable.
Scratch is unused and remains byte-identical, including a zero-length scratch
loan. Neither rank, factor limits, geometry, nor output capacity is widened.

Every admitted factor lies within the original signed i16 domain and rank is
at most two. Thus the largest absolute product sum is at most 2,147,352,578;
the checked i64 product, addition, and parent addition cannot overflow under
the admitted grammar. Cancellation is evaluated on the complete sum: the
individual products need not fit the delta range.

| Return code | Meaning |
| --- | --- |
| 0 | Complete canonical numerical candidate published |
| 11–14 | Original ILF3 length, version, canonicality, or limit refusal |
| 22–25 | Original ILM3 version, context, expert mask, or coefficient refusal |
| 31 | Original `EVOLUTION_DELTA_RANGE` |
| 32 | Original `EVOLUTION_MODEL_RANGE` |
| 33 | Original `EVOLUTION_NOOP_OPERATION` |
| 34 | Original `EVOLUTION_NOOP` |
| 100 | Private combined frame outside 8,000–9,566 bytes |
| 102 | Output shorter than 7,758 bytes |

## Independent original execution

The [test](../../tests/test_integer_evolution_derive.py) builds the complete
original `trnm-mvcc-fee` library and dependency graph with the repository's
unchanged Cargo lock and pinned Rust compiler. Its
[Rust fixture](../../tests/rust_integer_evolution_derive_reference.rs) calls the
real original installed development configuration, `bootstrap_state`,
`IntegerModelV2::decode_evolution`, and public `build_witness`. That last call
executes the original private `derive`, including its actual parent loading and
hash checking. No arithmetic is copied into the fixture, no visibility or
source overlay is applied, and fixture State is checked for mutation after
each original call.

Each accepted native model's complete content ID must equal the original
producer's `candidate_artifact`; both independently emitted HIA artifacts must
also produce identical complete model bytes. A separate native pipeline feeds
the actual candidate bytes into the existing ILM3 codec and checks the same
original content ID. Negative cases compare the original error category,
including zero products formed by cancellation, signed endpoints, a late
operation failure, graph-only changes, malformed canonical input, and error
precedence. The optional execution record binds original sources, actual
Cargo library artifacts, the compiled reference, and both native images.

```sh
python3 -B -m unittest -v hia.tests.test_integer_evolution_derive
```

## Authority remains with the original owner

This is numerical reconstruction from supplied bytes. The shared family check
does not authenticate the supplied parent or configuration. The native component
does not check the ILF3 `parent_ref`, `parent_artifact`, `candidate_artifact`,
`update_id`, `contribution_id`, or `components_root` commitments and does not use
`round` to authorize an update. An explicit boundary test changes each of these
fields while requiring identical numerical output. Grammar validation of these
opaque fields must never be described as verification of their authority.

The original comparison fixture supplies inert in-memory State rows whose
canonical storage structure is independently checked by the real original
parent loader. This is not authenticated Node state. Config/profile validation,
private parent custody, signed sender identity, normalized update and contribution
identities, evidence, source caps, independent evaluation, adoption, persistence,
and reorganization remain separate integration obligations. This component
neither retires the Rust M06 package nor grants a production or model-loop gate.
