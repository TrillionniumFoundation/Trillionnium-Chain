# Durable qualification state through the existing checkpoint owner

The current application profile is V2, including permanent training/calibration
exposure. The [2026-12-21 correction](EXPOSURE_HISTORY_V2.md) describes its new
namespaces and the explicit refusal of an existing V1 checkpoint in the same
owner scope. The historical V1 runs below keep their original source identities
and results; they do not establish V2 behavior. No existing ledger has been
migrated, reinitialized, or given a new lifetime allowance.

Continuation of the [sole development plan](../../docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md),
2026-12-19 America/New_York. The source baseline is
`ed9b421b058a10b35ce6029ecab774fd021a7ed0`; execution records identify the actual
new source files and native binary separately.

## Implemented boundary

[checkpoint_owner.py](checkpoint_owner.py) now persists the paired-episode
qualification lifecycle through the existing native
[ExternalCheckpointAuthorityV2](../../trillionnium/crates/trnm-checkpoint-store/src/lib.rs).
Candidate reservation, challenge exposure, terminal results, aborted attempts,
study closure and lifetime statistical allocations have one native CAS head.
The adapter does not maintain a second mutable HEAD, transaction journal,
payment ledger or model registry. Its private directory contains immutable
content-addressed evidence objects and a materialization lock. That lock only
serializes artifact capacity checks and file publication; it cannot choose or
advance the qualification state.

The [executed snapshot](durable_owner_evidence/run_002/result.json) passed all
33 controls, including 11 that use the actual native daemon. This is a component
execution result. It is not an ordinary agent-capture integration, an authenticated evaluator,
a model installation path or an independently administered decentralized service.
Every returned operation keeps execution, independence, disclosure, reward,
consensus-work and production-activation permissions false. The existing Hepta
owners must still supply the actual authorized learner, evaluator, selection,
installation, withdrawal and subsequent-use chain.

The original [pure gate](useful_learning_gate.py), its schemas and its statistical
receipts remain unchanged. A durable terminal event contains the original gate
receipt in `result.gate_receipt`; its digest still exactly equals the gate state's
terminal digest. Wrapper metadata is outside that receipt. No historical pure
test is relabeled as a native execution.

## One scope, multiple studies and no budget reset

The receiving owner pins `OwnerPolicy` before initialization: its owner scope,
lifetime alpha allowance, maximum study count and maximum operation count. The
policy digest is part of every native checkpoint. A different policy cannot read
or advance the existing scope through this adapter.

`open_study` accepts a complete validated `Plan` only when the previous study is
closed. Its study scope must equal the policy's deterministic next ordinal. The
whole study allowance is charged immediately against `lifetime_alpha_ppm`, and
the sum of all closed-study and current-study allowances is checked on every
readback. Closure, failed execution, unused remaining trials, a changed parent,
a new author or a new root-work alias cannot refund that allowance.

The exposure inventory is global to this owner scope. Opening a new study feeds
all previously exposed identities into the original gate. Changing a plan or
parent therefore cannot make an old group or source fresh again. This is exact
known-identity accounting; it does not recognize hidden common controllers,
semantic near-duplicates or correlated users. An administrator can create a
different scope on a different service; these components cannot discover that
external act. The owner authorization and scope policy must prevent it when
claiming one lifetime bound.

For study `s`, let its charged allowance be `delta_s`, with
`sum_s delta_s <= delta_lifetime` on every admitted history. The existing gate allocates
`delta_s / (K_s t(t+1))` per comparison in trial `t`. Conditional on the gate's
freshness, within-comparison independence, fixed-candidate and real-execution
assumptions, the union bound gives

\[
\Pr(\text{any false lower-bound assertion})
\le \mathbb E\!\left[\sum_s\sum_{t\ge1}\sum_{k=1}^{K_s}
\frac{\delta_s}{K_s t(t+1)}
\right]
\le \mathbb E\!\left[\sum_s\delta_s\right]
\le\delta_{\rm lifetime}.
\]

This expectation is necessary when later study budgets or rosters depend on
earlier outcomes. Each allowance and roster is frozen before that study's future
challenges, and conditional expectations plus the pathwise durable budget bound
give the same lifetime conclusion. No independence between studies is required.

The new state owner makes the finite allocation sum and exposure continuity
durable. It does not establish the statistical assumptions from file identities.
Integer-ppm allowances cannot be rounded upward to extend a depleted budget.

## Transition and recovery contract

Each operation carries an opaque nonzero request ID, the exact expected native
checkpoint checksum, operation name and complete payload. Canonical request
identity includes every field. Reusing an ID with different bytes rejects,
including a JSON Boolean substituted for an integer. Repeating the exact request
returns its original result even after later operations have committed. The reply
also reports the current checkpoint, so historical idempotency is never confused
with a fresh reservation.

The transition sequence is:

