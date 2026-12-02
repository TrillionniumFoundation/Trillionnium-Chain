# Replay source ownership and cross-user row admission

## Result and qualification

The current Hepta APIs can represent several source owners independently granting a specific Memory revision to the same native consumer, workspace and Replay parameter scope. They do **not** yet implement general cross-user action-head training. The existing terminal consumer has one source, its frozen training profile requires one run snapshot, its Generator relations bind the entire frozen dataset, and the actual grant-issuance call sites found in this source revision are tests. A new constructor, digest, signer fixture or feature-vector import cannot fill these gaps.

This stage is a source audit and implementation boundary, not a new admission implementation. It creates no grant, signs no evidence, executes no model, compiles no Rust crate and changes no production code. It neither lowers `DENY_ALL` nor certifies issuer deployment, user consent, teacher truth, benefit, independent users or global replay protection. Existing negative observations and the original four-second service gate remain unchanged.

The exact Hepta source is `dd88f25af3694415eb842752ae22f6d27a8eff3d`; the Chain parent is `4a8cbfc750e356f1a0c377efa3ddb1aee72d823d`. [SOURCE_MAP.json](SOURCE_MAP.json) pins 23 complete source files. [inspect_api.py](inspect_api.py) checks those Git object hashes and records an exhaustive direct Rust call-site search for the grant method. [INSPECTION.json](INSPECTION.json) and [GRANT_CALLSITES.txt](GRANT_CALLSITES.txt) are the actual short source-inspection results. No new native qualification is inferred from tests that were read but not executed here.

This extends the separation between semantic family, fixed-parent cohort and row provenance in [the previous admission evidence](../cross-user-contribution-admission-20261202-17dd/README.md). It does not replace the repository development plan.

## 1. What the current owner APIs actually provide

| Existing interface | What an actual configured owner can supply | Boundary that remains |
| --- | --- | --- |
| `CognitiveStore::grant_shared_experience` | A durable CAS append naming an exact Memory revision, consumer AgentId, consumer workspace, Recall or Replay purpose, parameter scope, artifact consumer and bounded expiry. | The caller must enter through the existing owner-authorization path. `CognitiveAccess::agent_private(id)` is a public context constructor, not proof that the caller is that user. |
| `CognitiveStore::read_shared_experience` | A private-field `SharedExperienceUseV1`, after policy and Memory head are checked in one SQLite transaction. Wrong consumer, workspace, purpose, scope, recipient, expiry, revision, verification or lifecycle is rejected. | This is a local read snapshot. It is not a portable cryptographic grant, a reservation, or a lease that blocks later revocation. |
| `revalidate_shared_experience` | A fresh read from that actual source owner followed by complete equality with the retained use. | Cloning a use does not refresh it. A locally self-consistent restored database does not establish a global current cut. |
| `LedgerWriter::read_dataset_records` | Bounded `Vec<&LedgerRecord>` borrowed from the current canonical owner projection, after dataset source revocation/correction checks, ordered by source sequence. | Public `LedgerRecord` values or a self-verifying dataset receipt alone are not this owner read. The actual product callback must retain the sole writer's ownership discipline. |
| `LedgerWriter::verifier` | The verifier from its `ActivatedLearningTrustV1`. Construction of the production writer requires a root-signed activated trust distribution and a separately durable witness. | A caller-created bare signer list does not establish production trust. Controller independence remains an input from the host's authority mapping. |
| `DecisionReplayBindingV1::for_decision` | Canonical signing material derived from an actual source use and authenticated Decision. | It does not grant access or sign anything. The original Generator must attest the relation. |
| `SharedEncoderOwnerV1::encode_for_cells` | A private-field immutable feature batch after the configured driver call and binding checks. | The configured concrete backend and input projection still need an actual owner path. A persisted vector is not a batch capability, and a caller-supplied test driver is not production provenance. |

