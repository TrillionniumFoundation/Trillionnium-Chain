# Native Hepta retained panel, development owner v1

Status: implemented local custody and one-grade continuation of the existing
[actual owned target](HEPTA_HEAD_LIVE_OWNED_TARGET_V1.md). This is a same-UID
development component. It does not issue a Hepta Evaluation-purpose permission,
establish an independently administered future panel, qualify useful work,
authorize adoption, or settle a payment.

The Stage 7 proposal at local Chain commit
`08774a5312daeb0949a9c809feccf9cc9a3c5e9b` added only an Evaluation owner contract
and its source index. This implementation closes its smallest local custody
slice. The source registry, independent panel administrator, cross-host
reservation/revocation protocol, physical cost coverage and model usefulness
obligations remain separate and open.

## Concrete problem

The preceding declared grader binds a label plan by its raw SHA256. With a small
label space, someone who knows the other plan fields can enumerate that space
and compare hashes. For the two-row, two-action synthetic fixture, four hashes
uniquely recover the declared labels. A digest is therefore a byte identity,
not a hiding commitment for this plan.

That grader also accepts a reference to an opaque `PanelPrediction`. Such a
prediction is valid numerical data, but another in-process path can create it,
and a reference can be graded more than once. The public
`OwnedTargetExecution::Fresh` enum must not be reinterpreted as the private
lineage of a once-consumed execution.

The new retained owner instead stores labels before Target Intent, exposes only
a blinded commitment, irreversibly reserves the panel, and accepts numerical
results only through the original private `PersistedOwnedAttempt`. It retires
the panel durably before releasing any counts. The original declared grader
remains available as explicitly unqualified data arithmetic.

## Exact bindings and private storage

`RetainedPanelOwner::create` admits the original metadata and label/exposure
relationship without computing a model output. It refuses an operation that
already has a Target Intent. It derives its context from the opened target and
the actual request, including:

- Target ID, network, parameters, genesis and installed target configuration.
- Every byte of `NativeTaskOperationBindingV2`, including task, claim,
  operation, beneficiary, scope, contract digest and declared resource cap.
- The complete funded contract and the exact worker, pair, parent and candidate
  byte identities. Those bytes bind the generations, encoder context, ordered
  actions, input features and future/retention assignment through the existing
  metadata admission checks.
- The canonical configuration of the installed fixed-process owner, including
  the actual native and Python images, adapter/bridge identities and limits.

The funded contract digest is still checked against the actual Node observation
and its payer by the original target before execution. A panel context does not
replace that owner check or create a funded task.

The panel owner obtains a fresh 32-byte owner ID and a separate fresh 32-byte
secret from `getrandom`. A new versioned, length-framed SHA256 domain binds the
owner ID, complete context, exact label bytes, exact exposure bytes and secret.
The public commitment contains only the owner ID, a context digest and the
blinded commitment. The secret is not a public password salt: it remains inside
the private SQLite record. Neither the public precommitment nor the new grade
output publishes the raw low-entropy plan hash.

This removes the demonstrated bare-hash dictionary comparison. Computational
binding/hiding relies on the cryptographic assumptions for the hash construction
and on retaining the secret; a fixture experiment does not prove SHA256
preimage or collision resistance. A grade can itself reveal labels, which is
why every completed or uncertain panel is consumed.

The fresh `trnm-hepta-head-retained-panel-owner-v1` namespace uses a private
directory, a single-link private database, strict schema checks, FULL
synchronous SQLite transactions and a retained public commitment supplied on
cold open. Partial creation is not silently repaired. There is no API to reset,
unrevoke, reopen a reservation, change labels or replace an uncertain attempt.

## Actual execution and disclosure order

| Local phase | Durable transition and actual operation | What a cold process can do |
| --- | --- | --- |
| Ready | Exact metadata/labels admitted, secret commitment retained | Inspect, revoke or make the first reservation |
| Reserved | An IMMEDIATE transaction changes `ready` to `reserved` before Target Intent | Inspect or revoke; cannot obtain another reservation |
| Running | Original Node/M12 begin and target Running, then the fixed owned process | Historical inspection only |
| Computed | Actual collector owns the new numerical result or refusal | No reconstruction of a private live handle |
| Complete | Original target durably retains Complete | Historical inspection only |
| Retired | Private completed phase is consumed; counts/refusal retained in an IMMEDIATE transaction | Inspect commitment, phase and historical result hash; no fresh grade |
| Release | Current revocation state and exact retained result are checked again | Public unqualified observation, never a capability |

The native join is
`PanelReservation -> PendingPanelAttempt -> ComputedPanelAttempt ->
PersistedPanelAttempt -> GradedPanelAttempt`.
All fields are private; these phases have no Clone, Deserialize or historical
constructor. The retained grader has no overload taking a caller's prediction,
result JSON, success flag, callback or `OwnedTargetExecution::Fresh` fields.

The reserved phase checks current panel state before the original target entry.
The pending phase checks it before invoking the fixed process. Computation is
persisted even if a second connection revoked the panel while the worker ran.
Grading and final release then refuse the revoked owner. These are bounded
state checks, not an ability to undo computation already in flight. The final
release transaction is the local disclosure linearization point; revocation
after disclosure cannot erase the observer's knowledge.

