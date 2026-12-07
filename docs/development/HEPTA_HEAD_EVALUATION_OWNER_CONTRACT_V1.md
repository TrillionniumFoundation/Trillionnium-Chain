# Native Hepta Evaluation owner contract v1

Status: proposed interface contract, not an implemented permission or qualification. The preceding Stage 6 source is local `1a51f678f476e42da9dfd2628f9bb45bef0d79a5`, equal-tree remote `bb7bb98ee78b32122a15c9a4fcaa6906786041c0` (tree `85d7c36eb21a69b5a88733b89eaccdd346336eca`). Its actual local execution and once fence remain unqualified and UNSETTLED.

## Existing capabilities and missing owners

| Existing type or call | What it actually establishes | What it cannot supply |
| --- | --- | --- |
| Hepta `HostCurrentCutMemoryV1::preview_parent_use_origin` | Actual Replay callback, privately observed Artifact publication origin, matching original source metadata | A new Evaluation purpose or independent panel |
| Hepta `CellHeadParentUseLeaseV1`, `with_parent_use` | Original registry selected internally; exact derived ParentUse binding; current metadata and authority postchecks | Worker, panel, scoring or FinalUse permission |
| Chain `AdmittedPanelIdentity` | Exact affine-Q24 artifacts, generations, ordered actions, input context and ordered panel rows without a dot product | Source permission, future arrival or hidden-label custody |
| Chain private `PendingOwnedAttempt` → `ComputedOwnedAttempt` → `PersistedOwnedAttempt` | Actual fixed native process; target Running before dispatch and Complete before fresh handoff | Independently authorized evaluation or useful work |
| Chain `PanelPrediction`, `GradeObservation` | Declared paired action counts and retention observation | Independent labels, prospective gain, causal contribution or reward |
| Chain `NativeTaskEvidenceV1` | Real Node/M12 funding and retained payment reconciliation | Output bytes, physical costs, external demand, independent evaluator or dispatch permission |
| Chain `VerifiedCell` | The separate int257 family replay and optional live chain/time checks | Hepta affine-Q24 family identity or current external owner consumption |
| Chain `model_source_composition_v6` | Complete IntegerModelV2 source aggregation in its installed development context | This Hepta family; its prospective/independent/public-reward fields remain false |
| Chain `public_evaluation::freeze/commit/reveal/close` | Retained branch-state signed opinions and phase rules | Objective model quality or independent identities; those fields remain false |

The reviewed Hepta owner source is commit `d2e533911721428ff6ea361841da10ce13eabf38`, `codex-rs/hepta-agentd/src/cognitive_current_cut_parent_use.rs`, Git blob `b1e38ca4b76e1a2c4736a4767642898dfcfcc4cc`. It explicitly grants no Evaluation. New mixed-owner Replay/ParentUse work reported by another task is not treated here as a tested Evaluation interface.

## Three distinct decisions

Historical training legality, current model evaluation permission, and current model adoption/use permission are separate decisions. A current grant cannot rewrite an old journal's legality. A valid old training journal cannot renew a revoked current right. A new ParentUse grant cannot become an Evaluation grant by changing a field name.

A fourth owner must retain the evaluation labels and control their permitted disclosure. The source administrator, evaluator administrator, payer and model consumer may be different real principals. Separate keys or directories controlled by the same operator do not establish this independence.

## Proposed exact request

A future `CellHeadEvaluationRequestV1` is a descriptive proposal, never a capability. The original source owner must derive and check its binding using its own registry and actual publication lineage. The proposal must bind all of:

1. Original source registry, principal, consumer agent/workspace and original publication origins for both artifacts. Each artifact includes exact raw SHA256, cell ID, generation, binding/encoder identity and its native publication/ACK lineage. The candidate must match the required current publication; the parent is its exact admitted ancestor, not a second invented CURRENT.
2. Exact worker request, pair contract, source-profile/encoder context, ordered action IDs, ordered request IDs/features and future/retention assignment. A changed row, order, old generation, different encoder or different panel is a new request.
3. Exact independent panel owner, panel ID/revision, schedule/cut provenance, exposure roster, hidden-label commitment, action rule and retirement policy. A source-context digest alone does not prove global non-exposure or future arrival.
4. Exact Chain network/parameters/genesis, real target identity, task/claim/operation, full native operation binding, full TSC1 contract digest and consumer. The funded contract digest must be recomputed from the actual Node observation's payer and context as in the existing target.
5. Fixed executable/adapter policy and resource bounds, plus the separate intended permissions for parameter evaluation, feature access and label grading. The integer-second inherited process limit and nanosecond contract budget are different units and mechanisms.

The proposed new source operation class is `cell.head.evaluation.v1`; its destination must identify this exact evaluator profile. These names are reserved design text only. No registry entry, issuer acceptance or lease is created by this document.

The only accepted lease selection should be an ID/revision. As in the existing ParentUse implementation, the host must choose `original_registry_verifier()` internally. A caller-supplied verifier, signed JSON, `authorized=true`, a SHA or a source-origin decoder must never construct the live Evaluation borrow.

## Proposed source and panel calls

The following names describe missing interfaces; they are not existing APIs:

