# Bounded HCSN terminal-head editing experiment

This directory reproduces a small, explicitly limited experiment on two **actually
trained** DAVIS video V2 HCSN checkpoints. It preserves the original recurrent
model and first head layer, solves 33-by-33 ridge systems for the last affine
head, selects candidates on the original DAVIS validation captures, and evaluates
the sealed choices on a separately acquired fixed KTH roster. It is not a
production model adapter and does not establish stable general usefulness.

Read `PROTOCOL_V1.md` before running. The protocol was frozen before the new
external source was decoded. The exact scientific selection script is
`head_edit_v1.py`; `evaluate_frozen_v1.py` is an evaluation-only entry point.

## Source and licensing

The four unmodified upstream files are `patch_models.py`, `video_metrics.py`,
`pinned_upstream/model.py`, and `pinned_upstream/config.py`. Their authoritative
repository is `TrillionniumFoundation/hepta-private-ci`, commit
`be766499be4916d068cc7e3b0e7f64b881433ef4`, under
`research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/source/`.
`UPSTREAM_PROVENANCE.json` records the exact repository paths, Git blob IDs,
byte lengths, SHA256 values, and URLs. All four copies were checked against that
commit. Its root Apache-2.0 license is reproduced in `LICENSE.upstream.txt`.
Access to the private repository and private checkpoint artifacts is still
required to independently obtain the original weights. None is bundled here.

KTH's official source is <https://www.csc.kth.se/cvap/actions/>. Its publisher
permits non-commercial use. The fixed roster is six action categories, subjects
02, 03, 05, 06, 07, 08, scenario d1, first 24 frames. Keep the videos and derived
pixel arrays in private research storage. This code does not grant additional
rights to any dataset or checkpoint. The original DAVIS manifest and dataset
license continue to apply to its private arrays. No media, weights, credentials,
or private NPZ files belong in a public source commit.

## Inputs and dependencies

The scientific code needs Python 3.12, NumPy, and CPU PyTorch. The decoder needs
NumPy, Pillow, FFmpeg, and ffprobe. Actual installed versions, CPU affinity,
thread counts, RSS and execution durations are recorded in results. No automatic
dependency installation occurs. The observed ROG environment was Python 3.12.3
and PyTorch 2.9.1+cpu; an execution result must state its own actual environment.

For selection, privately stage these seven existing files, each mode 0600:

- `DATA_MANIFEST.json`, `train.npz`, `validation.npz` from the original DAVIS V2 run.
- `hcsn_2993.zip`, `hcsn_2995.zip`, `mlp_2993.zip`, `mlp_2995.zip` from that run.

The HCSN checkpoints are seed 2993, `step_0400.pt`, and seed 2995,
`step_0200.pt`. The MLP checkpoints are both `step_0400.pt`. A ZIP must contain
exactly one member with the requested suffix. The experiment never reconstructs
missing weights. Each declared input is checked by length and SHA256 before use.

The manifest helper uses exclusive creation and never overwrites a previous
manifest. Use a fresh private directory for each phase:

```sh
python make_input_manifest.py select \
  --private-inputs /absolute/private/selection-inputs \
  --request-id your-explicit-selection-request \
  --output /absolute/private/selection-manifest.json
python run.py select \
  --private-inputs /absolute/private/selection-inputs \
  --output /absolute/private/new-selection-run
```

Local runs should be executed with one CPU of affinity and normal task-owned
resource limits, as in the cloud contract. `run.py` creates a fresh output
directory. It does not allocate remote resources or touch an existing service.

## Selection output and external decoding

Selection writes `artifacts/RESULT.json`, `artifacts/SEALED_MODELS.json`, and two
`selected_hcsn_<seed>.pt` files. It must complete both seeds and have
`external_source_evaluated: false` before running the external decoder. Preserve
the result as `SELECTION_RESULT.json` in the evaluation inputs. Preserve the
seal and exact checkpoint files without rewriting or reserializing them.

The task's acquisition metadata comprises `SELECTION.json`, `CAPTURE_PLAN.json`,
and `DOWNLOAD_RESUME_RESULT.json`. The plan binds exactly 36 selected AVI
members to their source ZIP URL, ETag, compressed byte extent, CRC and lengths.
The acquisition operator retained partial downloads and request failures;
resuming a fixed extent did not replace a capture. The 36 complete AVI files
are under `download-resume-02/`. These acquisition records are separate evidence,
not generated images. The frozen decoder deliberately accepts only the recorded
selection and plan hashes. A new experiment must preregister a new protocol and
roster instead of silently changing these constants.

The public metadata copies are in `kth_metadata/`. `acquire_kth_v1.py` is a
parameterized reproduction of the actual range-download/resume operator. It
verifies their frozen hashes, enforces the fixed roster and 128 MiB compressed
budget, checks normal TLS/HTTP range identity and ETag, and verifies each entire
AVI's length and CRC before saving it. Its metadata-only check performs no
network access or pixel decoding:

```sh
python acquire_kth_v1.py --root /absolute/private/kth-acquisition --verify-metadata-only
python acquire_kth_v1.py --root /absolute/private/kth-acquisition
```