The relevant implementations are [Memory shared use](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd88f25af3694415eb842752ae22f6d27a8eff3d/codex-rs/hepta-memory/src/shared_experience.rs), [Memory access context](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd88f25af3694415eb842752ae22f6d27a8eff3d/codex-rs/hepta-memory/src/cognitive_model.rs), [production LedgerWriter](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd88f25af3694415eb842752ae22f6d27a8eff3d/codex-rs/hepta-learning-ledger/src/production.rs), [activated trust](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd88f25af3694415eb842752ae22f6d27a8eff3d/codex-rs/hepta-learning-ledger/src/trust_distribution.rs), and [shared encoder](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd88f25af3694415eb842752ae22f6d27a8eff3d/codex-rs/hepta-neuron/src/shared_encoder.rs).

### Distinct users and exact destinations

The Memory test `independent_agents_share_only_declared_use_and_current_evidence` uses source Agent 1 and consumer Agent 2, and exercises purpose, workspace, target, owner, reopen, revocation and source-correction boundaries. This is source evidence that the API is designed for distinct owners; it is not an observation that any user's production grant exists.

Each source owner may issue its own grant to a common configured training consumer. Their owner IDs, policy IDs, revisions and source support digests should remain distinct. Equal grants across users are neither required nor appropriate. Every grant must actually authorize the intended common use.

`parameter_scope` currently has **exact string equality**, not a hierarchy, wildcard, family-membership proof or implicit permission for future models. The Memory grant can name an artifact consumer, but `AgentdSharedReplayHostV1::new` and the signed relation require that artifact consumer to equal the current consumer. A grant for one workspace, another recipient, or another scope cannot be broadened because two numerical feature families happen to match. Any mapping from a parameter scope to a semantic family or succession of heads needs an actual owner-approved contract; a hash or parser cannot create that permission.

`SharedExperienceUseV1` contains the policy revision and full Memory revision but exposes no expiry lease or transaction guard. The expiry remains in the actual source owner's database and is checked on fresh reads. The usual `CognitiveStore::open` explicitly lacks an independent rollback/current-cut witness; its source comment directs hosts needing that guarantee to `open_with_recovery`. This audit has not established that all candidate source owners are using that recovery composition.

### Production issuance is still missing in the inspected tree

The direct method-name search over all tracked Rust files found grant uses in tests and the method definition. After excluding test files and test-support modules, the only remaining occurrence is the definition in `shared_experience.rs`. This precise search result is retained; it is not a statement about an uninspected external application.

The native terminal runtime has no `Grant` request. Its bootstrap accepts an already configured Replay host, one actual intuition learning sink, the actual artifact owner and a bounded queue. It checks the Agentd identity, spawn generation, consumer workspace and same learning sink; its request protocol accepts externally supplied signed evidence and already authorized file handles. It creates no signer or root. These are useful consumption boundaries, but they do not manufacture the missing source-owner authorization ceremony or Generator issuer.

The existing `FederatedMemoryReader` discovers read-only **Recall** capabilities. Its owner store is private and it has no Replay read API. It is not an implicit training-grant transport. A future read-only Replay handle can be owned by Memory and bound to an already configured source, but must still perform the exact Replay policy checks; converting a Recall capability into that handle is not authorized by the current API.

## 2. Four independent reasons that replacing one source with a vector is insufficient

1. **One source per candidate.** `AgentdSharedReplayHostV1` stores one `Arc<CognitiveStore>`; `SharedTerminalCandidateV1` retains one `SharedExperienceUseV1`. `verify_decision_replay_bindings_v1` receives one source and recomputes every expected relation against that source. An aggregate digest hiding several grants does not satisfy the existing contract.

2. **One run-state terminal profile.** `freeze_terminal_cell_from_owner_v1` requires every Decision's objective, run snapshot and action set to match one `TerminalCellProfileV1`. Targets come from current authenticated terminal Outcomes with one unit profile. It is a constant-state terminal-value baseline, not the new one-hot action imitation path. Deleting the run check would silently change its training meaning.

3. **One complete frozen dataset in each relation.** The signed relation includes `dataset_digest`, Decision record/event/support, exact source owner/policy revision/support, consumer/workspace, parameter scope and artifact consumer. It checks the original Generator's principal, controller, credential chain, signing key, scope and authority epoch. A relation from a different original Generator or a previous dataset does not verify as a relation for the new dataset.