1. Load the actual native checkpoint and verify its complete application profile.
   Read the pinned immutable state, policy and latest event. The supplied expected
   checksum must equal this loaded head unless the exact request already committed.
2. Run the original gate transition. Reservation freezes the full candidate and
   consumes its trial number. Challenge registration additionally requires the
   exact pending reservation digest. Finish requires the exact pending challenge
   digest. Abort requires that same current pending identity.
3. Write the complete event and next state as private immutable objects. Each file
   is synced before no-replace publication; the containing directory is synced
   before any CAS can name those objects.
4. Send the existing native exact `compare_and_advance`. The native owner appends
   and syncs its existing journal and publishes its existing crash-recovery anchor.
   Its generation must increase by one and its predecessor must be the complete
   expected native checkpoint checksum.
5. Load the native head again and find the exact committed request in that head's
   state. Only this readback produces `committed=true`. An unavailable or ambiguous
   readback returns `CommitUncertain`, without a disclosure result. Retry the
   identical complete request; do not allocate another study or trial identity.

The native CAS is the linearization point. Two callers that read the same source
head cannot both commit distinct successors. One wins; the other observes either
its own exact already-committed request or a conflict. A stored event object by
itself is not a commit, because no native head may reference it. This also explains
why a crash after materialization but before CAS does not consume a trial, while
a crash after CAS cannot refund it. A lost successful response can be recovered
from the exact committed request, without repeating the trial transition.

Malformed or incomplete evaluation leaves its already-reserved trial pending.
Closing a study with a pending trial rejects. A complete gate failure produces
`NoUpdate`; incomplete execution requires an explicit `abort` evidence root.
Neither state erases the candidate, exposed groups or spent trial index. The
actual parent stays pinned; no path here mutates model CURRENT.

## Native wire and fresh application profile

[checkpoint_transport.py](checkpoint_transport.py) implements a bounded client of
the existing `CP2R`/`CP2S` Unix protocol. It sends the existing 672-byte
`TRNMCP02` values and uses the existing checksum domain. Native admission decodes
and checks those bytes itself. There is no modified signed format, native journal
grammar, production namespace or consensus numeric rule.

The new application profile is
`trajectory-useful-learning-checkpoint-profile-v2`; its immutable JSON object
domain is `trajectory-useful-learning-owner-object-v2`. All fields of a loaded
checkpoint must exactly equal the profile reconstruction, not merely have a
valid generic checksum. The generic checkpoint slots have the following explicit
meaning for this dedicated scope:

| Generic checkpoint fields | Meaning in this application |
|---|---|
| Scope, generation, predecessor | Externally pinned qualification owner scope; every committed operation's index; exact prior checkpoint checksum. |
| Authority journal ID and verifier profile | Stable logical trial-state identity and this new application profile. This does not assert another physical journal or signer. |
| Authority state and record-chain checksums | Current immutable qualification snapshot and current transition event. The event binds the actual prior checkpoint and prior snapshot. |
| Host config and authority-binding manifest | Immutable `OwnerPolicy` digest. |
| Projection profile | This application profile digest. |
| Committed-head row, recovery closure and application state root | The same complete current immutable snapshot. Earlier evidence remains reachable through its request/event inventory and closed-study references. |
| Application block ID | Current event identity; no blockchain block is claimed. |
| Authority revision, application height and generation | The operation generation, with no chain-height interpretation. |
| Application timestamp | Zero; no authenticated clock claim. |
| Effect journal, profile and watermark | Stable explicitly disabled-effect identities, sequence zero and empty-effect frontier. No external effect or signing event is fabricated. |

The native checkpoint service and this adapter must be owned by the authorized
local controller. Access to a generic raw CAS socket is not permissionless model
admission. The adapter is the sole application writer for its dedicated scope;
granting arbitrary local writers the same raw socket would grant them that
owner's mutation ability. Distinct subprocesses in the controls are not distinct
administrators, independent evaluators or a Byzantine quorum.

## Cold restart and failure-domain limit

The native authority retains its original recovery rule: a cold reopen requires
an independently retained **full-journal checkpoint**. The sibling local anchor,
an application snapshot checksum, a per-scope generation or a checkpoint derived
from the journal being reopened is not a substitute. Use the original
`journal-checkpoint` export and `reopen` commands with the actual recovery
custodian's pin. The adapter neither creates nor weakens a recovery bypass.

The controls execute an explicit fresh-pin cold reopen and rejection of an older
pin. They also kill a separate application process immediately before and after
the actual native CAS. They do not prove arbitrary authority-crash availability:
if the authority dies after a new journal append and no suitable external pin
was retained, its original reopen fails closed. An operational external checkpoint
custodian and its update/reconciliation policy remain necessary. Placing two
directories on the same test host does not establish independent fault domains.
Rolling all authoritative and external copies back together is not detected by
this component.

