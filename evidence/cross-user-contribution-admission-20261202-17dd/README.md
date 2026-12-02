# Cross-user contribution admission: numerical families and row authority

## Result and scope

Cross-user rows can share a numerical learning objective without sharing a
principal, run, grant identifier or financial Task. This requires a new typed
admission path. Removing fields from the existing Hepta V1 context would remove
its current protection and is not the proposed change.

The minimum design has separate identities for a semantic family, a fixed-parent
aggregation cohort, an original source event, each actual execution attempt,
each authorized row use, and the evaluation/reward program. No existing Task ID,
output meter, row ID or content hash provides all these meanings.

This stage changes no production source or gate. [SOURCE_MAP.json](SOURCE_MAP.json)
pins 32 source files: Chain `244040f44ce302c5b893a965d0244369071c50f3`, Hepta action
statistics source `dd88f25af3694415eb842752ae22f6d27a8eff3d`, and the separate
terminal observation candidate `7d6ab95ccf1dad3a06d29da757b4e48e8a0d7762`.
The terminal candidate's current source was inspected; its new native controls
were not executed here. Previous qualifications are not transferred between
these source identities.

[exact_control.py](exact_control.py) completed 12 bounded controls in a 75.4 ms
Python subprocess, with 16.4 ms measured inside the program. The controls call
existing Python identity/reader code, inspect exact Rust source, perform small
integer arithmetic, and exercise a diagnostic SQLite journal. They do not
compile Rust, run Node, authenticate a user, authorize training, or pay anyone.
All authority remains `DENY_ALL`; see [RESULT.json](RESULT.json) and
[RUN.json](RUN.json).

## Existing source owners and the claims they support

