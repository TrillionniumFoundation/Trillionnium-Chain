# Native head paired next-use readback V1

## Purpose and boundary

This development-only successor measures the retained parent on the same later
task batch already used by the selected head. The original native evaluation
selects a head on evaluation rows and then measures its next use. A selected
head's later correctness alone does not identify the improvement over the
retained parent on those later tasks.

The new reader supplies that missing paired observation. It preserves the
original three-arm implementation and archive, adds one separate cold Linux
process, and reports observed quality together with measured batch costs.
It does not authorize adoption, final use, payment, or production activation.

Implementation:

- [Paired next-use reader](../../../../scripts/dev_native_head_next_use_pair.py)
- [Protocol and actual native controls](../../../../scripts/test_dev_native_head_next_use_pair.py)
- [Unchanged native evaluation](../../../../scripts/dev_native_head_evaluation.py)
- [Strict business collector](../../../../scripts/ci/run_cell_learning_business_readback.py)
- [Collector roster controls](../../../../scripts/ci/test_cell_learning_business_collector_roster.py)

The closed namespaces are `trnm-native-head-next-use-pair-plan-v1` and
`trnm-native-head-next-use-pair-readback-v1`. No V2–V15 publication object,
original native namespace, frozen historical assertion, or qualification rule
is replaced.

## Input freeze and four executions

The operator supplies the original native admission, its independent byte pin,
the actual executable and build manifest already bound by that admission, and
an independently pinned pair plan. Planning validates the original admission
and derives grouping only from declared next-use identities and targets. The
plan also pins the exact paired reader source and retained parent head digest.
This source and input commitment is locally replayable; it is not an
authenticated preregistration service.

The four arms execute in this order:

| Arm | Head | Rows | Archive |
| --- | --- | --- | --- |
| Original parent | Retained parent | Original evaluation | `original/` |
| Original candidate | Candidate | Original evaluation | `original/` |
| Original next use | Head selected by the original rule | Original next use | `original/` |
| Parent next use | Retained parent | The identical original next-use rows | `parent-next-use/` |

The first three arms are produced by the original native executor. Their
selection decision is neither recomputed with later labels nor changed by
this successor. The fourth arm reuses the original request, collector, cost,
native-output and score validation routines. It receives its own archive
directory and corresponding run record.

All four collector identities must differ as
`(boot_id, pid, start_ticks)`, remain within one observed boot domain, and the
fourth launch must follow the completed selected next use. These checks retain
cold-process and temporal evidence within the original local collector scope.
They do not establish independent operators, hosts, users, or outcomes.

## Declared provenance grouping and duplicate handling

The original admission still enforces separation between training, evaluation,
and next-use splits. This successor does not weaken those checks.

Within next use, rows are connected when they share any declared
`cluster_id`, `source_event_sha256`, or `outcome_receipt_sha256`.
Connected components include transitive links: if A shares an event with B and
B shares an outcome with C, all three belong to one component.

Within each component, a unique observation is the tuple:

```text
(source_event_sha256, outcome_receipt_sha256, feature_digest)
```

Task aliases sharing this tuple contribute one quality observation, regardless
of their task IDs or declared cluster aliases. Conflicting targets for the
same tuple are rejected. Every alias must retain the same strictly boolean
paired correctness result; Python integer aliases are rejected. The readback
retains all task IDs, parent and selected predictions, action digests, source
identities, and raw correctness values.

For component c with n(c) unique observations, define:

```text
parent_quality(c)   = sum(parent_correct) / n(c)
selected_quality(c) = sum(selected_correct) / n(c)
paired_gain(c)      = selected_quality(c) - parent_quality(c)
reported_gain      = mean of paired_gain(c) across components
```

Numerators and denominators are exact integers. Components receive equal
weight, and unique observations receive equal weight within a component.
Duplicating an existing task alias cannot add quality mass. Distinct declared
provenance remains distinct even when feature vectors match.

This is a conservative grouping of declared inputs, not authentication of
their external origin. An operator able to fabricate entirely new source
identities can still fabricate apparent distinct components. The report
therefore keeps `provenance_authenticated`,
`independent_components_verified`, `statistical_independence_established`,
and `independent_user_evidence` false. A downstream sequential consumer must
also deduplicate source identities across batches and reject repeated or
overlapping evidence. This local report is not such a global ledger.

## Cost accounting and interpretation

The report retains CPU and wall nanoseconds for the entire selected next-use
batch, the entire parent next-use batch, the original three-arm total, the
paired next-use total, and the four-arm total. It also records the signed
selected-minus-parent batch difference and the fixed execution order.

