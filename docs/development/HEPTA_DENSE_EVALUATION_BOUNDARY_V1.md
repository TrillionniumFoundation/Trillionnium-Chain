# Native Hepta dense-head evaluator boundary v1

This candidate supplies a typed, label-separated computation entry for a
future owner-approved evaluator. It does not add a live intake schema, grant,
training proof, FinalUse, reward or consensus qualification.

## Existing boundary inspected

The source base is Chain commit
[3db98d56c31e74bdd893ec78cf84ef8da7c1233b](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/3db98d56c31e74bdd893ec78cf84ef8da7c1233b).
The native producer types below were read at Hepta commit
[0eeb9b34e476bca592b528e55aec21c9d3ce96e7](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0eeb9b34e476bca592b528e55aec21c9d3ce96e7).

| Existing component | Actual meaning | Missing connection |
| --- | --- | --- |
| CellHeadPublicationSourceV1 | Borrows the original CellHeadSourceSetTrainingJournalV1, CellUpdateRequestV1 and current CellHeadMemoryReplayEntryV1 | No current independent evaluation-purpose grant is exported |
| CompletedCellHeadPublicationV1::read_completed / publish | Replays actual completed training and publishes through LearningArtifactOwnerService with current source/lineage checks | A publication receipt does not authorize a new evaluator or new source use |
| PublishedCellHeadArtifactV1::load_shadow | Reopens exact current registry/payload under original source checks | The loaded shadow remains DENY_ALL for adoption/FinalUse |
| CellHeadPublishedShadowV1::with_current_parent | Gives CurrentCellHeadParentV1 to one bounded synchronous successor-work callback, preserving source/artifact postchecks | It is not an evaluation-purpose lease; do not relabel successor work as independent utility |
| NativeTaskOperationOwnerV2 implemented by Node | Current chain contract and immutable reserve/begin/delivery observations | The target still needs its own current execution permission and durable once fence |
| NativeTaskOperationStoreV2 | reserve, begin, record_costs, complete, bind_delivery, payment re-observation | It cannot authenticate physical work, grader independence, source grants or model benefit |
| dev_intake_evaluation / dev_circuit_evaluation | Paired Python experimental-model/Circuit runner and retained grading | Its model schemas and executable policy do not accept this native head family |
| model_evidence_v3 / source_composition_v6 | Fixed public retrospective ILM2 evaluation | Different model and task ABI, prospective/independent flags remain false |
| public_evaluation | Branch-state signed commit/reveal opinions | Signatures do not establish objective model quality or independent identities |

The actual Hepta gen3 continuation used a new original ModelUpdate, strict
journal and Artifact owner publication. Its authored training/retention rows
do not establish independent future demand. Its final ancestor withdrawal and
Memory lease revocation remain applicable. This candidate does not reuse those
historical bytes as current permission.

## Implemented computation interface

The original head codec and pair replay remain byte-for-byte unchanged.
The new example calls that exact implementation and privately projects the
freshly computed opaque result. It never deserializes a caller's prediction
as a trusted worker result.

There are separate worker and grader inputs:

1. The original pair contract retains exact parent/candidate bytes, source
   profile, ordered actions, binding digests and bounded Q24 features.
2. A new worker request retains that pair-contract SHA256 and exactly two
   ordered panels, future then retention, each containing ordered request IDs.
   Both panels must be nonempty and together contain at most 64 rows. The
   request has no labels, scores, ownership statements or permission flags.
3. The worker returns PanelPrediction, whose fields are private and which has
   no Deserialize implementation. Only evaluate_panel constructs it after
   original canonical-byte replay and exact panel/row checks.
4. The independent caller-retained grader plan contains expected labels,
   full pair identity and generations, ordered action IDs, the worker request
   pin and known-exposure record pin. It is supplied only to
   grade_with_retained_labels after prediction. The grader returns
   GradeObservation, another non-deserializable computation type.