| Owner and exact source | Existing checked fact | Boundary relevant to pooling |
|---|---|---|
| Hepta `cell_head_action_only_statistics.rs::from_samples/merge`; `cell_head_update_action.rs::context_digest` | Parent validation; exact binding, supervision and head-scope equality before merge | Source/head scopes include agent, Cell, run and principal. Current V1 intentionally rejects different full contexts. Its digest does not authenticate labels, consent or source rights. |
| Hepta `cell_action_head.rs::CellActionHeadBindingV1` | Actual canonical parent artifact, ordered candidate IDs, source profile/input width, head/feature revision and feature ABI | Equal width alone does not establish equal coordinates or action meanings. Public binding fields are rechecked against the actual parent. |
| Hepta `cell_head_ridge.rs::CellHeadFitSampleV1/validate_samples_for_targets` and `cell_head_ridge_statistics_core.rs::merge` | Nonzero row/source IDs, accepted target channels, genuine feature-batch binding, unique row IDs, bounded sums | Row/source IDs are explicitly caller assertions. Equal input with a different row ID remains a separate numerical row. |
| Hepta `shared_encoder.rs::SharedFeatureBatchV1` | Private feature-batch fields, actual shared owner output, explicit target Cell membership | Persisted vectors cannot manufacture an Encoder capability. A new network DTO cannot be cast into this type. |
| [FundedServiceContractV1](../../trillionnium/crates/trnm-protocol/src/funded_service_task_v1.rs) | Signed service terms and task instance digest | `task_id` includes payer nonce. A second paid service instance does not establish a new underlying learning event or independent benefit. |
| [QualifiedWorkTask](../../trillionnium/crates/trnm-protocol/src/qualified_work_task.rs) | Fixed matrix recipe, exact model/input/task/output-meter bindings | Output meter includes `demand_id`; it excludes mining/demand nonce but is not a global source-event key. Exact arithmetic output is not measured utility. |
| [PQ5 demand lease](../../trillionnium/crates/trnm-protocol/src/qualified_work_task/pq_lifecycle_v5.rs) and [state transition owner](../../trillionnium/crates/trnm-mvcc-fee/src/pon_executor/pq_accounts_v2/tasks_v5.rs) | Actual requester/source authorities; ordered source sequence; frozen material across renewal; at most one output per retained demand record | Active matching matrix tasks conflict; this is not permanent cross-source event deduplication. Slots can later be reused with a new generation. `consume_output` explicitly mints no reward. Different requester/source keys do not prove independent people. |
| [DevelopmentTaskAdmission](../../trillionnium/crates/trnm-crypto-primitives/src/qualified_work_task.rs) | Source signature, pinned context and the specified 64-by-64 field contraction | The type's private constructor does not prove genuine demand, rights, truthful labels, model extraction or useful training. |
| [NativeTaskOperationStoreV2](../../trillionnium/crates/trnm-service-settlement/src/native_budget/task_operation_v2.rs) and [Node Task pins](../../trillionnium/crates/trnm-pon-node/src/store/task_operation_v2.rs) | One Task/binding/operation; durable begin; immutable completion; owner and local journal checks | A second local journal cannot obtain a new begin for the same retained Task. Whole-owner restoration and separate nodes still need the real target's execution fence. `target_scope` is a commitment, not target permission. |
| [Task kernel capability and nonce types](../../trillionnium/crates/trnm-task-kernel/src/types.rs) and [authorize](../../trillionnium/crates/trnm-task-kernel/src/store.rs) | Exact capability/session generation, current status, operation/resource scope, next nonce and limits | These are existing authority mechanisms for their defined operations. They do not currently resolve a learning row's data rights or verify an external agent's output. |
| [ResearchLedger](../../trillionnium/crates/trnm-pon-node/src/grouped_fresh_admission_v0.rs) | Persisted reservation before verification, one-time claim, invalid/abandoned attempts consume the fixed submission cap | Scope is one frozen research-policy journal, explicitly not cloned/global nodes. Restart preservation is not anti-copy protection. |
| [Operator Task journal](../../trillionnium/crates/trnm-pon-node/src/operator_task_policy.rs) | Held-directory local reservation history; no reset/refund/delete API | Independent of ordinary chain rollback, within this actual local owner. It is not a global identity or anti-Sybil oracle. |
| [Learning business reader](../../scripts/cell_learning_business_join.py) and [economics reader](../../scripts/cell_learning_business_economics.py) | Exact structural mapping of retained learning bytes to declared native service records | Existing same-actor/distinct-run checks stay. Readers explicitly return `DENY_ALL`, unknown independent consumer truth, and zero authorized improvement/consensus credit. |
| [Model task windows](../../trillionnium/crates/trnm-mvcc-fee/src/model_task_windows_v1.rs) | Pinned source bytes, profile, owner signature and task root | The file explicitly disclaims truthful labels, independent administration, cross-peer availability and prospective efficacy. |

The Hepta filenames in the table are under `codex-rs/hepta-neuron/src/` at the
action-statistics commit above. Their complete content hashes are in the source
map; the additional terminal files are separately identified there.

### Actual attempt evidence needs two distinct identities

The terminal candidate provides a concrete reason to retain execution-attempt
identity. Its `terminal_with_observation` requires the original in-process
attempt claim, a private result from this call's successful
`AppendDisposition::Inserted`, and readback equality with the exact receipt
just written. A preexisting receipt or unknown write acknowledgement cannot
acquire a later callback's output commitment. Shadow retries cannot borrow an
old same-call receipt. The source includes explicit retained-claim/preexisting
receipt and concurrent-insert controls; they are not newly native-qualified by
this audit.

An `OriginEventId` must also remain stable across retries of one underlying
source event. Using a fresh execution attempt as the sole contribution key would
let every retry count the same original event again. Conversely, thread/turn/call
alone is insufficient to bind which actual execution produced the result.

The proposed envelope therefore carries both:

- `origin_event`: an owner-resolved original event/episode and bounded subrecord
  index, plus source-authority lineage;
- `execution_attempt`: the real host/provider attempt, exact input and output
  commitment, original receipt and its actual owner observation.

The terminal candidate retains a bounded memory-only projection, not complete
raw output or a capture/training grant. It cannot yet provide the full durable
row-authority envelope proposed below.

## What must match, and what remains individual