No measured batch cost is divided across components or presented as several
independent cost observations. `component_allocation` remains
`NOT_MEASURED`. Training, storage and network costs remain
`NOT_MEASURED`; `training_costs_measured`,
`per_component_costs_measured`, and `cost_completeness_verified` remain
false. A later statistical gate must use a cost observation at the scope in
which that cost was measured.

The fixed arm order does not estimate an order-neutral latency advantage.
The native supplied-feature driver evaluates the actual cell-head operator;
it does not measure a learned encoder's end-to-end quality or its training.
Development builds are not throughput benchmarks.

A positive quality difference is a local paired observation. Establishing
useful work additionally requires authenticated independent tasks, an
appropriate prospective stopping rule, actual cost conversion and complete
training costs, and an explicit settlement policy. The new report never
promotes `net_usefulness_established`, `candidate_adoption_authorized`,
`final_use_authorized`, or payment and production flags.

## Private archive, source provenance, and failures

The output directory is create-only with mode 0700; JSON and source records
are create-only private files. It contains:

- Exact admission bytes, pair-plan bytes, and paired reader source.
- The original three-arm archive and its completion.
- A separate parent-next-use archive with actual executable, build manifest,
  original source readers, request, profile, collector and raw measurements.
- A `PAIR_COMPLETION.json` derived by replaying both archives and the frozen
  plan, or an explicit `PAIR_EXECUTION_FAILURE.json`.

Review verifies the original native completion, fourth-arm native output and
cost record, source bytes, exact executable bytes, cold-process identities,
and the combined artifact inventory. The original and counterfactual archive
locations must match their stored run output directories. Repeated inventory
reads detect changes; they do not provide an atomic filesystem snapshot, and
`atomic_read_snapshot_verified` remains false.

A failed execution does not become `NoUpdate`. A failure marker prevents
successful replay. A valid original `NoUpdate` still runs the retained parent
on next-use rows in both paired arms; its paired quality difference is zero,
while its actual process costs remain recorded.

Build/source hashes preserve byte correspondence and declared Git anchors.
They do not authenticate a build executor or the claimed source origin.
Working-tree overlays must retain an explicit captured source map and actual
build inputs instead of claiming a clean committed build.

These raw archives contain operator-controlled task and feature material.
They remain in private evidence storage. This interface defines no raw public
projection and grants no permission to publish such material. Source code and
carefully bounded summaries may be reviewed separately under the existing
repository publication boundary.

## Invocation and validation

With an already validated admission and original build manifest:

```sh
python3 scripts/dev_native_head_next_use_pair.py plan \
  --admission /private/admission.json \
  --admission-sha256 "$ADMISSION_SHA256" \
  --private-output /private/pair-plan.json

python3 scripts/dev_native_head_next_use_pair.py execute \
  --admission /private/admission.json \
  --build-manifest /private/BUILD_MANIFEST.json \
  --pair-plan /private/pair-plan.json \
  --admission-sha256 "$ADMISSION_SHA256" \
  --pair-plan-sha256 "$PAIR_PLAN_SHA256" \
  --output /private/new-paired-run

python3 scripts/dev_native_head_next_use_pair.py review \
  --job /private/new-paired-run \
  --admission-sha256 "$ADMISSION_SHA256" \
  --pair-plan-sha256 "$PAIR_PLAN_SHA256" \
  --private-output /private/new-paired-review.json
```

Protocol controls cover positive, zero and negative later gains, transitive
grouping, aliases, conflicting labels, split separation, score-blind planning,
strict boolean outcomes, input pins, private create-only writes and tampering.

Actual Linux controls require both `TRNM_NATIVE_HEAD_EVAL` and
`TRNM_NATIVE_HEAD_BUILD_MANIFEST`. Set
`TRNM_NATIVE_PAIR_TEST_ARTIFACTS` to a new private directory to preserve every
successful and failed run. Missing native inputs produce explicit test skips;
they must not be represented as completed native evidence. The real negative
execution control uses a failing executable and requires both native and pair
failure records. Later regression must remain negative without reselecting the
candidate.

The business collector repair updates only its stale expected business count
from 26 to the actual fixed 29, and its exact CI method roster from 21 to the
actual fixed 25. Completion controls retain 23. The collector continues to
reject missing, duplicate, relabelled, skipped, failed, extra and stale-count
transcripts. The independent roster controls include a successful child process
whose stale transcript is still rejected, preserving return code and logs.
