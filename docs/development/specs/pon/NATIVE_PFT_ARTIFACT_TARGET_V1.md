# Native PFT artifact target V1

## Scope and owners

This component delivers the exact observation bytes of an original native PFT
computation to a configured local artifact target. The target has its own SQLite
file and append history. It returns a checked receipt of those bytes; the
original Task operation journal can then record that receipt after its existing
cost owner has supplied costs.

The original Node, the Task journal, and the artifact target are separate owners
and commit separately. A successful target receipt means that the configured
local target retained bytes. Actual Hepta user consumption, remote target
authentication, physical metering, and native payment require their respective
owners. No qualification or production-activation flag is changed by this API.

The implementation uses the existing native funding and PFT profiles. It does
not reinterpret the binary64 PFT observation as a Q24 Hepta sequence-head model.

## Interfaces

| Interface | Inputs and effect |
| --- | --- |
| `NativeTaskArtifactTargetConfigV1` | Original `NativeBudgetConfigV1`, a nonzero host-selected target identity, and `max_artifacts` in 1–128. The original journal's record limit remains independent, in its existing 1–65,536 range. |
| `NativeTaskArtifactTargetV1::open` | Explicit filesystem path and target configuration. Validates a real regular file, rejects SQLite memory/temporary/URI targets, checks the exact namespace/schema/configuration, and reads back effective WAL and FULL synchronous modes. |
| `query(claim)` | Audits the target's bounded append history and returns checked historical bytes and receipt, or absence. It performs no permission callback or effect. |
| `accept(binding, artifact, check_current)` | Generic low-level byte acceptance. A new record requires the host guard twice, commits exact bytes, and verifies post-commit readback. Repeating an identical record returns historical data without calling the guard. |
| `Node::deliver_computed_pft_task_v1` | Accepts the original opaque `NativePftTaskReadoutV1`, rechecks and retains its exact original preimage, pins the target in the original Node, then invokes concrete target acceptance with current-owner checks. |
| `complete_received(journal, claim)` | Reads the original target again, checks the exact journal configuration and binding, and invokes the existing journal's idempotent Complete. It takes no caller-supplied receipt or output digest. Existing cost records are mandatory. |

`NativeTaskArtifactReceiptV1` exposes the checked binding, artifact, target,
output commitment and receipt. Its fields and construction remain private. It
can be cloned as historical data. It has no public deserializer and grants no
current-use authority. The generic `accept` method does not establish numeric
provenance; the concrete Node wrapper supplies the original PFT binding.

## Namespaces and bounded storage

The target's fresh namespace is `pon-native-task-artifact-target-v1`:

- Application ID `0x504e4131`, user version 1.
- `task_artifact_meta_v1` contains exactly one row, with singleton 1, the exact
  encoded target configuration, the current sequence and the current root.
- `task_artifact_records_v1` contains consecutively numbered append records.
  Each record binds the original claim, task, contract, operation, beneficiary,
  target scope and resource cap to the exact artifact bytes.
- Each artifact is 1–98,304 bytes. Each serialized record is bounded by 99,328
  bytes. The target accepts at most `max_artifacts`, capped at 128, and checks
  uniqueness of claim, task and operation.
- The maximum logical artifact payload is 12 MiB. Record metadata, SQLite
  pages, WAL, SHM and filesystem overhead are additional.

The original Node's fresh namespace is
`pon-native-pft-task-target-intent-v1`:

- `:claim:<hex claim>` binds the exact original operation binding to the target
  identity and full target configuration before any target acceptance.
- `:head` binds the complete retained set. The original Node cold-open audit
  checks every intent against its original V2 Task pin and consumed Begin.
- There are at most 128 intents, each at most 4,096 bytes, plus the head.
  This is at most 512 KiB of logical intent value bytes, not a physical file cap.
- An existing claim must match its original complete intent. Changing the
  target identity, journal configuration or artifact capacity is rejected.

The independent `execute_selected_pft_task_recorded_v1` API preserves the
original `pon-native-pft-task-result-history-v1` format and head. The new
concrete target-delivery path retains results only in the fresh namespace
`pon-native-pft-task-result-history-v2`:

- `:claim:<hex claim>` retains the same checked numerical observation encoding.
- `:target-intents-head` retains the original Node's current complete intent
  head after target binding. Before any intent is recorded, this row is absent.
- `:head` uses the fresh `pon-native-pft-task-result-history-set-v2` domain. It
  binds the complete V2 result set and the optional intent-head witness.
- V1 and V2 together contain at most 128 results; a claim cannot occur in both.
  Every retained intent must refer to a V2 result. V1 history does not gain
  delivery authority or migrate into the new namespace.
- The intent row, intent head, V2 witness and V2 result head advance in the same
  original Node transaction. Cold-open, historical query, pre-insertion and
  target callback checks require both retained sides to agree.
- V1-only historical views retain their original head. A view containing V2
  rows uses the fresh `pon-native-pft-task-result-history-view-v2` domain to bind
  the independently retained legacy and V2 heads. This is a historical view,
  not a current-use permission.

This cross-check rejects incomplete or inconsistent retained result/intent
state when its counterpart remains available. It is not an independent
rollback anchor if both histories, or the entire original owner, are lost or
rolled back together. A pending V2 result without any intent is a valid state
before target selection. The original consumed Begin still controls recovery.
The target's record limit does not shrink the original Task journal's limit.
No stored V1 schema or existing V1 aggregate meaning is rewritten.

All target reads bound rows and bytes before materialization. The decoder checks
the encoded artifact length against both the configured maximum and the
remaining exact bytes before allocating its `Vec`. Metadata cardinality is
checked with a bounded two-row query; an otherwise valid extra singleton row is
rejected. Exact SQL schema checks reject unexpected tables, indexes, views or
triggers. Full replay checks contiguous sequence, record roots and the retained
head on each operation.

These bounds do not establish a bound on physical WAL growth, total node state,
filesystem latency, activation cost, or the whole lifecycle's resource use.

## Receipt meaning and encoding

For this target profile, an output commitment is the target namespace's
domain-separated SHA-256 digest of the exact artifact bytes under domain
`output`. The target receipt uses domain `receipt` and binds the Borsh encoding
of the full target configuration and the full record. Each domain and each
part is length-prefixed using the implementation's little-endian u64 length.
Append roots additionally bind the previous root, sequence and serialized
record under domain `entry`.

On the Node wrapper path, the artifact is the existing complete
`trnm.pft.native-task-observation.v1` preimage. It includes the original frozen
request, Task binding and contract, native source and Begin, original journal
checkpoint, selection/model identity, output shape and numeric output bytes.
The Node rederives this preimage from the original opaque Computed value and
checked owners before delivery.

The receipt is verified against the original local target's history; it is not
a remote signature or proof that the user acted on the output. The existing
generic Task `complete` API is unchanged. The stronger `complete_received`
composition obtains both digests from the retained target instead of accepting
arbitrary caller declarations.

## Execution, target selection and callback order

The concrete Node delivery path performs the following operations:

1. Require the target's journal configuration to equal the original Computed
   value's journal configuration, and require the initial live host guard.
2. Recheck the original binding, contract, payer, Begin, checkpoint, source
   and empty accounting state. Rederive and retain the actual PFT observation
   in the original Node's V2 result history, preserving existing intent linkage.
3. Obtain a current source fence, then durably pin the exact target configuration
   in the original Node's atomic transaction, updating both aggregate heads
   and the V2 linkage witness atomically. Existing same-claim intent must match
   exactly. This precedes the target-side effect.
4. Enter the target's Immediate transaction. Audit its existing state, check
   capacity and uniqueness, and call the composed guard before inserting.
5. Insert the artifact and advance its target head. Call the composed guard
   again, then verify target schema/state and effective durability modes before
   COMMIT.
6. Read back the committed artifact from the original target. An uncertain
   return is reconciled through that original target; it is not permission to
   execute the computation again.