The actual first run used the retained task-specific resume operator; it
downloaded all 36 exact members. The parameterized reproduction's local check
validated its roster and metadata; the 71.6 MB acquisition was not downloaded a
second time solely to test the packaging wrapper.

```sh
python decode_kth_v1.py \
  --acquisition-root /absolute/private/kth-acquisition \
  --seal /absolute/private/new-selection-run/artifacts/SEALED_MODELS.json \
  --selection-result /absolute/private/new-selection-run/artifacts/RESULT.json \
  --seal-sha256 THE_ACTUAL_COMPLETED_SELECTION_SEAL_SHA256 \
  --ffmpeg /absolute/path/to/ffmpeg \
  --ffprobe /absolute/path/to/ffprobe \
  --output /absolute/private/new-kth-decoded
```

This writes six `kth_<category>.npz` arrays and
`EXTERNAL_DATA_MANIFEST.json`, with original AVI, decoded-frame, resized-frame
and output hashes. It rejects a missing/corrupt capture, wrong dimensions or any
audio stream. It uses exactly 24 decoded RGB frames, Pillow BILINEAR 32-by-32,
and no crop or resampling of time. A failed decoder leaves its failure receipt;
it never substitutes a different sample. The complete seed seal is verified
before the first ffprobe or ffmpeg launch.

For evaluation, stage the four original ZIPs, the two selected PT files,
`SELECTION_RESULT.json`, `SEALED_MODELS.json`, `EXTERNAL_DATA_MANIFEST.json`, and
the six `kth_<category>.npz` arrays. This is 15 files before the task manifest,
16 after it. No train or validation arrays are needed:

```sh
python make_input_manifest.py evaluate \
  --private-inputs /absolute/private/evaluation-inputs \
  --request-id your-explicit-evaluation-request \
  --output /absolute/private/evaluation-manifest.json
python run.py evaluate \
  --private-inputs /absolute/private/evaluation-inputs \
  --output /absolute/private/new-evaluation-run
```

## HeptaRuntime Colab entry

The cloud bundle contains public code only. Private data is declared through the
existing authorized HeptaRuntime input contract; it is never embedded in source.

```sh
python make_cloud_bundle.py select --output /absolute/private/selection-source.py
hepta-compute evaluate --provider colab --account ACCOUNT --accelerator cpu --timeout 600
hepta-compute plan --provider colab --account ACCOUNT --accelerator cpu --timeout 600 \
  --request-id your-explicit-selection-request \
  --source /absolute/private/selection-source.py \
  --private-input-manifest /absolute/private/selection-manifest.json \
  --colab-resource-profile private-ml-cpu600-as16g-art96m-v1 \
  --colab-private-inputs-cpu600-v1 \
  --artifact artifacts/RESULT.json --artifact artifacts/SEALED_MODELS.json \
  --artifact artifacts/selected_hcsn_2993.pt --artifact artifacts/selected_hcsn_2995.pt
hepta-compute execute --request-id your-explicit-selection-request
hepta-compute inspect --request-id your-explicit-selection-request
hepta-compute collect --request-id your-explicit-selection-request
```

Use `make_cloud_bundle.py evaluate` and the evaluation input manifest for the
second request. Declare `artifacts/EXTERNAL_RESULT.json` and
`artifacts/WINDOW_SCORES.json` as the scientific outputs. The private CPU600
route automatically adds `hepta-input-attestation.json` and
`hepta-process-resources.json`; these names are reserved and must not be supplied
as explicit `--artifact` arguments. Use the account that current readiness and task ownership
authorize; this example does not select or rotate accounts. An unknown provider
outcome must be reconciled on its original binding before replay. A router CLI
exit code alone is not evidence that the model ran. Keep source, input and
provider receipts even when allocation, upload or execution fails.

The CPU600 contract allows at most 16 input files, 4 MiB per file and 8 MiB total.
Its scientific child has one CPU of affinity, 600-second wall timeout, 550/560
CPU seconds, 16 GiB address-space bound and 4 MiB per work file. These are
per-process limits, not an aggregate cgroup memory or CPU guarantee.

## What results mean

For each seed, fixed designs use 357 overlapping training windows, 64 patches,
and four horizons (91,392 design rows). The 13 candidates, including the
unchanged original, each receive 119 actual autoregressive validation windows.
Two seeds therefore entail 714 design windows and 3,094 selection forward
windows. The ridge solve is exact only for its fixed-design quadratic surrogate
in real arithmetic; conditioning, residual and F32 rounding are reported.
Validation chooses the actual nonlinear rollout loss. There are no gradient or
optimizer steps in this edit experiment.

External evaluation has 36 captures, 612 overlapping windows, six stored models
and two analytic controls: 3,672 model forward-window evaluations and 1,224
control windows when complete. Overlapping windows are not independent samples.
Seeds are averaged within captures before environmental aggregation. The six
people are clusters across actions. Retain every category and regression;
positive pooled mean alone is insufficient to claim stability. This KTH six
category slice is not a complete DAVIS-by-KTH-by-category Cartesian qualification,
and pixel prediction is not general task usefulness or production adoption.