4. **Single-context action statistics.** `CellHeadActionOnlyStatisticsV1::from_samples` validates a complete binding, source scope, head scope and action/target/route declarations. `merge` retains exact equality of those objects. `CellHeadFitSampleV1` has no per-row grant or scope field: its row ID and source digest are explicitly caller assertions. Its genuine batch checks are numerical compatibility checks, not permission or independent-event checks. The private statistics core is not a public admission bypass.

These are intentional narrow contracts, not evidence of a bug to fix by relaxing equality. Source locations: [terminal consumer](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd88f25af3694415eb842752ae22f6d27a8eff3d/codex-rs/hepta-agentd/src/shared_terminal_cell.rs), [bound training](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd88f25af3694415eb842752ae22f6d27a8eff3d/codex-rs/hepta-agentd/src/shared_terminal_bound_training.rs), [terminal owner profile](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd88f25af3694415eb842752ae22f6d27a8eff3d/codex-rs/hepta-bellman-operator/src/owner_terminal.rs), [signed relation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd88f25af3694415eb842752ae22f6d27a8eff3d/codex-rs/hepta-agentd/src/shared_terminal_source_binding.rs), [action statistics](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd88f25af3694415eb842752ae22f6d27a8eff3d/codex-rs/hepta-neuron/src/cell_head_action_only_statistics.rs).

### Exact online signing cost

Adding rows changes the frozen dataset digest. Existing V1 relations for retained Decisions then require signatures over new relation payloads from those original Generators. Reusing their signatures while editing or omitting `dataset_digest` is invalid.

For an append-only stream of `b` rows per round and a freshly frozen cumulative dataset at every round, the complete relation sets contain `b, 2b, ..., Tb` entries. Without an already authorized different protocol, the total number of dataset-specific relation statements is

`b * T * (T + 1) / 2`.

This counts required signed statements in that scenario; it is not measured wall time, a universal lower bound, or a claim about unrelated batching implementations. V1 does not directly bind a model parent. An unchanged dataset does not need a new relation merely because a head changes. A replacement must not introduce that unnecessary parent dependency into the immutable source-fact signature.

Separating reusable source facts can reduce repeat **Generator** attestations to one per unchanged admitted origin, subject to trust and revocation policy. It does not remove current grant checks, cohort admission, feature compatibility checks, evaluation, or the work of retaining exact membership. If the actual source permission covers only the current cohort, the next cohort still needs new permission. In that case a constant Generator-attestation count does not imply constant source-owner authorization work.

## 3. Three statements with different owners and lifetimes

The following are proposed interfaces, not existing types or generated credentials. Each signed domain or stored schema would need a fresh namespace and exact controls. Old dataset-bound V1 signatures remain valid only under their original interpretation.

| Statement | Issuer and immutable binding | Reuse rule |
| --- | --- | --- |
| `GeneratorOriginFactV1` | The actual Generator attests the immutable source event, original source version/support, actual provider/tool attempt linkage, exact input/output commitments and the frozen interpretation/catalog needed to identify the observed action. The actual owner resolves the origin; the claimant does not mint uniqueness by naming an ID. | It does **not** bind future parents or membership sets. The same fact may be reused while its evidence remains authentic and active under the applicable trust/correction/revocation rules. A changed event, source revision or claimed material is a different fact. |
| Current source-use permission | The actual source owner grants an exact source revision to the actual consumer/workspace, purpose, parameter scope and artifact recipient, with its expiry and revocation semantics. Existing `SharedExperienceUseV1` is the local owner-read form. | Different users have different grants. Each must cover the actual destination. A current single-cohort permission cannot become a permission for arbitrary future cohorts. Introducing an explicit family-wide grant requires an issuer-approved new grant contract, not reinterpretation of the current string. |
| `CohortRowAdmissionV1` | The actual admission owner commits this fact and this current permission to one fixed-parent cohort, recording the precise feature/input/target commitments and canonical membership identity. The cohort contains actual parent/artifact and coordinate semantics, frozen readouts, candidate ordering and objective plan. | A new cohort requires a new admission decision. Data-fact reuse and source-permission reuse are assessed separately. The admission owner can sign or durably witness membership without asking the original Generator to assert a future training parent. |