For zero/negative gain and failed retention, the new route can retain ordinary
counts and retire the panel. It issues no useful/reward Boolean. A numerical
refusal likewise consumes the attempted panel and remains a refusal. Node/M12
costs, completion, delivery and payment are not filled in by this route.
The public variant is `ProcessRefusal`: the original owned route can also refuse
an operational failure, an output or a handoff. A generic process refusal must
not be reported as a proven numerical failure; the numerical regression checks
the original collector's `HEAD_OUTPUT_RANGE` stderr as well as the variant.

## Local safety argument

Assume the original fixed-process/target implementation and its Rust type
boundaries, the SQLite transaction/durability semantics, the OS randomness
source, retained commitment integrity, and the documented same-UID host trust.

Only a successful `ready -> reserved` transaction constructs a reservation.
SQLite serializes competing reservation transactions; a loser observes
`reserved`, `retired` or `revoked` and cannot construct a fresh phase. There is
no reverse transition. Dropping a phase, a failed Node begin, worker refusal or
process death does not restore `ready`.

The reservation rechecks the full context before it can obtain the original
pending target phase. Its wrappers carry that phase by value through compute
and persist. Only that path can provide the private live completion to grade.
Consequently a retained historical result, a differently computed prediction,
or altered public enum fields cannot substitute for the actual execution.

The grading transaction checks `reserved` and not revoked, consumes the private
completion and commits `retired` with the exact result. The final release checks
the current retired record and its exact result bytes. A failed/uncertain grade
or failed release does not free the panel. This intentionally sacrifices
availability after uncertainty.

Restoring only Node/M12 leaves the panel and target once fences. Restoring only
the panel can make a reservation appear ready, but the retained target refuses
another actual dispatch. Restoring only the target leaves the consumed panel.
The regression exercises these cold, single-fence restorations. It does not
claim protection against a malicious same-UID writer, concurrent filesystem
replacement, restoring every fence, restoring the whole machine, or making new
administrators/targets/panel identities for the same semantic data.

## Validation and reproducibility

The source is compiled as the actual Linux `hepta_head_owned_target` example,
with the existing locked dependency graph. Its existing suite has 40 passing
tests and one child-only test intentionally invoked by the real process-exit
test; the child entry is not counted as an independent passing test. Strict
Clippy for this example passes without new lint exceptions. The native
regression in [qualify_hepta_retained_panel.py](../../scripts/qualify_hepta_retained_panel.py)
uses the freshly built executable and real Node, M12, target and panel owners.
It does not replace the worker with supplied output JSON.

The campaign preserves every command, stdout/stderr and failure. The first
attempt refused the ordinary Cargo example artifact because it has two hard
links (`HEAD_LIVE_FILE_ALIAS`). The successful route uses a separately copied,
single-link executable with exactly the same SHA256, retaining the original
anti-alias rule. A raw Cargo artifact should not be substituted for that file.

The second campaign found a real `WRITER_BUSY` race because the driver opened
Node before reserving the panel. The corrected driver reserves first and drops
the Node writer after Running is durable. The complete third campaign passed
28 controls using 115 real commands. The final observation-name refinement was
then rebuilt and both normal/refusal cases re-executed. The exact versions,
failures, limited costs and gate results are retained in the
[qualification evidence](../../evidence/native-hepta-retained-panel-20261207-b611a329/README.md).
The general repository/source/link gate remains a recorded failure because
the inherited sparse checkout omits historical tracked evidence; it was not
silently bypassed or counted as passing.

Representative commands from a complete checkout are:

```bash
bash scripts/project-preflight.sh
cargo build --manifest-path trillionnium/Cargo.toml --locked --offline -p trnm-pon-node --example hepta_head_owned_target
mkdir -m 700 /tmp/hepta-retained-panel-check
cp trillionnium/target/debug/examples/hepta_head_owned_target /tmp/hepta-retained-panel-check/worker
python3 scripts/qualify_hepta_retained_panel.py --repo "$PWD" --binary /tmp/hepta-retained-panel-check/worker --output /tmp/hepta-retained-panel-check/observations
```

The output directory must be new. Use a different explicit directory for a new
experiment, retaining the previous attempt. Public evidence contains source
identities, commands and already released observations; it excludes private
panel databases and their blinding secrets. The local databases remain at the
recorded experiment paths for authorized inspection.

## Boundaries still open

Hepta's current ParentUse or aggregate ParentUse borrow is not an Evaluation
borrow. No source-purpose registry or original source owner is introduced here.
An independent panel administrator still has to establish real arrival/cut,
complete non-exposure, global semantic reuse/retirement and permitted feature
and label disclosure. A second directory or key under the same operator is not
that administrator.

The process observation still covers the original owned child measurement, not
all preparation, hashing, storage, network, target/Node overhead, GPU work or
failed candidate search. The inherited integer-second CPU cap is not the signed
nanosecond task-tree budget. The clustered usefulness component separately needs
genuine closed clusters and valid complete-cost intervals; these counts do not
automatically satisfy those assumptions.

There is no adoption, FinalUse, payout, public consensus eligibility or new
foundation-model claim. Hosted CI and independent real-user generalization are
not established by the local source review or the synthetic native regression.