No source file here sends a user effect, activates a service, changes a financial
account, or establishes Chain migration qualification. Consult the separate
evidence report for actual execution counts, failures and observed effects.

## Observed new-source result

The completed external-only run evaluated the original 36 KTH captures with the
same pre-external model seal. Across seed-averaged captures, selected HCSN MSE
was 0.001737720699, original HCSN 0.001745246787, original MLP 0.001778276359,
and copying the last frame 0.001818786622. The selected head reduced pooled MSE
by 0.431%, 2.281%, and 4.457%, respectively. These pooled results do not pass the
stable cross-category benefit gate:

| Category | MSE reduction vs original HCSN | vs original MLP | vs copy last |
| --- | ---: | ---: | ---: |
| boxing | -0.085% | -14.591% | -35.907% |
| handclapping | -0.783% | -19.173% | -56.074% |
| handwaving | +0.484% | -12.518% | -26.854% |
| jogging | +0.462% | +2.533% | +9.946% |
| running | +0.320% | +8.771% | +6.775% |
| walking | +1.116% | -4.543% | +11.778% |

A positive number means lower MSE; a negative number means a regression. Against
the original HCSN, 26 captures improved and 10 worsened; all six people had
positive category-averaged changes, but two categories regressed. Against MLP,
only 11 captures improved and 25 worsened. Against copy last, 18 improved and
18 worsened. Larger-error locomotion clips contribute most of the positive
pooled result. No category or failed comparison was removed.

The actual external science took 1.869 seconds, or 2.715 seconds including
process startup. Per-model scoring over 612 windows took approximately
0.389–0.430 seconds for HCSN and 0.079–0.082 seconds for MLP in this single pass;
these sequential measurements are not a controlled latency benchmark. The
measured cost comparison does not establish a net-benefit qualification. Peak
RSS was 300,252 KiB, with PyTorch 2.9.1+cpu, NumPy 2.3.5 and one thread on CPU 31.
The MLP is its original selected checkpoint; this round did not apply an equal
additional head-candidate search to MLP. This comparison therefore does not
establish architecture superiority under an identical additional tuning budget.

`EXTERNAL_RESULT.json` retains every capture/horizon aggregate and comparison;
`WINDOW_SCORES.json` retains 19,584 horizon MSE values in the frozen capture and
window order. Independently recomputing all aggregate means from these retained
errors matched the recorded scores within floating-point summation error. The
evaluation output-retention change occurred before its first confirmed
execution; the selection script, candidates and original seal were unchanged.

## This run's backend record

The first explicitly allocated Colab selection request returned
`FileNotFoundError`; its original job remained `unknown` after inspection and a
properly bound cancellation request. Two normal owner manager operations returned
`FIXED_RUNTIME_NOT_FOUND`. This was not rewritten as a successful cancellation
or counted as scientific execution. No cloud execute request was replayed.

The same frozen selection source was then run in an isolated ROG CPU directory
with one CPU of affinity, nice 15 and the stated CPU600 process limits. That
explicit fallback completed in 3.39 seconds including process startup (2.61
seconds inside the science script). Both seeds selected the preregistered
lambda=0.0001, alpha=0.25 candidate. The original source and validation result,
including rejected candidates, remain preserved. This selection result alone
does not establish cross-source gain. The separate external result records the
actual new-source outcome, all capture/horizon/window errors and its own backend.

The first local external-launch receipt was also unknown. Normal SSH inspection
found no original job directory, systemd unit, scientific output directory or
task input manifest. The ROG home filesystem had zero available bytes. Following
explicit task authorization, 20 owned pip HTTP download-cache bodies unchanged
for over 24 hours (22,985,642 bytes) were copied into an isolated `/tmp`
quarantine, length/SHA checked, fsynced and rechecked by inode/mtime before source
cache removal. A restoration manifest was retained. No model, checkpoint,
virtual environment, unknown job ledger or other task was removed or stopped.

After space became available, the native manager confirmed
`future_original_launch_fenced: true` and `retired_unobserved` for the exact
original request digest. Its historical outcome remains unknown, and no current
process-quiescence claim follows from that fence. A new explicit request then
ran the same frozen evaluation source in this task's `/tmp` directory and
completed successfully. Both unknown histories remain separate from actual
scientific execution counts. The final read-only Colab observation still showed
`RECONCILIATION_REQUIRED` / `unknown`, with no collected science artifacts.

## Reproduction-command erratum, 2026-12-30

The original R1 source package and scientific evidence remain retained with
their original hashes. During the separately frozen R2 plan, the current
private CPU600 route rejected an explicit `hepta-input-attestation.json`
artifact with `PRIVATE_INPUT_ATTESTATION_NAME_RESERVED`. Read-only inspection
returned `REQUEST_NOT_FOUND` for that rejected request; no execution or
allocation followed from it. The route also reserves
`hepta-process-resources.json`, and adds both attestation files automatically.
The examples above therefore declare only scientific outputs. This README
correction does not change any R1 scientific script, protocol, model, selection
seal, dataset, score or execution count. It does not assert a successful cloud
reproduction; the actual R1 backend and unknown outcomes remain as recorded.