A real stable fact needs more than `row_id`, input hash, thread/turn/call, a declared user ID or a self-selected signing key. The actual output occurrence and execution attempt have different jobs: retrying execution of one recorded observation must not create another origin contribution, while the actual execution receipt must remain bound to the new attempt. Different actual output occurrences also do not automatically establish statistical independence. The original per-output material/attempt chain, including retry identity and a frozen action catalog, must be supplied by the actual capture owners. This stage does not claim that chain is already wired into Replay or Cell training.

Historical authenticity and current usability also differ. The production LedgerWriter authenticates facts when admitted and retains active canonical records. A reusable fact must not bypass a later correction, unlearning lineage or current trust requirement merely because a historical signature was valid once. The new protocol must explicitly define its historical-key and revocation rules and use actual owner readback. No such rule is inferred by silently calling an old verifier with a convenient timestamp.

## 4. Smallest useful implementation slices

### A. Bounded multi-source *verification*, with real supplied prerequisites

A new Agentd-owned path can accept a bounded list of references to **configured** source owners and policy IDs, together with an exact Decision-to-source mapping. It should not accept arbitrary database paths or caller-owned source objects as authority. It can:

1. Read each referenced source through its actual `read_shared_experience`, for the native consumer and exact purpose. Retain each source use independently; do not require source policy identities to be equal.
2. Enter the configured learning sink's synchronous `with_writer` callback after Memory awaits have completed. Read exact active records and the current verifier from that one writer. Keep the existing runtime identity and admission checks.
3. For a narrow multi-source terminal variant, verify exactly one original-Generator relation per Decision against that Decision's assigned source. Reject missing/duplicate mappings, unreferenced sources, wrong source versions, wrong original Generator and incomplete dataset coverage. Existing V1 payloads can be checked unchanged for their original dataset; a new aggregate relation-set domain binds the entire canonical mapping. This does not yet remove dataset-specific re-signing.
4. Retain signatures and all independent source dependencies. Revalidate every source and the ledger before and after the applicable train/publication/load boundaries, and before use. Preserve the distinction between a durable publication acknowledgement and a usable model handle when a later check fails.

This slice can verify legitimate independently supplied source grants without inventing new grant semantics. It remains the narrow terminal profile if it uses `freeze_terminal_cell_from_owner_v1`; different run snapshots are still refused. It is useful only when actual grants, original Generator signatures and current owner records exist. Tests with fixture authorities demonstrate local mechanics, not deployed consent.

### B. New per-row admission for action imitation

The production cross-user action path needs a separate typed owner composition, not `V1Stats::merge` with its checks removed. Proposed inputs are actual owner-borrowed source facts, current purpose uses, actual configured encoder batches, and a reviewed derivation of one-hot labels from the captured action/catalog. Agent/run/principal and per-row grants stay in row provenance; common feature and target semantics go in the family/cohort.

The numerical kernel can remain private. A new admitted-statistics path inside the existing statistics module tree can consume an opaque owner-created row set and call the same checked accumulation algebra. It must not expose a constructor that turns arbitrary serialized vectors, public `CellHeadFitSampleV1` IDs, or caller-supplied grant fields into admitted rows. Bounds on rows, widths, target channels, arithmetic and complete parent validation remain intact. The exact new semantic-family profile must not be confused with the current V1 full-context profile.

The source fact, feature extraction and target extraction need separate equality checks. Matching a feature-space digest does not show that the real encoder processed the authorized original input. A valid one-hot vector does not show that the teacher chose that action. Source `MemoryVerification::Verified` is an owner state, not an independent accuracy theorem.

### C. Durable membership before contribution or credit

The admission owner should use one canonical origin/cohort membership key, not a claimant row ID. In the same owner's serialized journal, immutable intent and the bound source/target material are committed before a confirmed new admission ticket can be returned. Exact replay returns stored membership; changed material conflicts; an unknown commit acknowledgement is read back and does not authorize a second contribution. This uses the same uncertainty discipline as the existing computation admission work, without claiming its store is already a source-admission implementation.

