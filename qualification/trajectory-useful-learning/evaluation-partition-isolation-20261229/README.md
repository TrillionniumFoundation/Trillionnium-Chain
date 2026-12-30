# Evaluation partition overlap: reproduced verifier omission

This component corrects a producer/verifier inconsistency using the current
default-main source, `660e56ddb933c9a30740599d86ea932d07dc6f5e`.
The review branch is `fix/chain-evaluation-partition-isolation-20261229-b949`.
It is an isolated repair for the existing integration candidate's later source
review; it is not an integration merge or qualification of that candidate.

## Finding and before/after observations

The original [`freeze_bundle`](../../../formal/pon-nakamoto-v1/evaluation_bundle.py)
requires disjoint task IDs, source groups and source-content identities across all
partitions. The original `evaluate_bundle` checked each supplied partition against
its own manifest and replayed calibration selection, but did not compare the
actual calibration/evaluation task IDs or source-content identities with each
other. `verify_bundle` compares declared source groups, which cannot detect content
or task reuse under different group labels.

A directly constructed, internally consistent bundle therefore passed the
evaluation path even when the producer rejected the same partition inputs. The
external expected digest in these controls was recomputed for the supplied bundle;
this establishes a missing input invariant, not a substitution under an unchanged
externally pinned digest.

All four original-source controls returned `primary.cluster_gate = true` and
empirical marginal value `1/1`. `public_reward_eligible` remained `false`:

| Reused field | Reused rows out of 24 | Original producer | Original evaluator | Corrected evaluator |
| --- | ---: | --- | --- | --- |
| `id` | 1 | `PARTITION_OVERLAP` | Accepted | `PARTITION_OVERLAP` |
| `id` | 24 | `PARTITION_OVERLAP` | Accepted | `PARTITION_OVERLAP` |
| `source_content_sha256` | 1 | `PARTITION_OVERLAP` | Accepted | `PARTITION_OVERLAP` |
| `source_content_sha256` | 24 | `PARTITION_OVERLAP` | Accepted | `PARTITION_OVERLAP` |

The one-row cases matter: different manifest roots can commit to overlapping sets.
Comparing roots for equality alone would leave that omission intact.

These are fabricated integer-model fixtures. They establish input-validation
behavior, not learned accuracy, actual agent imitation or independent useful work.

## Six-line correction

`evaluate_bundle` now validates the supplied calibration manifest before computing
the task-ID and source-content intersections with the supplied evaluation rows.
Any overlap raises the existing `PARTITION_OVERLAP` error before any inference.
The calibration replay, model/control bindings, grouped metric, statistical policy
and all external authority flags remain in place.

Conforming output of `freeze_bundle` already satisfies this condition. The change
adds no signed domain, record field, stored schema, acceptance right or payment
path. It leaves the descriptive target-decoder V1 interface unchanged.
The extra bounded calibration-manifest check is metadata work; no runtime speed
improvement is claimed.

Three regression tests in the existing
[`test_evaluation_bundle.py`](../../../formal/pon-nakamoto-v1/test_evaluation_bundle.py)
cover partial and complete reuse for both identity fields, rejection before
inference, and a valid positive control with identical labels/features but distinct
task and source-content identities.

## Evidence and exact reproduction

- [`partition-overlap-before.json`](partition-overlap-before.json): all four
  producer/verifier inconsistencies on the original main evaluator.
- [`partition-overlap-before-tests.txt.gz`](partition-overlap-before-tests.txt.gz): four
  failing regression subcases on that original evaluator, with the positive control
  passing. These original failures are retained.
- [`partition-overlap-after.json`](partition-overlap-after.json): all four inputs
  rejected by the corrected evaluator.
- [`partition-overlap-after-tests.txt`](partition-overlap-after-tests.txt): six
  related formal suites, **152 tests passed in 30.254 seconds** in this checkout.
- [`local-checks.json`](local-checks.json): original `--dev` preflight PASS for all
  26 workspace packages, `git diff --check` PASS, base/branch and patch identity.
- [`evaluation-partition-overlap.patch.gz`](evaluation-partition-overlap.patch.gz): the
  complete two-file implementation/test delta, six plus 36 added lines.

The two gzip files retain the original bytes exactly. The initial staged whitespace
check flagged a standard patch context line and a trailing space emitted by unittest.
That failed check is retained in
[`publication-preflight-initial.json`](publication-preflight-initial.json).
Lossless compression preserves both original artifacts without rewriting failures
or changing the repository's whitespace policy. Decompress with `gzip -dc` to view
or apply the patch and to read the original failed-test transcript.

The original evaluator SHA-256 is
`69468989c22369f812a866fde48ed4c8dd16f15306620a222527d4e645f5699f`.
The corrected evaluator SHA-256 is
`a76f8c47f56c8c6cda5f799a9c0582d46331a72706adfeddb0451413dbf45f1c`.
Both identities are recorded by the diagnostic itself.

From the repository root:

```bash
python3 qualification/trajectory-useful-learning/evaluation-partition-isolation-20261229/probe_partition_overlap.py --source-ref 660e56ddb933c9a30740599d86ea932d07dc6f5e
python3 qualification/trajectory-useful-learning/evaluation-partition-isolation-20261229/probe_partition_overlap.py
```

The revision option loads only that revision's `evaluation_bundle.py`; unchanged
dependencies and fixture constructors come from this checkout. It does not change
the checkout or qualification records, and is not a substitute for qualifying an
entire historical checkout.

From `formal/pon-nakamoto-v1`:

```bash
python3 -m unittest -v test_evaluation test_evaluation_bundle test_llm_adapter_contract test_model_acceptance test_model_window_history test_model_generation_sequence_context
```

The initial investigation ran on PR #1120's `b5a8c4b` source. The evaluator and its
`evaluation.py`, `model_contract.py`, `contract_wire.py` and original test fixture
were individually checked to have the same Git blobs on main. Following a local
environment replacement, this component was recreated from a fresh main checkout
and every before/after observation and test log above was executed again. The
new records do not substitute the prior environment's test run for this source.

## Limits and integration boundary

The correction compares the two partitions actually supplied to `evaluate_bundle`.
Other partition contents, including training rows, are absent from this API; the
change cannot prove their disjointness beyond existing manifest/source-group checks.
Renamed or semantically duplicated sources with different declared content identities
still require source-owner provenance and custody. Equal labels or feature vectors
alone are not evidence of identical source material.

The result concerns evaluation validity. It does not establish a payment bypass,
new model benefit, decentralized users or production readiness. A new Hepta window
revision or partition label is also not itself a new training contribution or
earned payment; those require the existing exposure, lineage and settlement owners.

This branch inherits the default main's actual boundary checks. No source guard,
qualification flag, activation setting or frozen PR #1120 metadata was changed.
Its source/test delta is for review through the existing integration route, whose
own source qualification remains required. The 152 tests and development preflight
are component evidence; no complete Rust workspace/Clippy, hosted integration or
production qualification is asserted here. This audit worker did not commit, merge
or push the component.