The predict CLI mode takes no label inputs. The grade mode independently
recomputes the worker result before opening the label and exposure files.
That avoids trusting a serialized worker report. This is a typed computation
separation; it is not evidence of an independently administered secret store
or operating-system label isolation.

All new wire types reject unknown/duplicate fields and require exact Serde
canonical field order and integer types. Alternate encodings, float/bool
generation substitutions and NaN are rejected. Retained pins are supplied
separately from the bytes they check. A caller who replaces both bytes and the
supposed independent pin has supplied a different data contract, not proof
that an independent owner accepted it.

The action rule is frozen as argmax-lowest-unless-abstain-v1. A tie selects
the first ordered action; abstention has no correct action. This is an
explicit task metric, not a claim that an actual agent selected or executed
that action. Counts use the existing paired semantics: candidate-only minus
parent-only on the declared future panel; retention requires at least one
both-correct row and no parent-only row. Positive, zero and negative deltas
remain measurements. No useful/eligible/adopted/reward field exists.

### Known-exposure check

The feature context digest is SHA256 of the new context domain, the original
source-profile digest, original encoder digest and big-endian u64 width.
The input identity adds its own domain, that context, a big-endian u64 length
and every signed Q24 coefficient as big-endian i64. The exact domains are in
the new implementation.

Effective input identities must be unique across both panels. The independently
retained known-input set is canonical, sorted, nonempty, unique and bounded.
Its context must equal the evaluated original source/encoder context. A
declared future row present in that set is rejected even when every outer
description is rehashed.

This verifies known effective-feature overlap. It does not prove that the
set contains every training, validation, prompt, provider or ancestor source,
or that differently encoded inputs have no semantic overlap. An original
source/exposure owner must supply and stand behind that completeness boundary.

## Required live interfaces — intentionally absent

These are required interfaces, not implemented capabilities or caller
declarations that can be filled with true values:

- An original Hepta evaluation-purpose owner must lend each exact artifact
  inside a bounded callback, rechecking original journal/Memory, source
  lineage, Artifact registry, expiry and revocation before and after use.
  It must not export a transferable grant merely because bytes were hashed.
  The successor-work parent callback is not silently reused for this purpose.
- An independently administered panel owner must retain labels and original
  source/exposure history, freeze candidate/controls before releasing a fresh
  request, authenticate arrival and task semantics, and provide a current
  one-use panel lease. None of those facts follows from our grader-plan hash.
- A target execution owner must persist operation/task/contract/panel/worker
  bindings and its own execution fence independently of the two Chain
  journals. Its receipt must represent an actual execution and preserve
  interruption/partial-work outcomes.
- Original metering, effect/FinalUse and payment owners must supply their
  actual observations. The local grading report cannot construct them.

A real adapter needs opaque borrowed leases from those owners. It must not
offer a public constructor from JSON, a caller signature, a Boolean or a
digest. Cross-process leases need an explicit established trust/enrollment
and revocation protocol; none is introduced by this example.

## Required call order and refusal points

1. Freeze the exact native pair, generation, action rule, source context,
   panel identity, controls, grader plan and resource limits with their actual
   owners. Prepare any signed requests before entering Memory locks.
2. Obtain current panel/evaluation-purpose admission from original owners.
   A withdrawn ancestor, expired grant, obsolete registry or missing label
   owner refuses before target dispatch. Historical publication is insufficient.
3. Let the actual Node and NativeTaskOperationStoreV2 reserve the fresh TSC1
   contract with the exact binding. target_scope commits the invocation; it
   does not grant permission.
4. Persist the target's exact intent and enter Node/store begin. Only New may
   attempt execution. Pending and Done permit reconciliation only. Then
   consume the target fence before the first artifact callback. Cross-task or
   cross-claim reuse of one operation must fail at both owners.
