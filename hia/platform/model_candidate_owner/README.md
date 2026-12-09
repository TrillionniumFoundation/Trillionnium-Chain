# Native candidate stage in one private State/View owner

This component executes the contiguous candidate prefix of the original tag 24
handler and the real model admission operation in the same native process and
private owner heap. Its successful operation is named `candidate.stage`.
Success means that parent/candidate model checks passed and model chunks,
metadata, and the function-update record were written by that stage. It returns
the original typed contribution value at that intermediate point.

The subsequent empirical evidence admission, public evaluation freeze,
evaluator-generation pinning, and final `contribution:` insertion have not run.
The stage does not authenticate an envelope, construct an installed Config,
charge fees, or establish outer transaction atomicity. A caller that chooses a
State observes the stage's model mutations immediately. A caller that chooses
a View retains them in that View's writes and must separately take/apply/drop
the resulting Patch. A stage result is not a complete accepted tag 24 command.

## Exact original order and ownership

The boundary is the `24 =>` arm in
`trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs`, from
`EvolutionWitnessV3::decode` through `model_evolution_v5::admit`, before
`model_evidence_v3::admit`.

1. Decode the entire witness; all original wire errors become `EVOLUTION_ENCODING`.
2. Read `model:current` through the actual private State/View and require a string.
3. Scan the complete ordered `contribution:` prefix and apply the history limit.
4. Apply the original `active_candidate` rules to every history row in order.
   Preserve missing fields, typed numbers, short-circuit order, and checked
   lifetime arithmetic. A later malformed row still precedes the active limit.
5. Apply the active limit, then point-read the contribution key for duplication.
6. Execute the original model admission sequence, including its round/family,
   parent/model loads, derived hashes, stored-update equality, collisions,
   duplicate function update, and model/update writes.

View point observations and the first complete prefix snapshot survive semantic
refusals. A refusal preserves State contents and existing View writes. Successful
candidate mutation leaves the final contribution key absent. Unknown Value
fields, non-ASCII strings, large values and full prefix observations retain the
existing owner's representation and allocation rules.

## Four-image composition and unchanged limits

The executable contains the unchanged native owner and root images, a candidate
controller containing the exact original model controller helpers, and one
merged loader/binding image. Every reused function body is captured and checked.
The old controller entry is renamed to `mc_model`; both original kernel entries
are renamed without changing their bodies.

Exactly eighteen identical loader/binding helper declarations are emitted once.
Any same-name byte difference, missing helper, extra shared helper, renamed-entry
change, generated-source change or source-closure drift refuses the build. There
is no post-compilation machine-code relocation or function patching.

The private continuation supplies disjoint input/output/scratch spans. Its
output size selects the kernel: 7,790 bytes for model loading and 7,886 for
binding. Other sizes return 103 without modifying buffers. The fixed native
adapter reaches that kernel with the same owner heap; it does not create another
process or serialize State to a host algorithm. The adapter is emitted by HIA
and is checked against the actual original emitter's unchanged syscall body.

The original compiler's 128-function limit and the complete executable's
1,048,576-byte cap remain unchanged. A rejected 153-function monolithic
owner/controller experiment and superseded over-cap size observations are
retained as failed development evidence. They are not acceptance results.

## Process API and ordinary caller context

Existing `SVP00001` owner and `MSP00001` model operations remain available. The
new length-prefixed frame uses `MCP00001`, followed by seven little-endian u64
fields: operation 31, State/View handle, history limit, height, active limit,
payload length, and candidate lifetime. The payload is the existing 160-byte
ordinary model context followed by the complete ILF3 witness. The admitted local
payload extent is 160 through 1,968 bytes; shorter witnesses in this extent
produce the original decoding error. Replies keep the original `SVPR0001` format.

The default original development limits are history 16, active 16, lifetime 64,
with 128-block rounds. The three explicit limits are typed u64 diagnostic caller
values. They permit differential tests of precedence and boundary combinations;
they do not authenticate configuration. Under the unchanged defaults, the
history bound already implies the active bound, so active-limit errors require
an explicitly different diagnostic limit. The original round length stays 128.
Network, parameters, family, sender and genesis labels are likewise ordinary
caller values. `installed_config_authority` remains false.

| Return | Meaning |
| --- | --- |
| 0 | Intermediate candidate stage succeeded; model/update mutations are real |
| 1100 | Original `EVOLUTION_ENCODING` |
| 1101 | Original `STATE` |
| 1102 | Original `RANGE` |
| 1103 | Original `CANDIDATE_WINDOW_FULL` |
| 1104 | Original `LIMIT` |
| 1105 | Original `DUPLICATE` |
| Existing model codes | Original model admission refusal |
| Existing 64/65/66/68 | Local frame, stale handle, borrowed State or handle kind |

## Qualification

`qualify.py` builds the actual four-image executable, then executes the complete
unchanged original Rust crate with append-only test observers. The new observer
contains the exact contiguous tag 24 source bytes and calls the original private
`active_candidate` and complete `model_evolution_v5::admit`. Its FactorState
adapter forwards to real State/View methods; it supplies no replacement model
arithmetic, predicate, expected return, or synthetic Patch. The complete original
Cargo graph, lockfile, installed policy/config sources, original test profile,
retained original tests and before/after fences remain enforced.

The source corpus contains all 91 previous owner histories plus 189 candidate
histories: 10,530 commands, 327 model queries, 171 model admissions and 382
candidate-stage calls. It compares full result/State/Patch bytes and observed
prefix/point conflicts. Controls cover decode/current/history/active/duplicate
precedence, typed malformed records, lifetime overflow, exact-bound lifetimes,
read observations on refusals, prior View writes, first-scan preservation,
same-process mutation, absent final contribution keys, and allocation stability.
Twelve private-kernel controls per backend also run actual direct and selfhost
libraries, compare the two original kernel graphs, and reject unknown spans.

General unittest discovery executes the full gate through
`hia/tests/test_model_candidate_owner.py`. The optional absolute fresh
`HIA_MODEL_CANDIDATE_OWNER_EVIDENCE` directory retains all actual artifacts;
otherwise a unique temporary output and Cargo target are used, with failed
reports, raw streams and binaries retained before temporary cleanup.

The full tag 24 handler, installed configuration authority, empirical evidence,
public freeze integration, PQ pinning, final contribution insertion, and outer
transactional atomicity remain explicitly false.
