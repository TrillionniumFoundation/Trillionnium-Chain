# Native Cell-head evaluation and next-use V1

Status: local research execution and retained readback. No production activation,
native learning-checkpoint completion, authenticated candidate adoption, reward,
consensus credit, settlement, or independent-user qualification is asserted.

The implementation is [dev_native_head_evaluation.py](../../../../scripts/dev_native_head_evaluation.py).
Its tests are [test_dev_native_head_evaluation.py](../../../../scripts/test_dev_native_head_evaluation.py).
The [admission example](examples/native_head_admission_v1.json) and
[native request example](examples/native_head_request_v1.json) are small,
explicit protocol fixtures. Their placeholder Git/build pins and path must be
replaced with actual independently retained inputs before execution. They are
not an observed agent trajectory, model-training result, or native build record.

## Why a separate namespace

The pre-existing Circuit V3 runner consumes frozen Transformer/Circuit bundles
and its original paired-cold Python protocol. A native `CellHeadV1` snapshot is
a different object. This workflow does not relabel its outputs into that old
protocol and does not manufacture HEPLCP03 receipts. The existing native
iteration/completion/business join readers and their current owner requirements
remain authoritative for their respective protocols.

The new path freezes an operator admission, runs the original Hepta
`head_snapshot_eval` ELF twice in separate cold processes, makes a local
Selection/NoUpdate decision, and runs the selected immutable head in a third
cold process on separately declared task clusters. It reuses the unchanged
`dev_owned_evaluation` V3 raw-wait4 collector rather than accepting cost values
printed by the evaluator.

## Frozen admission

The exact JSON bytes are supplied with a separate SHA-256 value. Duplicate keys,
non-finite numbers, unknown fields, booleans masquerading as integers, empty or
out-of-range values, and mismatched feature/head digests refuse admission.

| Field | Required content |
| --- | --- |
| `schema` | `trnm-native-head-learning-admission-v1` |
| `operation_id` | Bounded native StableId |
| `scope` | `local-operator-controlled-feature-evaluation` |
| `source_pair` | `hepta` and `chain`, each with declared 40-hex Git `commit` and `tree` |
| `native_executable` | Absolute path to the actual executable ELF |
| `native_executable_sha256` | Exact executable bytes |
| `native_build_manifest_sha256` | Exact original build-manifest bytes |
| `semantic_pins` | Feature schema, normalization, and target units digests |
| `parent`, `candidate` | Complete immutable native head snapshots |
| `training_rows` | 1–16,384 task/provenance identities; no training occurs here |
| `evaluation_rows` | 2–4,096 rows, with both `future` and `retention` partitions |
| `next_use_rows` | 1–4,096 further rows |
| `execution_limits` | Wall cap, CPU acceptance cap, cleanup grace, process count and log size |
| `selection_rule` | Minimum future correct-count gain, allowed retention regressions, CPU/wall excess caps |

A head includes cell ID, positive generation, encoder digest, head digest, input
and action widths, ordered unique action IDs, all row-major Q24 weights and
biases, and its abstention threshold. Parent and candidate share cell, encoder,
geometry and action order. Candidate generation is exactly parent generation
plus one. The action rows are followed by value and uncertainty rows.

Every task has `task_id`, `cluster_id`, `source_event_sha256`, and
`outcome_receipt_sha256`. Evaluation and next-use rows additionally have
`features_q24`, `feature_digest`, and `expected_action_id`; evaluation rows alone
have `partition`. Task IDs are globally unique. Cluster IDs and exact original
event/outcome hashes cannot cross the training/evaluation/next-use boundaries.
Future and retention clusters must also be disjoint. Multiple training rows may
refer to one authentic completed teacher event; it is not split into fabricated
source events merely to make the rows look independent.

These are checks of declared identities. They do not establish statistical
independence, prove that a teacher never saw the holdout, authenticate tool
outcomes, or prove permission to use source material. The upstream trajectory
adapter and controlled outcome checker must retain their original observations.
The reader also does not prove that the supplied weights were trained only on
`training_rows`, or that training preceded access to the holdout. No native
trainer receipt is joined in this version; `training_lineage_verified` remains
false even when a separate experiment supplies actual fitted weights.

## Native request and readback

The ELF receives one regular request file by positional argv. The request
namespace is `hepta.cell-head.snapshot-evaluation.request.v1`. It contains the
semantic pins, one complete head, and ordered queries consisting only of task ID,
feature digest and feature vector. Expected labels, outcome receipts, partition
names and the selection rule are not sent to the native evaluator.