In both target guard calls, the host's `check_current` callback runs **first**.
The Node then performs callback-free checks of the original native epoch and
source, Task pins/reconciliation, original journal checkpoint, and exact target
intent. Thus a callback that changes the original journal cannot have its
mutation hidden behind an earlier fence check.

The host guard must implement actual target/source authorization, revocation
and resource ownership. It is a trusted host integration boundary, not a
request-supplied boolean. These checks are observations across separate owners;
they do not create an atomic remote FinalUse fence or preempt a blocking host
callback. External permission changes after an observation still require the
real effect owner's concurrency contract.

The original Node intent prevents changing to a second target ID through this
Node API. The configured identity must refer to the original target owner;
using the same identity for unrelated database copies is outside that owner
contract. A retained intent remains fixed when target acceptance fails.

## Recovery and accounting

| Interruption | Recovery behavior |
| --- | --- |
| Original Begin consumed, no retained numeric result | Existing NoDispatch/Pending rules remain; no recomputation is authorized. |
| Numeric history retained, target not accepted, live Computed lost | Historical bytes remain data. This API has no HistoricalResult-to-LiveReadout constructor. |
| Node target intent retained, target transaction not committed | The original target is fixed. Query it; an absent record is not a target receipt. |
| Target killed before COMMIT | Its transaction rolls back; cold query has no accepted artifact. |
| Target COMMIT succeeded, ACK lost | Cold query returns the exact retained bytes and receipt; identical replay is historical and calls no guard. |
| Artifact accepted, cost owner has not retained costs | Complete is refused; no cost values are synthesized. |
| Artifact and costs retained, Complete not yet written | `complete_received` can append the original Complete once. |
| Complete committed, ACK lost or caller retries | Exact replay returns Done without appending another event. |

The original Task journal continues to check its Begin, cost lane/cap,
completion operation and idempotence. The new component does not validate
physical measurements, convert declared cost units into measurements, submit
the provider's on-chain delivery transaction, or move funds. Reconciliation
and actual payments still use their existing owners and current-chain rules.

The target stores FULL-synchronous WAL records in a real configured file and
checks the effective modes rather than treating a PRAGMA request as evidence.
The containing directory and filesystem's sync semantics remain trusted
operational assumptions. Process-loss tests do not simulate power loss,
filesystem corruption, or the loss/rollback of the complete original owner.
Recovery must use the retained original owner; re-creating an empty database
with the same target ID is not evidence of its old contents.

## Validation requirements

The targeted test suites cover exact cold readback, changed bytes and binding
reuse, target changes, capacity and decoder bounds, revocation rollback,
schema/content/head tampering, real-file/effective-mode requirements and an
extra metadata row. Native composition tests use an actual PFT computation and
the original Node/Task state machine, with authored funding and declared-cost
fixtures. These fixtures do not constitute real user consumption or billing.

Four new process-loss cuts use actual SIGKILL and check signal 9:

1. Target transaction before COMMIT.
2. Target COMMIT before ACK.
3. Native PFT target acceptance before cost retention/Complete.
4. Native PFT target acceptance and cost retention before Complete.

Two original implementation regressions were observed failing before repair:
cross-target redelivery, and a final callback changing the original journal
before target COMMIT. The repairs add the original Node target intent and
post-callback owner checks. Separate durability regressions cover SQLite
memory/temporary/URI targets, additional metadata rows, and changed effective
synchronous mode. Raw failed runs, exact source identities and succeeding
final runs must be retained together. A further pre-revision storage-consistency
failure is retained in the evidence; its repair uses the separately versioned
result namespace and atomic cross-link described above. Pure data-structure
checks cover the shared capacity, duplicate claims, consistent pending/bound
states, missing or mismatched counterparts, and separation of legacy and V2
heads. These checks perform no target effect. Ignored subprocess entry points
are run by their parent tests and must not be counted as independent passing
tests.

Required current-source checks are the targeted service-settlement target
tests, the complete native PFT task/history/delivery group, strict Clippy for
both affected crates, changed-file formatting, and the ordinary project source
and publication gates. A component pass does not close the remaining actual
Hepta caller, independent target-identity, metering, payment, multioperator or
whole-chain migration requirements.