Missing or damaged current evidence refuses readback. The adapter never treats
that situation as an empty owner or initializes another budget. It provides no
automatic garbage collection, checkpoint migration or fallback owner.

## Bounds and remaining admission requirements

The original group, exposure, plan and trial bounds remain in force. Additional
adapter bounds are 32 MiB per canonical object, at most 16,384 materialized files,
512 MiB of retained file bytes, at most 1,024 studies and 65,536 operations per
policy. Default policy limits are 128 studies and 4,096 operations. A lower local
materialization limit may cause earlier refusal. Failed-CAS objects and interrupted
temporary writes count against capacity; they are not silently deleted or ignored.
Operation admission reserves sufficient remaining slots for the terminal
transition and study closure: a new reservation requires four slots, a challenge
three, a finish/abort two, and closure one. Opening a study requires its own slot
and a closure slot. Exhausting the logical operation limit therefore cannot
consume the last slot by admitting another challenge or strand an admitted trial.
Artifact creation uses a bounded wait on the local materialization lock. Unix
response frames remain at most 4,096 bytes with an overall response deadline.

Capacity exhaustion is an operational refusal, not a fabricated `NoUpdate`, an
abort or a refund. An already-pending trial remains spent and pending. The
authorized resource owner must admit sufficient retained capacity before actual
data disclosure and arrange an explicit archival/recovery procedure for a longer
service lifetime. This finite snapshot implementation is not an asymptotic
scalability claim or a measured high-throughput storage system.

The following remain external: complete model-artifact availability, authentic
candidate execution and resource counters, current consent/withdrawal, hidden
challenge custody, representative independent sampling, unknown-controller
resistance, local release selection/install/readback, consumer benefit and public
payment/work qualification. The native statistical-state component cannot turn
reported loss values into those facts.

## Reproduction

From the repository root, first use the pinned toolchain and original native
workspace graph:

```sh
bash scripts/project-preflight.sh
cargo build --locked --manifest-path trillionnium/Cargo.toml \
  -p trnm-checkpoint-store --bin trnm-external-node-checkpoint-v2
TRNM_CHECKPOINT_BIN="$PWD/trillionnium/target/debug/trnm-external-node-checkpoint-v2" \
  PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
  -s qualification/trajectory-useful-learning -p 'test_*.py' -v
```

Use the actual binary path if the environment has a different `CARGO_TARGET_DIR`.
The native suite fails explicitly when the binary is absent; it has no simulated
CAS replacement and no automatic skip. The scores and cost values are synthetic
fixtures. Their statistical outcomes do not measure any model's efficacy.

## Observed execution

The [machine summary](DURABLE_OWNER_RESULT.json) links both original observations:

| Observation | Actual outcome |
|---|---|
| [run_001](durable_owner_evidence/run_001/result.json), local executor | 22 non-daemon controls passed. All 11 native fixture starts refused Unix socket bind with `Operation not permitted`, before reaching their behavioral assertions. The aggregate run failed with 11 setup errors. Raw failure output and its original exact source copies remain retained. |
| [run_002](durable_owner_evidence/run_002/result.json), authorized desktop Linux | All 33 controls passed, no skips: 11 native daemon controls, six immutable-object/profile controls and the original 16 statistical controls. `unittest` reported 11.458 seconds; the wrapper observed 11.6465 seconds. |

Both attempts used native binary SHA-256
`e8fd925bb8a71ff0c5d37e78f606bff8b55157fc7ffe7feda19e7405f1a9ea14`.
The successful host reported Python 3.12.3 and glibc 2.39. Its runtime job finished
with exit zero, complete durable output and no timeout. The transferred binary
and all six Python source files matched their pinned hashes before execution and
were unchanged afterward. The only test-source change between the attempts adds
cleanup when fixture startup itself fails; it changes no gate or native assertion.

The successful controls exercised real candidate/challenge/terminal commits,
two concurrent writers, request replay after later commits, incorrect plan and
pending identities, changed-policy refusal, complete `NoUpdate`, abort and
cross-plan lifetime accounting, exposure preservation through a fresh-pin cold
restart, old-pin refusal, a lost successful CAS response, unavailable readback,
application-process death on both sides of native CAS, incomplete materialization,
missing current evidence and reserved terminal/closure capacity. Original gate
receipt digests were read back from the committed state and compared exactly.

Both executions used one controller and synthetic loss/cost fixtures. They do not
authenticate a model run, an independent evaluator or a separately administered
recovery custodian. No native store, transport deadline, recovery freshness rule,
production flag or local sandbox setting was relaxed to obtain the successful run.
The original environment refusal remains a failure observation.

The source/binary identities, exact commands, raw output and observed controls
are retained in each execution record. A source-only review is not a native pass,
and a later committed or dependency-updated source must retain these original
execution identities and receive its required separate validation.
