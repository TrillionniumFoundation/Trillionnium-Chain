# Explicit unique-maximum action contract for the fixed native owner

## Problem and resulting behavior

The signed-dual numeric reader previously supported a lowest-index maximum
action rule. A producer that deliberately abstains on an exact tie cannot use
that rule: equal native Q24 logits would silently become an action. Merely
changing a worker label is insufficient because the fixed owner, retained
grader and actual TSC1 output specification must agree on the interpretation.

This candidate adds an explicit family of unique-maximum namespaces. It keeps
the signed-dual canonical artifact bytes and numeric kernel unchanged. The
new action contract returns an action only when exactly one native integer
logit is maximal and uncertainty permits an action. An exact tie or excessive
uncertainty returns no action. The existing lowest-index family retains its
original behavior.

| Boundary | New namespace |
|---|---|
| Numeric pair | `trnm-hepta-cell-head-signed-dual-unique-maximum-pair-replay-v1` |
| Worker input | `trnm-hepta-head-unique-maximum-panel-input-v1` |
| Identity | `trnm-hepta-head-unique-maximum-panel-identity-v1` |
| Prediction | `trnm-hepta-head-unique-maximum-panel-prediction-v1` |
| Retained labels | `trnm-hepta-head-unique-maximum-retained-labels-v1` |
| Grade | `trnm-hepta-head-unique-maximum-declared-panel-grade-v1` |
| Target configuration | `trnm-hepta-head-unique-maximum-local-target-v1` |
| Action rule | `cell-head-action-unique-maximum-or-uncertainty-abstain-v1` |

## Binding and numerical invariants

The target constructor explicitly selects its family, stores that choice in
its configuration and derives the TSC1 output specification from that choice.
Cross-family workers are refused before Intent/Node creation or dispatch.
Cold configuration reopening preserves the family. The process owner accepts
only the profile/rule fixed by the admitted input identity. The Python process
adapter independently checks the same closed pair/input/prediction mapping.

Input identity still binds exact parent and candidate artifact bytes, cell,
generations, source profile, signed-identity encoder ABI, ordered action IDs
and request vectors. The static encoder is derived from the signed identity
recipe and source profile; a source profile digest alone is not an encoder.
The word signed describes signed numeric Q24 coordinates; it is not a
cryptographic authorization or an Evaluation-purpose grant.

Bounds remain input width 1 through 4096, action width 1 through 16, at most
64 total pair rows, and 1 MiB per admitted artifact/pair/worker file. Signed
coordinates, parameters and numeric outputs retain the existing Q24 bounds.
Auxiliary rows, biases and abstention threshold must remain frozen. The
native kernel adds `bias * Q` to the complete integer dot-product accumulator
before one division by Q toward zero; a one-unit Q24 difference is not a tie.

The existing effective-input exposure digest stays conservative and shared
between action families. A changed event/request ID does not make an already
known vector new, and switching action rules does not erase prior exposure.
All duplicate and known-input checks remain before creation of an eligible
panel. Fixed process identity, immutable input copies, time bounds, observed
costs, failure retention and cold replay rules are unchanged.

## Actual native controls

The seven fixtures are deliberately artificial 3072-input/four-action
controls. They are all exposed. They were not learned from a teacher, sampled
from users or held out from training. Their purpose is to test ties, signed
coordinates, one-unit changes, uncertainty and refusal boundaries.

The former committed ELF actually rejected the new worker namespace. The new
ELF then executed the real fixed-owner process and completed its actual Node
and target record. All seven rows remain in the result: four Gain, two NoGain
and one Negative. The exact tie is the Negative control; it is not removed
or turned into a success by selecting the first action.

The real retained-panel owner refused the all-known input exposure before a
panel was created. A duplicated effective vector under a new request ID was
refused before target creation. A 1,773,040-byte pair was refused under the
unchanged 1 MiB limit. Cold replay returned `HISTORICAL_ONLY`; the complete
target and real TSC1 output specification use the new family. M12 remains
unsettled and the raw process result remains unqualified computation.

Validation on the tested source: 53 native tests passed; one child-only test
is intentionally invoked by its parent process-exit test. Ten Python adapter
groups and strict all-targets package Clippy passed. Final source-integrity,
formatting, locked workspace metadata and local Markdown-link checks are
recorded separately with their exact source identities.

## Measured costs and qualification boundary

The actual owned collector observed 452,693,000 CPU ns and 505,403,402 wall ns
for its descendant computation scope. The seven outer CLI commands consumed
32.281636 child CPU seconds and 32.447599317 wall seconds in total; the full
trial harness body took 32.633842514 wall seconds. The collector is nested
inside these outer commands, so these measurements must not be added.
Runtime installation separately took 563,615,093 wall ns and 512,536,177
own-process CPU ns. Build and gate costs are retained in their own receipts.

These controls do not demonstrate semantic training, an independent future
Evaluation source, complete episode utility, net positive useful work or an
end-to-end training-time advantage. They permit unchanged future producer
artifacts with this explicit action contract to be examined under the native
owner. Actual producer artifact identity, whole-episode outcomes and complete
parent/teacher/training costs remain separate obligations. Child-selected
states must not be counted as independent future samples; episode outcomes
are the unit for an episode task.

All thirteen joint consensus obligations remain OPEN / `HOLD_NO_GO`. No
production activation, consensus qualification or useful-work settlement is
introduced by this interface.

## Evidence

See [native observations and source identity](../../evidence/unique-maximum-owner-20261208-7846/README.md).
The final tested ELF SHA-256 is
`8ca7455f866b9b2a0c83e9af2044e6f0a0e74cd5ce787a8717aaa9d8d911fd3d`.
The observation archive retains actual successful and refused commands,
SQLite state, collector outputs, build/gate receipts and all synthetic
material. Large ELF bytes remain on the original Runtime host with exact
hashes and sizes in the archive manifest.
