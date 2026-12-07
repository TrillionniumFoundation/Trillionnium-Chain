# Local native-head target once fence v1

This candidate composes the existing real Node and M12 owners with a local
target-owned journal and the exact native-head worker. It supplies a bounded
execution component for historical, operator-owned data. It grants no current
Hepta evaluation-purpose permission, independent panel access, learning reward
or consensus authority.

## Owner and source boundary

The parent is Chain
[e3dced9803e91d8a3f98c0f573fe3d276d3a864d](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/e3dced9803e91d8a3f98c0f573fe3d276d3a864d).
The adapter takes concrete mutable `Node` and `NativeTaskOperationStoreV2`
references. There is no public Boolean, caller signature or arbitrary
trait/callback that can substitute for their reserve/begin observations.
The only worker dispatched is the existing `evaluate_panel`.

The journal is owned by the local operator inside a fresh private directory.
Its random target identity is created once; reopening requires the expected
identity and original network/parameters/genesis configuration. An existing
directory cannot be recreated as a fresh target, and an absent database cannot
be silently initialized during reopening. SQLite schema, canonical event bytes,
hash-linked history, bounded payloads and checkpoints are rechecked.

The containing directory and its parents are a trusted local filesystem
boundary. Concurrent hostile same-UID replacement, arbitrary administrative
database rewriting and rollback of the target's own journal are outside the
admitted model. Two paths on the same host are not independent administrators.
This is not a remote enrolled target service or an all-host rollback defense.

## Exact invocation and current contract checks

A fresh target identity plus worker/pair/parent/candidate byte hashes determine
the target scope. The worker request is admitted canonically before reserving a
target intent, and its actual row count must fit the declared evaluation row
cap. Its fixed input bound, native codec and numeric output bounds remain intact.
The action rule and output profile are the previous graded family.

The complete TSC1 contract is frozen in the target intent. A real current Node
observation supplies the payer and chain context used to recompute its contract
digest. This also checks terms absent from the compact observation, such as the
fee schedule and dispute policy. Model, request, input, provider, output spec,
budget, deadlines and unused contract state must match. The work identifier is
explicitly an unqualified computation domain; it creates no useful-work status.

The declared CPU cap is checked for a nonzero value, but this component neither
measures nor enforces physical CPU consumption. It does not fabricate physical
cost, zero cost or a successful metering receipt. M12 cost/completion/delivery/
payment methods are not called. A future physical execution owner must close
that resource boundary before chargeable service completion.

## Durable ordering

1. Retain an exact target Intent in a committed SQLite transaction.
2. Use the original Node/M12 reserve and current full-contract checks.
3. Require original Node/M12 begin to return New. Pending/Done refuse dispatch.
4. Commit the target Running event before the first native worker call.
5. Run the exact no-label worker with the frozen bytes.
6. Commit either exact prediction bytes or the actual refusal's error digest.
7. Only a successfully committed fresh computation returns PanelPrediction.

Intent alone consumes the local attempt. A crash before Node begin may lose
availability; it never creates an automatic retry. The target holds no SQLite
transaction while entering the separate Node/M12 owners.

Every replay checks the same operation, task, claim, complete terms and worker
identity. Exact worker-request reuse across another local task is refused.
This is an exact-byte local rule, not a complete semantic panel/exposure owner.
A concurrent losing intent cannot enter the Node or worker path.

Cold recovery returns only historical bytes plus their digest and consistency
cursor. It cannot construct a fresh PanelPrediction or call the retained-label
grader. A completed historical report does not revalidate current Hepta source
permission or an independent grader lease.

## Recovery cases and test interpretation

The native tests use actual authenticated development Node state, actual signed
TSC1 reservations and the original M12 store. The deterministic development
keys, escrow and authored inputs are engineering controls, not customer funds,
independent demand or useful model improvement.

The two-store restoration control copies the pre-begin Node and M12 state,
runs the target, closes all handles, restores only those two stores and retains
the original target journal. The restored Node/M12 can again report New, but
the target rejects a second worker call before consulting that gate. This
does not claim protection when the target journal is also rolled back.

Five process-exit cases interrupt after Intent, Node begin, Running, actual
computation and target completion. The child exits without unwinding; a fresh
parent process opens the actual stores and cannot re-dispatch. The child helper
is marked ignored for ordinary harness selection and is explicitly invoked
by the parent test with --ignored --exact for each boundary. This is process
exit/reopen evidence, not an empirical power-loss test or independent external
witness.

Other controls cover cold reopen, cross-operation/task/claim/request reuse,
full signed-contract mismatch, missing native tasks, target identity and input
substitution, row-cap mismatch, native refusal, schema/root/checkpoint damage,
private-root/sidecar aliases and concurrent local intents.

## Remaining live protocol

The missing Hepta evaluation-purpose source/Artifact lease, independent panel
and label owner, authenticated future arrival, complete exposure, physical
meter/FinalUse and native delivery/payment boundaries remain described in the
[prior evaluation contract](HEPTA_DENSE_EVALUATION_BOUNDARY_V1.md).
A new remote owner protocol would require actual issuer enrollment, current
revocation and non-rewindable target administration. None is represented here
by a JSON signature or success flag.
