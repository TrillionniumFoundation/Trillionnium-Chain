# Cross-repository owner and bootstrap audit

This audit locates executable integration boundaries. It does not qualify a
cross-user learning effect, production adoption, reward or consensus work.
No historical Python producer is added to the current Hepta candidate.

## Exact source identities

| Source | Inspected identity |
| --- | --- |
| Chain composed evaluation guards, PR #1070 | `47bf9c623ba0fd3385199bcb5ec3f330ee8b876e` |
| Same Chain content tree used locally | `0472eb0ea1655c5e764a064545713b92cc59c761` |
| Hepta native owner candidate, PR #8052 | `8f3ad9ed419dd9017fdf13c117a752649bfd8ead` |
| Hepta later Cell-edge repair, PR #8053 | `4bc24cc98e5ed93657a8f53b2df42b56ceee9d32` |
| Separate Python Circuit producer, PR #8045 | `b3b74814f230134bcce7b977cac0790c38be8e37` |

The local native checkout has all 6,583 tracked Rust files materialized and no
tracked Rust changes. The [31 inspected source hashes](audited-source-files.json)
pin the files used for the call graph below. The independent GitHub
[source-continuity comparison](hepta-source-continuity.json) shows that the only
Rust differences from `8f3ad9e` to `4bc24cc` are `cell_edge.rs` and its tests;
the owner and worker files below are unchanged. This inventory is not a claim
that every Rust file was manually audited.

The producer and native branches diverge from
`08467b226d85689c6facf5140412e6c567e4a8d2`. The comparison of `c52705b` to
`b3b7481` reports 1,782 producer commits ahead and 9,222 behind. The current
native ancestry's path history for `scripts/cell_experiments` is empty. The
observed absence does not establish that a later cleanup deliberately retired
that package; these are separate development lines.

## 1. The Chain Python execution dependency is absent

`scripts/dev_circuit_evaluation.py::prepare` copies the actual
`source/scripts/cell_experiments` package into a private job. It compares the
complete Python source listing before/after staging and execution.
`scripts/dev_intake_evaluation.py::preflight` imports `paired_cold`, and the
owner-source path imports `paired_source_dispatch` and `paired_source`.

GitHub file reads at the native candidate and default main return no
`scripts/cell_experiments/paired_cold.py`. An isolated import with the native
candidate's scripts directory fails with `ModuleNotFoundError`;
[the original failure is retained](missing-current-producer.log).
Changing a release manifest cannot supply the missing implementation.

The Python package's actual supported model families are the `coding_sft` causal
LM model and `hepta-local-routed-circuit-v1`. Its Circuit binds actual model
files, native-chat token inputs, router plans, per-Cell limits and runtime
implementation. Neither a strict SourceSet Cell-head artifact nor a native
tabular terminal artifact is accepted as a substitute.

## 2. The original-owner authorization barrier is deliberate

In the exact `b3b7481` producer, `paired_intake.require_engineering_scope` only
accepts `engineering_fixture`; otherwise it raises
`ORIGINAL_TURN_VERIFIER_REQUIRED`. This guard is called before private-material
reads, source training, release and later consumer operations.
`paired_source_dispatch.authorize` also requires the final source report to
have `owner_intake` scope. An engineering report can exercise its integrity and
quality checks, but cannot pass the final original-owner dispatch gate.

The seven original `test_paired_consent_boundary` methods passed independently.
They check owner install, historical owner databases, old native consent
receipts, relabelled engineering settings, source scores, freeze witnesses and
retained adoption readback. The staged compatibility suite below includes them.
Removing the guard or accepting a caller-supplied scope would bypass the
missing original-runtime verifier; it would not implement that verifier.

## 3. Current native call graph and the real process boundary

| Existing entry | Actual behavior | Missing production connection |
| --- | --- | --- |
| `hepta-agentd/src/main.rs` | Loads ordinary `AgentdConfig`; explicitly attaches intelligence and plasticity options | No product intuition owner or SharedTerminal bootstrap construction |
| `AgentdConfig::with_intuition_policy_host` and `with_shared_terminal_runtime` | Verify exact agent/generation, product readiness and the same `Arc<IntuitionPolicyLearningSink>` | No non-test ordinary caller constructs this composition |
| `SharedTerminalRuntimeBootstrapV1::new` | Creates a bounded queue and one runtime owner; `runtime.rs` runs an attached owner | Requires live Memory, original LedgerWriter and artifact owner objects |
| `hepta-infer-worker-host/src/bin/hepta-infer-worker.rs` | Executes `AppServerModelDriver::run` or `run_intelligence` with its independently configured FinalUse authorizer | Does not call either learning-capture wrapper |
| `run_intelligence_with_durable_learning` | Runs the real durable inference driver, journals capture intent, calls the external Observer, journals returned signatures, commits the original owner | No non-test constructor/caller supplies its learning configuration |
| `UnixNativeTerminalObserverV1` | Bounds requests/timeouts; checks protected socket ancestry, UID, inode and connected peer; owner verifies returned signatures | Only a client is present; no non-test product Observer service implementation was found |

