# Strict declared-provenance admission V2

Status: an explicit, local research entry around the unchanged native Cell-head
V1 evaluator. It is not an adoption owner, consensus change, reward rule,
authenticated provenance mechanism, or native-model qualification result.

Implementation: `scripts/dev_native_head_provenance_admission_v2.py`.
Controls: `scripts/test_dev_native_head_provenance_admission_v2.py`.
This profile is based on Trillionnium-Chain commit
`b5a8c4b0008c5edbda7e9388089b24716eccae2d` (PR #1120). It preserves the existing
[V1 contract](NATIVE_HEAD_EVALUATION_V1.md) and every existing V1 schema.

## Why an explicit opt-in profile

The original V1 selector counts correctly classified evaluation rows. Distinct
task and cluster identifiers may still alias one event or outcome. The existing
cluster review can reveal this in a later non-authorizing summary, but it does
not change the selector. Its retained regression test shows 31 winning aliases
changing a V1 NoUpdate to Selection while equal-component gain stays zero.

V2 prevents that declared multiplicity from reaching dispatch through this new
entry. It deliberately takes a conservative approach: each evaluation or
next-use provenance component must contain exactly one row. Even two different
observations sharing a cluster, event, or outcome are refused. This restriction
may exclude legitimate grouped workloads, so it must be explicitly selected;
it must not be silently applied to V1 or used to relabel an old archive.

The V1 CLI and selector remain unchanged. A caller choosing the original V1
entry does not acquire this guard. No ordinary Agentd, production model worker,
blockchain admission, payout, settlement, or selected-owner path is wired by
this change.

## Input-only component rule

For all `evaluation_rows` and `next_use_rows`, connect two rows when they share
any declared `cluster_id`, `source_event_sha256`, or
`outcome_receipt_sha256`. Use the transitive connected components, not only
adjacent pairs. A component crossing future/retention/next-use partitions is
refused. Every remaining component must contain exactly one row; aliases and
shared-source multirow groups are refused before any execution directory or
native process is created. Refusal is not a NoUpdate observation.

The topology contains task IDs, split/partition names, and those three
provenance identities only. It does not depend on model outputs, predicted
correctness, labels, features, weights, or selection results. The surrounding
profile separately pins the complete original admission bytes, which do contain
all model, build, labels, execution limits and selection rules. Reordering rows
does not change the topology but does change that exact admission-byte pin.

The complete V1 admission validator runs first. Its task uniqueness, bounded
rows, exact fields, generation/geometry, deterministic arithmetic, and
training/evaluation/next-use separation remain in force. Training declarations
retain V1's allowance for multiple tasks from one teacher event. They have no
evaluated correctness rows in this workflow and are not forced to invent
different provenance identities to pass the new profile.

These are consistency checks on declarations. Distinct invented identities
would still pass the structural rule. The rule does not prove independent
information, truthful outcomes, task usefulness, hidden-label isolation,
permission, real training, or an independently measured improvement.

## Namespaces and pins

| Record | Schema |
| --- | --- |
| Explicit outer profile | `trnm-native-head-provenance-admission-v2` |
| Input-only topology | `trnm-native-head-provenance-component-plan-v2` |
| Pre-dispatch local record | `trnm-native-head-provenance-dispatch-guard-v2` |
| Outer completion | `trnm-native-head-provenance-completion-v2` |

The outer scope is `local-research-strict-declared-provenance` and the rule is
`one-row-per-transitive-cluster-event-outcome-component`. The inner admission is
still `trnm-native-head-learning-admission-v1`. A separately retained SHA-256 of
the exact inner admission and a separately retained SHA-256 of the exact outer
profile are mandatory for execution and review. Rehashing an altered topology,
rule, source roster, extra field, schema, or authority flag cannot make it equal
the independently recomputed profile.

The new entry pins the complete reader source, plus these exact reused sources:

| Reused file | SHA-256 |
| --- | --- |
| `scripts/dev_native_head_evaluation.py` | `ec485a427d19ad837f7dc111f3549f7127947e32c03344f0042667276c61b082` |
| `scripts/dev_owned_evaluation.py` | `280e4d127f2168ca085e540ebc95f608fc35768d09df463f921303393c775d81` |

A later V1 implementation requires an explicit new reviewed source binding;
this guard must not silently accept changed baseline code. These pins bind
bytes, not trusted authorship, executor identity, or a reproducible build.

## Dispatch and archive

`plan` validates the original admission and produces an exclusive mode-0600
profile file. It does not read or execute an ELF or launch a process collector.

`execute` checks both independent pins and the original build manifest before
creating an exclusive mode-0700 directory. It stores mode-0600 copies of
`V1_ADMISSION.json`, `V2_PROFILE.json`, `BUILD_MANIFEST.json`, the three guard
reader sources, and `DISPATCH_GUARD.json`. Only after these bytes are written
does it invoke the original V1 runner, passing the captured admission/build
paths under this new directory. The original caller input paths are no longer
used. V1 rechecks the independent admission digest, build binding and actual
ELF before its normal execution.

The unchanged V1 child archive lives in `native-v1/`. Its parent/candidate/
selected-next-use processes, cold sequencing, raw-owned CPU/wall measurement,
retention damage rule, CPU/wall excess gates, and three-arm next-use semantics
remain unchanged. This wrapper does not add the separately implemented fourth
parent-next-use process. That composition would require a separately reviewed
entry; this change must not be described as a four-arm execution result.

The outer readback revalidates the original V1 archive through `native.review`,
checks the exact captured inner admission/build bytes and saved guard sources,
and compares bounded archive inventories. It preserves the original nested V1
Selection or NoUpdate, original cost scope and original totals. A successful
outer report has status `COMPLETED_LOCAL_RESEARCH_PROVENANCE_V2`.

A failed, unknown, interrupted, malformed or over-cap V1 run propagates its
exception and leaves `PROVENANCE_EXECUTION_FAILURE.json` when the outer archive
exists, with status `FAILED_OR_UNKNOWN_NOT_NOUPDATE`. There is no completed V2
report. `review` refuses a failure marker. Invalid admission before archive
creation returns a refusal; an existing output directory is never reused,
changed into a failure record, or automatically redispatched.

The pre-dispatch record is an operator-local sequencing record, not an external
attestation. Captured paths remain subject to an uncooperating filesystem
writer; the independently checked V1 byte pin rejects changed input before
execution, and readback requires quiescence. Repeated inventories are not an
atomic snapshot or a distributed once fence.

Every original authentication, independence, adoption, FinalUse, full-cost,
learning-reward, consensus-credit, settlement, production and redispatch flag
remains false. V2 also explicitly sets `provenance_authenticated=false` and
`component_independence_established=false`. It does not broaden the original
cost scope to include guard preparation, training, networking, GPU or energy.

## Explicit commands

Supply an actual, independently pinned V1 admission and original build manifest;
the checked-in example is a protocol fixture with placeholder executable/build
identities, not a positive native execution input.

```bash
python3 -B scripts/dev_native_head_provenance_admission_v2.py plan \
  --admission /absolute/admission.json \
  --admission-sha256 ACTUAL_ADMISSION_SHA256 \
  --private-output /absolute/new-v2-profile.json

python3 -B scripts/dev_native_head_provenance_admission_v2.py execute \
  --admission /absolute/admission.json \
  --admission-sha256 ACTUAL_ADMISSION_SHA256 \
  --profile /absolute/new-v2-profile.json \
  --profile-sha256 ACTUAL_V2_PROFILE_SHA256 \
  --build-manifest /absolute/original-build-manifest.json \
  --output /absolute/new-exclusive-v2-job

python3 -B scripts/dev_native_head_provenance_admission_v2.py review \
  --admission-sha256 ACTUAL_ADMISSION_SHA256 \
  --profile-sha256 ACTUAL_V2_PROFILE_SHA256 \
  --output /absolute/new-exclusive-v2-job
```

## Meaningful verification and its limits

The focused controls execute real input validation and deterministic V1
protocol helpers. They preserve the old 31-alias counterexample while refusing
it in V2, reject each shared identity in both evaluated splits, transitive
links, cross-partition provenance, conflicting-label aliases, rehashed profile
changes and authority promotion. They preserve training-source semantics,
identical-feature/different-source declarations, topology order invariance,
the original selection gates and all false flags.

Wrapper filesystem tests explicitly replace the runner/reviewer at the call
boundary. They check pre-dispatch refusal, captured bytes, failure propagation,
non-reusable output, archive tampering, and unchanged synthetic Selection/
NoUpdate/cost fields. A captured-input replacement control reaches the actual
V1 initial digest check and fails before ELF or collector access. These tests
are not a native model run. Their artificial outputs are clearly marked
`SYNTHETIC_PROTOCOL_FIXTURE_ONLY` and are never executable producer substitutes.

Run only these focused controls with:

```bash
cd scripts
python3 -B -m unittest -v \
  test_dev_native_head_provenance_admission_v2 \
  test_dev_native_head_evaluation.NativeHeadProtocolTests
```

Actual three-arm Hepta ELF qualification through the new wrapper remains a
separate required experiment before claiming that end-to-end execution has
been demonstrated. This change closes a declared-input multiplicity channel
in the explicit V2 entry, not the broader objective-quality, distributed
learning, resource-economics, production-adoption or consensus problems.