| Layer | Must be identical or explicitly checked compatible | Kept per row; equality across all users is unnecessary |
|---|---|---|
| Semantic family | Input projection recipe; actual coordinate semantics; encoder/tokenizer/preprocessor/normalization/quantization ABI; dimension; ordered action vocabulary; label/target recipe; objective and route meaning | User/run identity, original event, delivery wrapper and grant identifier |
| Fixed-parent cohort | Complete actual encoder/feature identity; complete parent artifact; head Cell and head/feature revision; frozen value/uncertainty/threshold parameters; SUM-ridge/unit-weight objective and one common prior/lambda plan | Which authorized user supplied each row |
| Row provenance | Each row independently verifies its own source event, attempt, raw material, feature/target binding, current grant and revocation frontier against the appropriate owners | Principal, agent, original run, source owner, grant/consent receipt, source timestamps/frontier, payer/provider and accounting references |
| Evaluation catalog | One authoritative catalog lineage and allocation rule; candidate/parent/cohort/frozen evaluation protocol for each attempt; exposure history and immutable outcome bindings | Submitter and courier identities; these cannot reset the catalog |
| Credit program | One registered purpose/credit policy, canonical original-event and benefit-use identities, one budget/funding owner | A service Task nonce, a transfer wrapper or a new Cell does not mint another claim on the same credit use |

A semantic family can have multiple parent cohorts. Only the same fixed-parent
cohort is additively merged by the minimal implementation. Physical worker
epochs are provenance/liveness facts; they must not be confused with head or
feature revisions. Cross-encoder transfer needs a proved coordinate mapping or
re-encoding from authorized original inputs; equal dimension is insufficient.

Current `route_policy_digest` can contain semantics and permission-related
information. It must not simply disappear. A new typed route specification can
separate common action meanings from per-row grants/masks. Until that
decomposition is verified, incompatible route policies remain incompatible.
Different action masks require either a common declared mask, an explicit mask
input in the model/objective, or separate cohorts; silently treating unavailable
actions as equivalent one-hot tasks changes the learning problem.

For a requested aggregate use `U`, the authorization rule is
`forall row: actual_owner_authorizes(row.grant, row.event, U, current_frontier)`.
It is not `all grant IDs equal`, and one permissive row cannot authorize another
row. The allowed publication/derivative/retention use must satisfy every included
row's restrictions. Reusing a row for another purpose requires checking that
purpose, even if its numerical moments are unchanged.

## Why this permits useful pooling without changing V1

For fixed feature coordinates, ordered one-hot labels and unit weights, let
`z_i` include the bias coordinate. The current numerical target has data moments

\[
G=\sum_i z_i z_i^T,\qquad B=\sum_i y_i z_i^T.
\]

For disjoint admitted row-use keys in one cohort, summing shard `G` and `B`
equals recomputing them over the union. Principal/run/grant identity does not
occur in this algebra. It remains in the accompanying row records and the
authorization predicate.

The shared parent prior is added once when solving

\[
W(G+\lambda I)=B+\lambda W_0.
\]

Adding two already-regularized systems would add the prior twice. Different
parent heads or lambda plans are therefore not silently combined. The initial
candidate keeps the current 256-row, 64-nonbias-feature, action-only and checked
integer-sum bounds. Arbitrary weights, new feature maps or approximate moment
transport require another reviewed numeric profile and bounds.

Freezing value/uncertainty/threshold parameter bytes is not a behavioral retention
proof. Row authority and exact moment algebra also do not prove truthful labels,
representative sampling, independent observations or held-out improvement.

The minimally compatible implementation obtains authorized source material,
then uses the real common Encoder/head owner to produce genuine feature batches
for that cohort. It adds a new constructor accepting owner-admitted rows. V1
statistics and their full-context equality remain unchanged. It does not strip
context from old statistics or deserialize arbitrary vectors into
`SharedFeatureBatchV1`. Directly accepting remote moment packets would additionally
need proof of their complete row set, original owners and numeric derivation;
the current hashes alone do not supply that proof.

## Proposed types and durable transitions

The following are interface specifications, not types implemented by this stage:

```rust
struct SemanticFamilySpecV1 { /* complete coordinate/action/target semantics */ }
struct FixedParentCohortV1 { /* family + actual artifacts + revisions + prior plan */ }
struct OriginalSourceEventV1 { /* authority lineage, original event, subrecord */ }
struct RowProvenanceV1 { /* original event, actual attempt, exact material + grant */ }
struct AuthorizedRowV1 { /* private; only actual row-owner resolution constructs */ }
struct ContributionRecordV1 { /* data/readback only; never a dispatch grant */ }
struct NewContributionTicketV1 { /* private; no Clone/Copy/Deserialize */ }
enum ContributionAdmissionV1 {
    New(NewContributionTicketV1),
    Existing(ContributionRecordV1),
    PendingReadback,
}
```

The codec/store needs a fresh namespace. A wire `verified: true`, signature by an
arbitrary source key, declared grant digest, paid Task or retrospective reader
result cannot construct `AuthorizedRowV1`.

1. **Resolve and bound.** Resolve the original event, actual attempt and complete
   material from their genuine owners; check the requested learning/pooling/use
   grant and current revocation frontier. Bind the input projection, label recipe,
   cohort and full row bytes. Missing/unknown evidence remains pending or refused.
2. **Reserve before computation.** In one authoritative transaction, check the
   immutable cohort/policy and owner checkpoint, deduplicate the row-use key,
   reserve the relevant resource/evaluation budget, and append the complete
   immutable row intent. Only confirmed first insertion creates a one-use ticket.
3. **Execute through the actual owner.** Consume the ticket once to perform the
   permitted encoding/learning step. The actual execution owner separately fences
   physical dispatch and records completion. Retrying transport is not permission
   to invoke the model again.
4. **Record original result.** Persist original output/attempt evidence without
   replacing earlier bytes. Exact same response is idempotent; changed identity or
   bytes conflict. Late original results can be retained independently of a newer
   lease, without granting promotion or another dispatch.
5. **Recover by readback.** Existing pending records, uncertain commit acknowledgements,
   restart and lease takeover confer no new ticket. Missing readback does not prove
   a previous execution did not happen. Old receipt plus new material is refused.
6. **Evaluate and credit separately.** A declared candidate enters a preallocated
   evaluation attempt. A recorded row or numerical certificate alone cannot enter
   reward/consensus settlement. The selected model's current installation and use
   permissions still require their real owners.

Suggested uniqueness keys are deliberately different:

| Key | Role |
|---|---|
| `(source_authority_lineage, original_event, subrecord)` | Origin-event identity, stable across courier IDs and retries; owner-assigned, never caller-selected |
| `(origin_event_key, cohort_id)` | At most one numerical row contribution to one aggregate cohort; altered canonical content conflicts |
| `(execution_owner, actual_attempt)` | Binding of this physical invocation to its original receipt/material |
| `(catalog_lineage, attempt_sequence)` | One evaluation/budget reservation, independent of user/Task/family aliases |
| `(credit_program, origin_event_key, authorized_benefit_use)` | Deduplication of the defined reward use across submissions/cohorts |

Legitimate reuse of a row in a later cohort is a separate numerical use; it does
not automatically create another reward entitlement. Different real source
events can have equal input bytes, so global input-hash deduplication would also
discard legitimate observations. It still would not catch renamed/paraphrased
copies. Source identity, actual attempt, purpose and statistical dependence have
to remain separately represented.

For equal original event/cohort/content, a later wrapper is readback only.
Different canonical content for that event requires an explicit revision policy;
the minimal API refuses it. Additional grant proofs may change which future uses
are permitted, but cannot silently add the same event's numerical weight again.
Revocation requires current use checks and retained constituent-row information.
Deleting a row from current moments is not a proof that earlier model ancestry
has forgotten its influence.

## Restart, offline copies and the global test budget

The actual SQLite probe demonstrates that `BEGIN IMMEDIATE`, a unique canonical
event key, immutable content and an append counter can serialize one shared
owner. It also demonstrates the limitation: copying a pristine limit-one
database into two offline databases allows each copy to append one local row.
Both are internally consistent, yielding two local grants from a nominal
original limit of one. A hash chain inside each copy does not resolve this fork.

