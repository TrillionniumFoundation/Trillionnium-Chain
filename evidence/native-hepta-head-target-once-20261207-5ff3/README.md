# Native Hepta head local target once fence: observed result

The exact local source commit is `193664cd8c9838efbc7baae804b3eae3c25f073f`,
tree `e4d81603808669f77bb80705c7dfda4561e0e290`, on parent
`e3dced9803e91d8a3f98c0f573fe3d276d3a864d`.
It passed 30 native tests with no failures on Linux x86_64 / Rust 1.95.0.
The one ignored helper is invoked explicitly in five fresh subprocesses by its
parent test; it is not unexecuted process-exit coverage. Both the target example
and retained grading example passed scoped Clippy with warnings denied.

This closes a local execution gap: while the target's separate journal is
retained, restoring only the Node and M12 stores cannot cause the same admitted
local operation to enter the exact native worker again. It does not establish
current Hepta evaluation permission, independent utility or a payment right.

## Exact owner composition

The tested component takes concrete original Node and NativeTaskOperationStoreV2
owners, validates the complete original signed TSC1 terms against their current
observation, and invokes the fixed native-head worker. A caller cannot replace
these owners with an authorization Boolean, JSON signature or arbitrary callback.

A target Intent is committed before Node/M12 reservation and begin. The worker
is reachable only after the original begin returns New and a target Running
event is committed. Completion or the actual worker refusal is retained before
return. Any existing record returns opaque historical state without entering
the Node or worker path. An uncertain Intent may consume an attempt without
doing work; there is no automatic retry. This deliberately trades availability
for the admitted at-most-once property.

The target is a third local SQLite journal, not an independent administrator.
The target root and its parents are a trusted local operator boundary. Arbitrary
same-UID administrative rewrite, target journal rollback, cloned target state
and full-host rollback remain outside this result.

The fence rejects reuse of the same operation, task, claim or exact worker-request
bytes within that target. Changing the worker description or identifiers and
creating another task can still describe a semantically duplicate contribution.
This is **not Sybil resistance or global/semantic contribution deduplication**.

## What was actually executed

[The raw test log](native-attempt-03/test.log) records 30 passed, 0 failed,
1 ignored. It includes five actual child process exit observations:

| Boundary | Actual worker entries before exit | Child exit |
| --- | ---: | ---: |
| Intent committed | 0 | 77 |
| Original Node/M12 begin | 0 | 77 |
| Running committed | 0 | 77 |
| Native computation finished | 1 | 77 |
| Target completion committed | 1 | 77 |

Each child exits without unwinding. A new process opens the actual stores and
cannot dispatch again. These are observed process-exit and reopen controls;
they are not empirical power-loss tests or an external durable witness.

The two-store restoration control copies pre-begin Node/M12 state, executes the
native worker, closes all handles, restores only those two stores, and reopens
the retained target journal. The target refuses before consulting the restored
gate. The control then calls the restored original M12 begin directly and
observes New, proving the test actually made the old gate reusable.

The other controls cover actual authenticated development Node state and signed
TSC1 terms; normal dispatch and cold reopen; operation/task/claim/request reuse;
missing tasks and a full-contract fee-schedule mismatch; target/input/row cap
substitution; an actual malformed native candidate refusal; schema, root and
checkpoint corruption; private-root and sidecar aliases; two open handles and
concurrent intents. The original eight native codec and ten label-separated
grading tests are retained in the same native execution.

Development keys, escrow and authored labels are engineering controls. They are
not customer funds, independent demand, current external permission or a
demonstration of learning reward.

## Validation and exact source

[Source identity](COMMIT_IDENTITY.json) pins all nine changed paths.
[Verification receipts](verification-attempt-01/receipts.json) retain commands,
actual return codes and original log hashes. Source inventory, 18 negative
source controls, formatting and diff checks passed. The 2,650-path source
correspondence remains HOLD with source_revision_bound false; it was not
upgraded into a release or production qualification.

[The Cargo graph comparison](verification-attempt-01/exact-cargo-graph-comparison.json)
compares the complete Linux resolve object and all workspace members with the
[already retained parent graph](../native-hepta-panel-grading-20261207-5ff3/graph-platform-attempt-01/exact-resolved-graph.json).
They match exactly: 135 resolved nodes and 26 workspace packages. Manifests,
lockfile, toolchain, core codec and retained codec/grading tests are byte-for-byte
unchanged from the parent. The larger raw Cargo metadata remains on the durable
execution host; its exact size and hash are recorded in the comparison.
No dependency or consensus parameter changed.

The target-facing CLI currently supports historical inspection only. Actual
target dispatch was tested through the typed Rust API with real local owners;
this report does not claim an external CLI dispatch experiment.

## Retained preparation and publication outcomes

Attempt 01 passed preflight but Git refused to add the new evidence path outside
the sparse checkout. No Rust compilation or test ran.
Attempt 02 passed preflight but the local Git version rejected an unsupported
sparse-checkout add option. No Rust compilation or test ran.
Attempt 03 corrected the local checkout invocation, made the immutable source
commit, and then ran native tests and scoped strict Clippy successfully.
The original logs and terminal observations are retained; these preparation
failures are not presented as compiler failures.

An earlier source-bundle transport returned an unknown terminal identity.
A read-only reconciliation found unchanged source and no candidate/bundle
mutation before a guarded new attempt. This ambiguity and its observation are
retained separately.

The GitHub create-tree call returned rate-limit HTTP 403 before any remote tree
or branch creation. No alternate identity was used and no repeat quota probe
was performed. The source and this evidence are therefore frozen in local Git
until publication is available. The historical CANDIDATE.json correctly records
the earlier execution-pending checkpoint; [RESULT.json](RESULT.json) supersedes
that status for the observed local execution.

## Still open

The CPU cap is only a nonzero declared term here. It is neither physically
measured nor enforced by this in-process worker. No elapsed-time observation is
used as a hard CPU-cap proof, and no zero-cost receipt is invented.

The following remain open: an original current Hepta Evaluation-purpose lease;
an independent panel and retained-label owner; authenticated future arrival;
complete ancestral/semantic exposure; a physical execution/cost/cap owner;
FinalUse and adoption; native cost/completion/delivery/payment; public replay
with independent retained state; global duplicate/Sybil controls; and PoUW
usefulness or rewards. M12 cost/completion/delivery/payment methods are not
called and both M12 and chain reward state remain unsettled.

See [the target boundary](../../docs/development/HEPTA_HEAD_LOCAL_TARGET_ONCE_V1.md)
and [the prior evaluation contract](../../docs/development/HEPTA_DENSE_EVALUATION_BOUNDARY_V1.md)
for the exact admitted and missing interfaces.