The most direct existing executable composition is the integration harness
`hepta-agentd/tests/support/native_capture_driver_host.rs`. It really starts
Agentd and obtains its runtime handle, but provisions test authorities, a test
source policy and a mock model provider. Its authority inputs cannot be
promoted to product identities.

`SharedTerminalRuntimeHandleV1` contains a process-local Tokio sender. Its
requests include opaque prepared capture tokens, candidate objects and open
file handles. It is explicitly not a public wire protocol. The separately
launched inference worker cannot obtain this handle from a CLI string.
Adding one daemon flag therefore does not connect the two existing executables.
Also, `hepta-infer-worker-host` already depends on `hepta-agentd`; adding the
reverse production dependency would create a crate cycle. The current reverse
edge exists only in Agentd's development dependencies for integration tests.

## 4. Existing genuine turn capture is still not training consent

`NativeTurnObservationOwnerV1` can be explicitly attached with
`AppServerModelDriver::with_observation_owner`. Only the live native run path
privately constructs `NativeObservedTurnV1`, after durable settlement. It binds
the original serialized `TurnStartParams`, actual terminal DTO, accumulated
output, agent generation and operation correlation. Recovered journal JSON has
no public constructor that can recreate this provenance.

The owner retains at most 256 records and 16 MiB of payload, with a 2 MiB bound
per record. It is process-local, optional and `DENY_ALL`. Capture does not prove
answer correctness, permission to train/share, all tool/token deltas or pinned
remote provider weights. The ordinary worker CLI does not attach this owner.
An old Python trace cannot be relabelled as this opaque native observation.

The separate native terminal learning path additionally requires the original
signed `ProductionDecisionV2`, a current Memory Replay policy and independently
signed Observer outcome/relation evidence. These are different boundaries from
the disabled Python `hepta.paired-learning.consent-readback.v1` path. No checked
adapter converts one family's opaque provenance and authorization into the
other family's admitted training input.

## 5. Exact authority inputs needed by a functioning composition

| Owner | Existing typed input | Why a new JSON claim cannot replace it |
| --- | --- | --- |
| Fleet/Agentd | Registered agent, workspace, live spawn generation and current automation admission | Bootstrap is fenced to the live owner |
| Learning ledger | `LedgerWriter` recovered from its durable or segmented backend, independent `LedgerWitnessStore`, `ActivatedLearningTrustV1`, directory handles | Recovery and original trust activation must precede appends; a second writer is not permitted |
| Intuition policy | `AgentdIntuitionPolicyPinsV2`, verifier with exactly the ledger's trust digest, same shared learning sink | Policy/model/scorer/calibration/OOD/risk pins are selected by the host |
| Memory | Source `CognitiveStore`, authenticated `FederationConsumerAccess`, Replay parameter scope and current policy | Reading a source or setting a training flag does not issue a source grant |
| Artifact publication | Existing `ArtifactOwnerTrustV1`, signed writer lease, required current head when reopening, withdrawal registry and storage binding | Publication must retain actual current owner/witness state |
| Original Decision | Committed production record and its original Generator evidence | A model response or transport completion is not the original Decision |
| Observer | Existing authorized principal, protected Unix endpoint, independently produced outcome and relation signatures | The capture client owns no private key or verifier authority |
| Later effect | Independent exact FinalUse grant/nonce state for the selected actual runtime operation | Prediction, publication and selection do not mint effect authority |

A safe implementation can consume these existing authorities; it cannot
manufacture missing signers, witnesses, Replay grants or original user consent.
This audit found no single small source patch that closes the ordinary product
path with the currently supplied authority inputs. A new unconnected descriptor
or convenience constructor would not close this gap.

## 6. What the native cross-consumer path already does

For the **tabular terminal** family the existing sequence is:

1. Original A owner records its independently signed Decision and Outcome,
   freezes the original dataset, and executes `TrainBound` with signed source
   relations. The result is an immutable `SharedTerminalCandidateV1` containing
   a `TabularOperatorArtifactV1`.
2. The existing artifact owner publishes that exact payload with its signed
   admission, current-head relation and operation receipt. Readback retains the
   actual acknowledged publication.
3. B obtains its own current Replay grant to the same source support. B's
   independently activated evaluation ledger supplies the evaluation dataset,
   sealed product qualification and current selection.
4. `prepare_cross_owner_terminal_reuse` verifies A's original lineage, both
   actual owners, the current artifact registry, all independently signed
   producer/evaluator/selector relations and B's exact consumer. Owner locks use
   a total order; Memory I/O precedes them; final time checks follow expensive
   verification.