This closes at most the one-owner duplicate boundary. Copying an old admission store or starting another owner can still duplicate local tickets unless a non-cloned authoritative registry/fence resolves ownership. Current per-owner Memory and learning witness mechanisms are useful components, but their existence alone does not establish a global contribution catalogue, a non-resetting sequential-testing budget, a unique beneficial output, or reward eligibility. The prior stage's SQLite-copy negative control remains applicable.

## 5. Currentness and concurrency claims must stay narrow

The Memory API reads a coherent policy/Memory snapshot, commits that transaction, and returns an owned use. It does not keep a source transaction borrowed across model fitting. The terminal runtime deliberately avoids holding the learning mutex across Memory I/O; its synchronous writer callback prevents callers from returning a writer guard or future. These are reasonable local boundaries, but they do not create a single atomic snapshot across several independent Memory stores and the learning owner.

Fresh reads before/after an operation can refuse a stale candidate. They cannot prove that no source was revoked at any instant between all those reads, nor can a copied receipt exclude a source-owner crash/rollback. If the intended contract needs a linearizable use decision, that decision must occur in an actual source-owner authorization transaction or under an explicit reservation/revocation protocol. The resulting admission receipt can then distinguish an authorized historical use from current permission for future use. A constructor or more timestamps cannot provide that protocol.

The minimal verification slice should claim exactly what the current reads establish. A multi-owner atomic current-cut protocol is a separate design and implementation obligation; this stage does not recommend holding several SQLite write transactions and the model/ledger locks across asynchronous work to disguise it.

## 6. Falsifiable short controls for the next implementation

These are **planned actual-owner controls**, not results run in this stage. Each should target a concrete boundary and preserve the old negative cases.

| Control | Required observation |
| --- | --- |
| Two actual Memory stores independently grant one native consumer the same exact destination. | Current uses have distinct source/policy identities; a new multi-source verifier accepts both only with the complete legitimate per-row Generator relations. |
| Recall, wrong consumer, workspace, parameter scope or artifact recipient. | Actual Memory read rejects each; numerical compatibility does not turn it into training permission. |
| Revoke/correct one source between the initial read and final candidate check. | That candidate is withheld or its usable handle closed; any already acknowledged publication receipt is retained as recovery evidence. |
| Equal text under another owner or another Memory revision. | The original relation fails exact source binding. No content-hash shortcut substitutes the owner or revision. |
| Change the cumulative dataset while retaining previous V1 relation signatures. | V1 verification fails; a new protocol must not report those old signatures as valid for the new dataset. |
| Correct relation signed by a different current Generator. | Original principal/controller/credential/key/scope/epoch checks reject it. |
| Different run snapshots through the old terminal path. | The original profile still rejects heterogeneous state. |
| Genuine batches from distinct runs through old statistics. | Old full-context merge still rejects. Any new admission path separately verifies each row's actual grant and origin. |
| Same trusted origin, changed caller row ID or repeated execution of that origin. | The same owner's durable membership remains one contribution; actual execution receipts stay separately bound to each attempt. Until a trusted origin exists, this control must remain blocked rather than minting one in an adapter. |
| New parent with only a single-cohort source permission. | New admission refuses until actual new authorization is supplied; immutable data-fact reuse alone is insufficient. |
| Lost admission acknowledgement, reopen and immutable material mismatch. | Readback only, no new ticket on retry, and conflict on altered material. |
| Independently restored/copied admission store. | No global uniqueness or fresh testing budget is claimed without the authoritative external owner/fence. A local green control does not close this case. |

## 7. What can be claimed now

The current code has useful local primitives: exact-purpose grants, coherent source reads, original-Generator relations, active ledger records, authenticated trust distributions, genuine configured-encoder batches, and bounded exact statistics. The missing pieces are identifiable production interfaces and owners, not an instruction to relax current checks.

The next small code slice can be a bounded multi-source verifier that consumes real pre-existing grants and retains their distinct dependencies. General cross-user online action learning additionally requires the three-statement admission path, real grant/issuer composition, actual source-attempt-to-label/input binding, exact feature semantics, durable duplicate handling and evaluation/credit owners. None of these is supplied by the fact that the numerical moments can be added.