- `preview_cell_head_evaluation_origin`: under the original source and Artifact owners, observe the actual pair lineage and form the issuer-facing exact proposal. Historical evidence must remain historical.
- `with_current_cell_head_evaluation`: acquire an original-owner-issued Evaluation lease and return only a short, non-Clone callback borrow. Recheck current metadata, publication/ancestry and revision/revocation at entry, before the worker, after the worker and before external handoff. Return the outcome and every postcheck separately; a failed postcheck cannot be discarded.
- `with_reserved_evaluation_panel`: enter the real independent feature/label owner, reserve this exact request once, expose only authorized features to the fixed worker, retain labels privately, and grade only the actual private completed phase. This owner supplies real future/cut and disclosure facts, not a caller-declared timestamp.

Same-host SQL exclusion can use a documented deterministic lock order over actual opened owner identities. Hepta's existing ParentUse pattern uses current and metadata exclusion with original verifier postchecks. Across administrators or hosts there is no shared SQLite transaction: an authenticated, linearizable reservation/revocation protocol and explicit uncertainty handling are still required. A local callback or a second directory must not be presented as that protocol.

## Hidden-label commitment

The current declared grader's raw plan SHA is a byte identity. It is not a hiding commitment: a small set of discrete label assignments can be enumerated when the other fields are known.

A retained panel owner must generate a fresh 32-byte secret with the actual operating system randomness source and retain it privately. A versioned, length-framed commitment binds the owner, exact execution context, panel schedule, label plan, exposure bytes and this secret. Public output must not include the secret or an equivalent raw low-entropy label-plan hash before the disclosure policy allows it.

This is a computational commitment under SHA256 assumptions, not encryption, differential privacy, proof of independent administration or proof that labels were never exposed. The actual grade can itself disclose information. A completed or uncertain panel must retire from this one-use path; global reuse and semantic leakage across separate owners remain separate problems.

## Required order and crash semantics

| Phase | Required current/durable fact | Refusal and recovery behavior |
| --- | --- | --- |
| Candidate/cut freeze | Real candidate publication, exact pair and independently retained panel schedule | Neither a digest nor wall-clock text substitutes for the owner's observation |
| Panel precommit | Exact label/exposure bytes and hidden commitment retained before any target Intent | Partial creation or changed bytes fail; no automatic replacement |
| Source entry | Original new Evaluation lease plus actual current source/Artifact lineage | Recall, Replay, ParentUse, expired, revoked or substituted issuer refuse |
| Panel reserve | Durable one-use reservation for exact target/task/claim/operation/request | A repeated or unknown reservation yields historical/uncertain status, never a new dispatch |
| Target Intent/Running | Existing target fence before real Node/M12 begin and fixed native dispatch | A failed or unknown begin does not free the panel or target for automatic retry |
| Actual worker | Kernel cap installed before workload; fixed actual child and bounded output | Refusal and observed costs remain separate; no completion from historical JSON |
| Target Complete | Actual numerical output or refusal durably retained | Crash here cannot reconstruct a fresh scoring handle from retained JSON |
| Panel grade/retire | Actual private completed phase, current panel state, labels read only inside owner | Revoke, mismatch, zero/negative gain or retention failure cannot produce useful status |
| Handoff | All original source/panel postchecks pass and grade state retained | Failure preserves historical computation/cost facts but withholds qualified handoff |
| Adoption/FinalUse/settlement | Separate actual policy owners, current source right and once-consumption of exact eligible contribution | None is implemented or invoked by the local execution/grade route |

A future panel integration must consume the private `PersistedOwnedAttempt` lineage (or an equivalently private owner-produced type). It must not accept the public `OwnedTargetExecution::Fresh` output enum as a capability: public output fields may be rearranged, and another computation path also creates `PanelPrediction`. Private construction and actual invocation must remain connected.

Independent panel and target once fences need a conservative cross-owner protocol. Reserving a panel before target Intent can lose availability after a crash; it must not permit duplicate evaluation. Restoring Node/M12 while retaining the target/panel is a bounded rollback claim. Restoring the whole host and all fences remains outside it.

## Mandatory negative controls for each implemented slice

- Change/re-hash labels, exposure roster, row/action order, panel assignment, encoder, either artifact, generation, target, task, claim, operation, full contract or consumer; exact binding must fail.
- Substitute another source registry or use a valid Replay/ParentUse token; actual original Evaluation entry must refuse.
- Revoke either source or panel before launch, during execution and before handoff; historical outcomes/costs may persist, qualified release must fail.
- Exit after panel reservation, target Running, worker return, target Complete, panel grade and before handoff; cold recovery must never re-dispatch or reconstruct a fresh handle.
- Restore only Node/M12 and then only one of the local fences; state mismatches must remain consumed/refused. Do not claim protection from restoring all independent fences.
- Enumerate the declared small label space: show that the old bare hash is enumerable, and that public precommit output contains neither owner salt nor the bare plan hash. No experiment proves SHA256 preimage resistance.
- Exercise zero and negative gain, incorrect retention, incomplete output and numerical refusal. These produce observations/refusals only; no useful/reward Boolean is added.

## Smallest implementable local continuation

The next local slice may add concrete retained-label precommitment and one-use grading around the existing private actual execution phases. It may demonstrate real CSPRNG commitment, immutable exact binding, actual revocation, real process exits and cold refusal. It must be labelled same-UID development custody, and it cannot issue the missing Evaluation source right or independent future-utility qualification.

The exact public API for independently authorized execution remains closed until the original source registry and actual panel owner implement the above new purposes. Adoption, global contribution identity/Sybil controls, all physical cost components and settlement require further work. No schema reinterpretation, qualification flag or consensus gate may stand in for those owners.