5. `load_preview` loads the exact acknowledged payload through the existing
   pinned loader. `predict` revalidates current ownership, grants, revocations,
   original credentials and selection before bounded read-only use.

The result remains `DENY_ALL`. The signed `final_use_binding` is an obligation
for another effect owner, not a consumed grant. There is no ordinary product
caller for this preview route. It does not consume the current strict SourceSet
head candidate or a Python Circuit bundle, and it is not evidence of a new
independent B success or C retention. The strict SourceSet owner is a different
library composition: Memory entry, original reserved journal preview, external
ModelUpdate lease, reentry of the same journal and fit under its actual owners.
Its lease explicitly excludes publication, adoption and FinalUse.

## 7. Chain boundary after a real operation exists

`trnm-pon-node/src/store/task_operation_v2.rs` already owns the bounded service
sequence: reserve the frozen binding; `begin` once; dispatch only on `New`;
record actual immutable cost/outcome; complete; bind delivery to the original
signed provider result; record and reobserve native payment. Pending/Done
cannot redispatch, and local operation history survives reorganization.

This path does not create target authorization, original user provenance,
independent utility or later model use. Its service fee can pay a valid NoUpdate
result. The read-only completion/iteration joins cannot turn a service receipt
into a learning-improvement reward or consensus credit.

## 8. Historical compatibility investigation, including failed attempts

The [exact source/fixture roster](closure.json) stages a dependency closure only
under a separate scratch directory. It contains 38 production Python modules
and 34 original test modules: 72 files, 720,667 bytes and 18,702 lines. The first
production entry closure alone is 37 files, 417,914 bytes and 11,209 lines.
Tests add `paired_observation`; no `hepta_cells` or Rust import is required.

The tests additionally reference five historical qualification directories.
Their 57 preserved fixture files total 988,998 bytes. These include four pinned
archives, source retention and historical exposure/model materials. The
`prospective_exposure` module also has an explicit fixed candidate/catalog
dependency outside the Python import graph. None of those historical files is
copied into this Chain evidence directory or the current Hepta tree.

| Actual attempt | Result | Interpretation |
| --- | --- | --- |
| Native candidate import | Exit 1: package absent | Real execution dependency break |
| First isolated Python closure | 176 methods: 111 pass, 53 errors, 2 failures, 10 skipped | Missing historical fixture paths; two multiprocessing failures came from this audit's stdin test harness |
| Complete historical fixture closure with a file-based runner | 176 methods: 165 pass, 1 error, 10 skipped | Remaining error is missing `torch`; skipped tests require the absent offline tensor/tokenizer stack |
| Original per-Cell cap, online and runtime-binding suites on the staged closure | 20 methods pass, no skips | Historical scripted engineering compatibility only |

The [initial summary](test-closure-initial-harness-summary.json),
[initial raw log](test-closure-initial-harness.log.gz),
[completed-dependency summary](test-closure-summary.json),
[completed-dependency raw log](test-closure.log.gz),
[file-based runner](run_closure_tests.py) and
[20-method original output](circuit-20-compatibility.log) preserve the failures
and exact test boundaries. The current environment has NumPy but lacks Torch,
Transformers, PEFT, Tokenizers and Safetensors. No new tensor inference, model
training, source exposure, runtime adoption or payment was executed here.

No old capture is renamed as a new execution. No bundle or runtime identity is
refrozen in this audit. Any future restoration must use the actual admitted
source/runtime snapshot and a fresh operation; source hashes alone do not
establish that an execution happened.

## 9. Next implementation order

First choose the actual native model family and its original owner path. Then
attach one product host composition to the original live Ledger/Memory/artifact
owners. Connect the worker capture through an authenticated owner transport or
an actual shared host, preserving the existing process/generation boundary.
Supply the existing protected Observer and source authorization; do not infer
consent from successful transport. Only then train A, evaluate the exact frozen
candidate at B, obtain the independent selection and FinalUse for real B use,
and observe a separately withheld C task and retention. Finally bind the actual
target result and original costs to the existing Chain service operation.

Acceptance must include restart/unknown-result reconciliation without a second
teacher or fit, mismatched original Decision, source withdrawal, stale owner
generation, replayed evaluation, same-candidate reuse across recipients,
payload substitution and effect refusal before a current FinalUse. Passing
these boundaries still leaves independent user benefit and population-scale
learning as separate experimental claims.

The [PR #1070 CI observation](ci-observation.json) records 133 reported checks:
3 successful, 2 skipped, 1 running and 127 queued at that read. No completed
failure was observed, but required checks were not complete. The previously
reported 111 local Chain methods were not rerun for this evidence-only change.
