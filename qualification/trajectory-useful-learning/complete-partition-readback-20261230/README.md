# Complete frozen-partition readback

This component continues the published calibration/evaluation repair
`04a8c60c89644175c3341a8e7015af863f75b568`. It is an isolated input-integrity
component for review through the existing integration route. It does not merge
main or qualify PR #1120. The observed default main remains `660e56dd`; the
separately observed PR #1120 head is `0b7b9d045542d104f83cbe05db9a0fbc49696448`.

## Existing contract and the missing reader relation

The v3 producer already requires all of its declared train, calibration,
evaluation/evaluation_a/evaluation_b and consumer partitions to be pairwise
disjoint in task identity, declared source-content identity and source group.
This is that specific producer's role matrix. It is not a universal prohibition
on replaying training data for a different service protocol.

The limited evaluator accepts calibration plus one selected partition. Its
interface cannot inspect training, another evaluator or an unselected consumer.
The normal evaluation worker and settlement reader previously called this
limited interface without reading those remaining files. A self-consistent
bundle could therefore describe input sets that the producer itself rejects.

The supplied expected bundle identity is recomputed for each controlled
counterexample. These controls do not substitute data under an unchanged
externally pinned identity, establish actual training provenance or demonstrate
a payment bypass.

## Implemented closure

`partition_set_manifests` is shared by the original producer and the new complete
reader. `verify_partition_set` requires exact declared coverage, checks each
frozen manifest and compares all underlying ID/content/group sets.

`read_partition_set` opens one directory descriptor, admits only the fixed role
filenames, rejects symbolic-link partition-file leaves and non-regular files,
bounds reads, checks file
descriptor metadata before/after each read, rejects duplicate JSON keys and
validates the full collection before returning private parsed snapshots. The
caller uses these snapshots for subsequent inference. The directory descriptor
and each partition leaf use `O_NOFOLLOW`; this does not establish that all
ancestors of the supplied directory path are free of symbolic links. The existing bounds
remain 32 MiB per input file, 32,768 rows and 4,096 groups per partition, with
at most six declared roles. Those byte bounds are not a measured bound on Python
object memory or an execution-time guarantee.

The actual model evaluation worker, settlement observation reader, learning-cycle
readback, useful-cell quality replay and owned-host parity producer/driver now
use the complete reader. The host-parity package is built from the verified
snapshots, avoiding a second read of mutable input paths. The original archive
and operation limits are unchanged.

The limited two-partition evaluator remains available for its historical,
explicitly limited use. No signed domain, wire record, stored schema, model
policy, payment right or production flag changes. Full data collection checks
only the declared relation; source authenticity, semantic duplicates under new
identities, actual historical trainer use and independent future benefit still
need their own owners and observations.

## Actual verification

The retained before/after probe uses the same 18 controlled inputs and exact
bundle identities: one legal positive, sixteen partial/complete ID/content reuse
cases spanning training, calibration, another evaluator and consumer, and one
missing training file.

| Observation | Before | After |
| --- | ---: | ---: |
| Actual evaluation worker accepted | 18/18 | 1/18 |
| Actual settlement reader accepted | 18/18 | 1/18 |
| Illegal cases rejected | 0/17 | 17/17 |
| New model training | 0 | 0 |

Every rejected worker produced no evaluation artifact; no probe created a ledger.
The valid equal-feature/equal-label, distinct-source case still passes. Its reward
authority remains false.

Seven related unittest suites passed **168 tests in 65.755 seconds** in the
selected workspace, including sixteen new methods. The new methods cover all
forty combinations of declared role pair, identity field and partial/complete
reuse; missing/extra roles; unchanged feature positives; row/byte bounds;
symlinks; FIFO input; malformed JSON; duplicate keys; metadata-change injection;
snapshot retention and the actual owned-host driver's positive/refusal paths.
The driver test is a local subprocess control, not a new multi-host deployment.

These initial executions have parent HEAD `04a8c60` and the explicit changed
file identities in [source-after.json](source-after.json). A committed-source
continuation, if present, is recorded separately; these observations are not
silently relabeled as a later commit.

## Reproduction and evidence

From `formal/pon-nakamoto-v1`:

```bash
python -m unittest -v test_evaluation test_evaluation_bundle test_complete_partition_readback test_llm_adapter_contract test_model_acceptance test_model_window_history test_model_generation_sequence_context
```

From the repository root, use a fresh absent output filename:

```bash
python qualification/trajectory-useful-learning/complete-partition-readback-20261230/probe_complete_partitions.py --output /tmp/complete-partition-observation.json
```

- [before.json](before.json), [after.json](after.json): actual before/after readers.
- [source-before.json](source-before.json), [source-after.json](source-after.json): source identities.
- [runtime.json](runtime.json), [execution.json](execution.json): environment and complete command observations.
- [unit-tests.stderr.txt.gz](unit-tests.stderr.txt.gz), [unit-tests.stdout.txt.gz](unit-tests.stdout.txt.gz): original test output.
- [environment-recovery.json](environment-recovery.json): lost temporary-workspace scope and actual failed Mac preparation.

The original temporary workspace disappeared before the first prototype could be
patched; its 18-case console summary is not reconstructed into an original raw
log. All retained observations were executed again in the recorded workspace.
The persistent Mac checkout is the publication channel. Its missing dependency
and subsequent installation timeout remain failures, not Mac test passes.

This component does not rerun the complete Rust workspace, hosted integration,
real-user usefulness, provider onboarding or production activation. All unchanged
guards/hooks and the normal ProfHepta/HeptaRuntime publication route are retained.

## Committed-source continuation

The same seven-suite command was re-executed against the clean committed
source `420a1b832f3697dad81bcb52b868064d17bf5d7d`, tree
`b12ec8f68c1139894bebb4a16df598c97b05942c`: **168 tests in 249.370
seconds, exit 0, zero skipped**. These are the same 168 tests, not an additional
set of distinct tests. The elapsed observations are not throughput benchmarks.

The same eighteen controlled cases were re-executed against that commit.
Their case identifiers, controlled inputs and exact expected bundle pins match
[before.json](before.json): the legal positive was accepted by both real readers,
and all seventeen invalid controls were refused. Rejected workers emitted no
evaluation artifact, and none of the probes created a ledger. Runtime and test
source identities are unchanged in the evidence-only successor that stores
this continuation. The selected workspace executed these checks; the Mac was
used for publication and has no claimed test pass.

- [committed-verification.json](committed-verification.json): exact tested commit/tree, eight source digests, command records and suite count.
- [committed-after.json](committed-after.json): complete eighteen-case committed-source observation.
- [committed-unit-tests.stderr.txt.gz](committed-unit-tests.stderr.txt.gz), [committed-unit-tests.stdout.txt.gz](committed-unit-tests.stdout.txt.gz): complete test streams.

The closure is controlled-directory snapshot reading and declared-set integrity.
It does not establish statistical independence, historical trainer consumption,
authentic source ownership, semantic de-duplication, useful model quality,
production rewards or foundation-model feasibility. Full collection loading has
additional cost; the existing host-parity per-partition elapsed interval begins
after snapshot preparation and must not be represented as total input-validation
cost. No new model training occurred in these controls.