The native response is `hepta.cell-head.snapshot-evaluation.v1`. The reader checks
the SHA-256 of exact request bytes, all head identities and semantic pins,
`feature_driver=supplied_q24_features`, query order, actual encoder/head counters,
and every output field. It independently replays each integer affine row using
Rust's signed truncation toward zero, not Python floor division. It replays the
existing input, feature, head and action digest framing with the established
SHA-256 implementation. It checks action logits, value, nonnegative uncertainty
and the strict `uncertainty > threshold` abstention rule. No parameter fitting or
backpropagation occurs in this executable or reader.

Predicted actions use the first maximum logit in the frozen action order. An
abstention has no predicted action and is incorrect for these action-labeled
tasks. Correct counts are recomputed per row; a producer-supplied aggregate
accuracy cannot replace this replay.

The build manifest's exact fields are `profile`, `git_anchor`, `source_state`,
`source_files`, and `executable_sha256`. Its profile is
`hepta.cell-head.snapshot-evaluation.build.v1`. The roster must include the
actual example, its support implementation, Cell head, shared-encoder and digest
implementation paths. The
Git anchor and ELF digest must match the admission. `source_state` distinguishes
committed source from a working-tree overlay. This is a retained build
declaration, not an attestation or a reproducible-build proof.

## Decision and subsequent cold use

Both parent and candidate must finish successfully, with their owned wait
domains reaped, actual handoff within their original wall caps, complete bounded
logs, exact native replay, and measured CPU no greater than the admitted CPU
acceptance cap. A failed, unknown, cancelled, late, over-cap or malformed arm
does not become NoUpdate. It leaves its original collector output and an
`EXECUTION_FAILURE.json`; no completed local readback is emitted.

The candidate is selected only when all four frozen gates pass:

1. Candidate future correct count minus parent future correct count meets the
   minimum positive gain.
2. Retention rows that changed from parent-correct to candidate-incorrect do not
   exceed the allowed count. Aggregate improvements cannot hide this count.
3. Candidate owned CPU excess over parent is within its declared allowance.
4. Candidate owned wall-time excess over parent is within its declared allowance.

Otherwise a valid completed comparison yields NoUpdate and the parent head is
retained. The decision is derived before the next-use process. Its exact head
is placed in a fresh request using the disjoint next-use rows. The reader checks
three distinct collector identities in one boot domain and their chronological
order. It binds the next-use result to the recomputed local decision.

The next-use evidence is explicitly
`same-operator-distinct-cold-process-and-disjoint-declared-task-clusters`.
It is not a different user's authenticated consumption, native adoption,
selection-owner approval, model publication, or FinalUse permission.

## Cost and archive limits

The original collector measures the owned collector PID and the descendants it
reaped. Its raw `wait4` timeval and process identity records remain retained.
Costs include that cold invocation and collector work; they exclude caller
preparation, model training, the feature producer, GPU time, network/energy
costs and any other operator. The CPU cap is an acceptance check after observed
execution, not a hard kernel CPU quota. The wall cap and cleanup behavior come
from the existing collector. The native evaluator's internal nanosecond value
is retained but does not replace owned cost accounting.

The new directory is exclusive and non-reusable. It retains admission/build
bytes, the exact ELF, reader/collector source copies, requests, profiles,
original measurements, caller handoff observations, attempt records, decision,
next-use result and completion inventory. Reusing the output path refuses
redispatch. Archived caller observations remain unauthenticated observations;
the unchanged generic reader still reports no successful handoff when those
observations are not supplied.

Readback requires a quiescent archive. Repeated bounded inventories and
no-follow regular-file checks detect changed retained bytes and refuse special
files, symlinks and hard links. They do not provide an atomic snapshot against
an uncooperating writer. The independent admission digest and exact current
reader source are required. Rehashing a wrong score, selected head, request,
cost, counter or authority flag cannot make that inconsistent record pass.

## Commands and meaningful controls

```bash
python3 -B scripts/dev_native_head_evaluation.py execute \
  --admission /absolute/admission.json \
  --admission-sha256 ACTUAL_SHA256 \
  --build-manifest /absolute/original-build-manifest.json \
  --output /absolute/new-exclusive-job

python3 -B scripts/dev_native_head_evaluation.py review \
  --admission-sha256 ACTUAL_SHA256 \
  --output /absolute/new-exclusive-job
```

The unit tests exercise exact-field and byte binding, task/cluster/event splits,
Q24 truncation, abstention, generation/geometry, all selection gates, rehashed
readback substitutions, and a real failing ELF that must not become NoUpdate.
Actual native integration tests use `TRNM_NATIVE_HEAD_EVAL` and
`TRNM_NATIVE_HEAD_BUILD_MANIFEST`; absent inputs produce explicit skips, never
a substitute executable. `TRNM_NATIVE_HEAD_TEST_ARTIFACTS` preserves their
original outputs. Successful positive and NoUpdate runs still leave every
authentication, native-checkpoint, adoption, independence, full-cost, reward,
settlement, production and redispatch flag false.