The minimum global design therefore requires an actual noncloned authoritative
budget/catalog owner with a monotonic checkpoint, or a canonical replicated
registry that serializes reservations and refuses stale prefixes. Ordinary chain
branch rollback must not refund the local/global exposure and reservation
history. An external checkpoint is meaningful only when independently retained
and freshly checked; a checkpoint copied beside the database is not external.

Offline nodes can queue proposals or retain readback records. The minimal
protocol issues no new offline evaluation/reward ticket without the authoritative
reservation. Preallocating tickets alone does not solve selective repeated
testing on cloned state: one ticket needs an actual single reveal/attempt owner,
fixed input/seed/candidate bindings and full outcome accounting. These premises
are not implemented by the current diagnostic model.

Resource-verification caps, statistical error budgets and monetary budgets are
different ledgers. Each must retain its own scope. A restart, new filename,
principal, family, candidate hash, lease or Task nonce must not create a fresh
statistical catalog. Legitimate catalog/policy migration must carry its history
or consume a separately allocated share from the same higher-level budget.

For example, with a globally allocated index `j >= 1`, assign
`alpha_j = alpha / (j * (j + 1))`. Its total allocation is at most `alpha`.
If every admitted test satisfies its specified conditional-null/e-process
assumptions, a union bound gives the corresponding catalog error control. This
requires real pre-outcome allocation, fresh/appropriately conditioned observations,
predictable choices and complete history. Deduplicated IDs and persistent
counters do not establish these statistical premises. Different keys do not
establish independent customers. The same signed transcript can describe two
people or one operator controlling both identities; this code has no observation
that distinguishes those worlds.

## What the short controls do and do not close

| Control | Observation |
|---|---|
| 32 exact source identities | Current local bytes equal pinned source hashes; no native qualification inferred |
| Existing contract identity function | Fixed Rust-derived vector matches; equal contract with nonce 1 versus 2 has different Task IDs |
| Exact PQ output-meter field projection | Same material and changed demand ID produce different meter; Rust was not compiled |
| Family/cohort/provenance algebra | Different user/run/grant records can name one cohort; swapped action order changes family; changed parent changes cohort |
| Small exact moment algebra | Partition sums equal pooled moments; repeated event doubles moments; action permutation preserves Gram but changes RHS |
| Existing V1 source boundary | Full binding/spec/head-scope equality and row-ID duplicate checks remain unchanged |
| Terminal candidate source boundary | Actual inserted-receipt witness, exact readback equality and `DenyAll` remain; no new native execution |
| Original-event/attempt separation | Caller rename and actual retry do not change assumed origin key; attempt provenance changes on retry |
| Two real SQLite connections | One canonical event gives one new diagnostic row and one existing record |
| Same-owner reopen and unknown acknowledgement | Spend remains two; exact replay adds none; changed content and exhausted budget refuse |
| Whole-database copy negative control | Two copies each append from a limit-one state; global budget is explicitly still open |
| Existing economics reader | Missing material remains `DENY_ALL` / `NOT_EXPORTED` |

Reproduce only these bounded controls:

```sh
python3 evidence/cross-user-contribution-admission-20261202-17dd/exact_control.py \
  --hepta-root /path/to/exact-action-stats-checkout \
  --terminal-root /path/to/exact-terminal-candidate-checkout \
  --output /tmp/cross-user-control-result.json
```

The concrete same-input/new-row-ID case is already accepted by the numerical V1
test that constructs 256 copies with distinct IDs. That is within its documented
caller-assertion contract, not proof of an unintended authorization bug. The
terminal stale-receipt bug has a separate active source owner and is not patched
again here. No additional production bug was established in this audit.

The next implementation boundary is the new actual row-authority adapter and
its persisted original-event/attempt records, while preserving existing V1 and
`DENY_ALL` readers. Until source-owner rights, current grants, actual event
identity, noncloned global reservations and fresh evaluation outcomes exist,
cross-user useful-work reward admission remains open. Numerical aggregation and
local persistence can be implemented and tested independently; neither supplies
those missing authorities.