5. Run the two artifact arms sequentially inside their evaluation-purpose
   callbacks. Do not await another issuer or acquire a second Memory owner
   while an original Memory consumer is locked. Recheck each source and
   Artifact postcondition; retain callback entry/output/cost even if a later
   postcheck refuses further use.
6. Return only the bound prediction to the original panel/grader owner.
   Revalidate its current lease and exact retained labels/exposure, then use
   the typed grading entry. A numeric gain alone cannot satisfy that owner.
7. Original effect/FinalUse and metering owners decide whether the target
   can issue an actual receipt. Only then may the original task owner record
   costs/completion and bind the real provider delivery and payment.

| Failure or recovery point | Required behavior |
| --- | --- |
| Source or Artifact revocation before callback | Refuse callback; retain refusal |
| Revocation after callback entry | Retain spent work and failed postchecks; no current-use or useful-work promotion |
| Changed labels, row panel, action order, generations or pair | Refuse against original retained identities |
| Known trained/retained effective input proposed as future | Reject before grading |
| Reentry after begin or another local journal | Pending/Done reconciliation; no second worker |
| Crash after Node begin, before target execution | Do not infer permission to retry; conservative reconciliation may lose availability |
| Crash after target execution, before local completion | Read original target receipt/fence; no redispatch |
| Restore both local Chain databases | Original independent target fence must still reject duplicate execution |
| Missing physical meter or output receipt | Leave completion unresolved; do not fabricate zero cost or a successful output |
| Reorg, expired contract or changed current parent | Original Node re-observation decides; a retained numerical report cannot supply freshness |
| No gain or negative gain | Numerical observation only; any valid service fee remains distinct from useful model improvement |

No cross-owner atomicity or fresh evaluation lease is claimed. The new code
makes a future adapter's arithmetic/label boundary concrete without installing
a successful stub for those missing owners.

## Validation scope

The authored regression inputs are interface controls, with separately held
synthetic labels. They do not establish independent utility. Negative cases
cover label replacement under a retained pin; rehashed cross-panel/row/input
changes; older expected generations; action-order and rule substitution;
known-exposure reuse; repeated effective inputs; unknown labels/permissions
in the worker; duplicate/NaN/float/bool/noncanonical identities; and zero,
negative or retention-regressing outcomes. Existing native artifact tests are
retained and run alongside them.

Source-inventory/current-map pin refreshes add only the new code paths. All
original qualification flags and existing intake schemas remain unchanged.

## Source references

- [Original publication/current source owners](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0eeb9b34e476bca592b528e55aec21c9d3ce96e7/codex-rs/hepta-agentd/src/cell_head_artifact_publication.rs)
- [Borrowed current parent and postchecks](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0eeb9b34e476bca592b528e55aec21c9d3ce96e7/codex-rs/hepta-agentd/src/cell_head_artifact_parent.rs)
- [Native one-time task store](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/3db98d56c31e74bdd893ec78cf84ef8da7c1233b/trillionnium/crates/trnm-service-settlement/src/native_budget/task_operation_v2.rs)
- [Existing paired evaluator and metric](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/3db98d56c31e74bdd893ec78cf84ef8da7c1233b/scripts/dev_circuit_evaluation.py)
- [Fixed prospective intake family](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/3db98d56c31e74bdd893ec78cf84ef8da7c1233b/scripts/dev_intake_evaluation.py)
- [Funded execution policy and accounting scope](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/3db98d56c31e74bdd893ec78cf84ef8da7c1233b/scripts/dev_funded_owned_evaluation.py)
- [Public opinion protocol](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/3db98d56c31e74bdd893ec78cf84ef8da7c1233b/trillionnium/crates/trnm-mvcc-fee/src/public_evaluation.rs)
- [Retrospective integer-family evaluator](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/3db98d56c31e74bdd893ec78cf84ef8da7c1233b/trillionnium/crates/trnm-mvcc-fee/src/model_evidence_v3.rs)
