# Native head provenance-component review V1

This research reader follows the [sole development plan](../../TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)
and composes the unchanged [native head evaluation V1](NATIVE_HEAD_EVALUATION_V1.md).
It supplies an input-defined summary for later evaluation integration. It
changes no native Selection, owner, risk ledger, reward, consensus or use permission.

Implementation: [dev_native_head_cluster_review.py](../../../../scripts/dev_native_head_cluster_review.py).
Controls: [test_dev_native_head_cluster_review.py](../../../../scripts/test_dev_native_head_cluster_review.py).

## Concrete gap and grouping rule

Native V1 isolates training/evaluation/next-use task, event and outcome identities.
Within evaluation it separates future/retention by declared cluster ID. Two
different cluster IDs can still name the same original event or outcome. V1's
local selection threshold also counts rows; copying a successful row under new
task IDs can change that finite count without adding information.

The new plan uses only the frozen admission's declared identities and feature
digests. Two evaluation rows are related when they share a `cluster_id`,
`source_event_sha256` or `outcome_receipt_sha256`. Connected components of the
transitive relation are the aggregation units. A component spanning future and
retention refuses, even when a chain of intermediate aliases creates the link.
The rule never consults observed correctness or chooses favorable groups.

Within one component, repeated `(source_event_sha256, outcome_receipt_sha256,
feature_digest)` observations have one unit of mass. Conflicting labels for
the same observation refuse. Distinct original events with identical features
are retained separately. This is conservative grouping of declared dependence;
different component IDs do not establish independent users or tasks.

For unique observations `u` in component `g`, the exact reported gain is

\[
 D_g=\frac{1}{|U_g|}\sum_{u\in U_g}
 (\mathbf 1\{c_u=y_u\}-\mathbf 1\{p_u=y_u\}),\qquad
 \bar D=\frac1G\sum_{g=1}^{G}D_g.
\]

Numerator/denominator pairs use exact rational arithmetic. Duplicating an
observation with its original source identities and its original or a fresh
cluster alias leaves `U_g`, `D_g` and `bar D` unchanged. Reassigning a duplicate
to an existing different component can join two formerly separate components;
that changes the declared dependence and requires its own frozen plan. No alias
can split the shared-event/outcome component. The regression example has
one improving and one worsening future component: its equal-component gain
stays zero after 31 copies of the improving row, although the original V1 count
gate changes from NoUpdate to Selection. Both observations remain visible.

## Separate plan and readback

Run `plan` and independently retain its exact byte digest before dispatching
native V1. The plan namespace is `trnm-native-head-provenance-cluster-plan-v1`.
After the actual three-process evaluation, run `review` with that original
plan and both independently retained digests. The plan also pins the exact
cluster reader source, so another implementation cannot silently reuse it.
Its namespace is
`trnm-native-head-provenance-cluster-review-v1`.

```sh
python3 -B scripts/dev_native_head_cluster_review.py plan \
  --admission /absolute/admission.json --admission-sha256 ACTUAL_ADMISSION_SHA256 \
  --private-output /absolute/new-cluster-plan.json

python3 -B scripts/dev_native_head_cluster_review.py review \
  --job /absolute/completed-native-job --admission-sha256 ACTUAL_ADMISSION_SHA256 \
  --cluster-plan /absolute/original-cluster-plan.json \
  --cluster-plan-sha256 ACTUAL_CLUSTER_PLAN_SHA256 \
  --private-output /absolute/new-cluster-review.json
```

Both outputs are new mode-0600 files. Readback first runs the unchanged native
V1 full replay, checks the exact input-defined plan and adds its summary. It
retains V1's original decision and owned cold-process CPU measurement. It does
not allocate total process cost to individual components or substitute it for
training, feature-generation, GPU, network or complete system cost.

The original independent admission and plan pins are caller-owned inputs.
This reader cannot authenticate when the plan was frozen, original provenance,
unobserved dependence, teacher training exposure or identity independence.
Repeated before/after archive inventories detect retained changes, not an
atomic snapshot against an uncooperative writer. All original authority flags
and the new independence, prospective-plan, net-usefulness and risk-consumption
flags remain false. In particular, this report is not automatically accepted by
the existing clustered evidence ledger: prospective sampling, enclosing
complete-cost intervals and its single durable risk owner still have to hold.

## Validation scope

Controls cover duplicate-inflation counterexamples, transitive alias closure,
future/retention leakage, conflicting targets, score-blind grouping, exact
rational means, admission pins, private create-only output and rehashed plan
substitution. The opt-in native control requires the real evaluator ELF and
original build manifest through `TRNM_NATIVE_HEAD_EVAL` and
`TRNM_NATIVE_HEAD_BUILD_MANIFEST`; absent inputs produce an explicit skip.
No successful fake native producer or paid-user data is supplied by these tests.
