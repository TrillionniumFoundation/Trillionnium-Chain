# HCSN conservative output calibration — scientific round 2

**Result: pooled error improved, but stable cross-source and cross-category gains
remain unqualified.** This directory contains the exact scientific implementation
and protocol for a completed, bounded experiment on six already trained video
models. It contains no video, decoded frame array, checkpoint, credential or
private input payload. Round 1 remains immutable in its separate package.

The experiment selected a past-motion gate on the original DAVIS training and
validation captures, sealed all six policies, and then evaluated 60 previously
unused KTH captures once. The selected coefficient was **alpha = 1** for every
model: the method falls back to copy-last on low-motion inputs and otherwise
returns the model's unchanged forecast. It did not produce a new weight edit or
select nontrivial scalar shrinkage.

## Actual result and qualification boundary

The held-out roster was fixed before acquisition: six actions, people 01, 04,
09, 10 and 22, and scenarios d1 and d4. There were 60 captures, 1,440 decoded
frames, and 17 overlapping four-context/four-future windows per capture. Each
frame was RGB, resized to 32 by 32 with Pillow BILINEAR. Seeds 2993 and 2995
were averaged within each capture before aggregation. The five people are
clusters shared across actions and scenarios; no random-population sampling or
independence of those people is established. Seeds and overlapping windows
are not independent environmental samples.

The pooled mean squared errors below use exactly the same external captures.
The image values are normalized to [0,1].

| Predictor family | Mean squared error |
|---|---:|
| Original HCSN | 0.002205781482581155 |
| Round-1 edited HCSN | 0.0021921404621345936 |
| Original MLP | 0.002164873393978797 |
| Gated original HCSN | 0.0021507617522065372 |
| Gated round-1 edited HCSN | 0.0021459783089221307 |
| Gated original MLP | 0.002150222275286269 |
| Copy-last | 0.0022759048997261565 |
| Clipped constant velocity | 0.0042776935718744635 |

The gated edited HCSN improved pooled MSE by 5.7088% versus copy-last, 2.1058%
versus its raw edited model, 2.7112% versus the raw original HCSN, and 0.1974%
versus the equally calibrated MLP. Those averages do not establish the proposed
stable-gain qualification. Every negative outcome remains in the raw results.

| Action | Improvement versus copy-last | Improvement versus gated MLP |
|---|---:|---:|
| Boxing | -1.7338% | +1.1011% |
| Handclapping | -9.1629% | -1.8139% |
| Handwaving | -0.5443% | -2.8153% |
| Jogging | +8.6286% | -2.0463% |
| Running | +6.0021% | +4.1515% |
| Walking | +9.7054% | -5.6098% |

All three hand-action categories regress versus copy-last in both scenarios.
Against the gated MLP, four action means, scenario d4, people 04 and 10, and
nine of the twelve action-by-scenario cells regress. The exact retained
capture counts versus gated MLP are 11 improvements, 35 regressions and 14
ties. Against raw original HCSN, all six action means improve, but 12 of 60
captures and the jogging/d1, running/d1 and walking/d1 cells regress.

An independent audit also found one arithmetic sign sensitivity: for
running/person01/d1, the reported gating-versus-own-raw improvement is
1.734723475976807e-18 for each HCSN family, while `math.fsum` recomputation
returns zero. The original 41/19/0 win/loss/tie counts remain unchanged in the
scientific result; the audit separately records 40/19/1. A post hoc 1e-12
near-zero diagnostic is labelled as such and was never used to select policies.
The first audit's explicit failure and the corrected audit wrapper are retained.
No scientific result or threshold was changed to obtain an audit pass. The
audit field `independent_person_clusters: 5` counts distinct subject identities;
it does not establish a sampling or statistical independence assumption.

KTH was already revealed in round 1. These are new people and captures within
that known source, not a new third source. This study does not constitute a full
source-by-category Cartesian evaluation, a population guarantee, architectural
superiority, net production usefulness, or production activation. The same
round-2 calibration budget was given to HCSN and MLP; the edited HCSN also has
its earlier round-1 head-search history. Total historical search budgets are
therefore not equal across architectures.

A subsequent descriptive decomposition used only retained errors and inner
products; it performed no new forwards. For the gated edited HCSN, all 27 active
handclapping windows regress versus copy-last. Its target-dependent diagnostic
ratio B/D is about 0.087, compared with the deployed coefficient 1. This identifies
poor alignment and overcorrection on that revealed slice. These oracle ratios
use future targets, are explicitly labelled post hoc, and are not new selected
policies or fresh validation evidence. The frozen R2 policy remains unchanged.

## Method and mathematical scope

`PROTOCOL_ROUND2.md` was frozen before any new external AVI payload or pixel was
read. `MATHEMATICAL_SCOPE_ROUND2.md` gives the exact fixed-forecast objective,
constrained scalar optimum, convex-mixture identity, error bound, and the
counterexample to universal no-regression claims.

Let P be an already completed four-step autoregressive forecast, C copy the
last context frame, R=P-C, and E=Y-C. The output is C+gR, with a context-only
gate and a coefficient in [0,1]. The mixed output is not fed back into the
recurrent model. On a fixed training active set, the real-arithmetic optimum is
`clip(sum(R*E) / sum(R*R), 0, 1)`, with zero chosen for a zero denominator.
This optimizes the stated fixed-forecast training pixel objective. It does not
optimize a different recurrence that feeds mixed frames back into its state.

The past-only statistic q is the F64 mean of the squared differences between
successive frames in the four-frame context. Thresholds are the original
training distribution's quantiles [0, .1, .25, .5, .75, .9], using explicit
linear interpolation. Each model has nine candidates: copy-last, unchanged
model, global scalar fit, and six gated scalar fits. This is 54 cached-policy
candidates in total, not 54 extra neural forward passes.

A policy is eligible only if every one of the seven original DAVIS validation
captures has MSE no greater than copy-last plus 1e-12. Eligible policies are
ranked by validation capture mean, active fraction, and candidate index. The
actual conditional implementation is then checked against the cached forecast
and the same guard. All six models selected candidate 5, alpha 1, and the
strict gate `q > 0.00020128143867531318`, the training 25th percentile. The gate
was active on 267/357 training windows and 89/119 validation windows.

The finite validation guard passed, but reusing those validation captures for
selection does not make it a population guarantee. On an unseen future Y=C,
any nonzero correction has positive loss while copy-last has zero loss. Thus a
past-motion gate alone cannot prove universal improvement. The retained
future-dependent inner products and error bounds are post hoc diagnostics,
never inference inputs or external selection criteria.

## Scientific execution and resource record

Selection really executed through the original HeptaRuntime Colab CPU600
interface, on an owned `qiqian` runtime. The request was
`chain-gains-conservative-r2-9703292-qiqian-cpu600-v2`; the provider job was
`9fc5b7b9-2403-4581-8712-3cea1d97eb11`. Collection verified all artifact bytes
and confirmed runtime release. Python was 3.13.18, Torch 2.14.1+cpu and NumPy
2.4.6, with one thread and CPU affinity [0].

Selection took 26.864787494 seconds of measured scientific code. It executed
2,142 training windows, 714 raw validation windows and 534 actual gated
verification windows: **3,390 neural windows**. All 54 candidates and their
train/validation/capture/horizon/window scores are retained. Reported maximum
RSS was 662,356 KiB. No model weights or optimizer state changed.

All six policies were sealed at 2026-12-30 16:55:46.996 UTC. Payload acquisition
began at 17:00:25.440 UTC. External decoding began at 17:07:50.210 UTC, after
the separate evaluation-source freeze. Acquisition retained normal-TLS range
and CRC/SHA receipts for all 60 named AVI members. There were no replacements.
Decoding used FFmpeg 8.0.1, Pillow 11.3.0 and NumPy 2.0.2; every inspected input
had one video stream and no audio stream.

The later external Colab request
`chain-gains-conservative-r2-eval-9703292-qiqian-cpu600-v1` was rejected at plan
with `NO_READY_ACCOUNT` / `ACCOUNT_OR_REQUEST_BUSY`. Its original identity was
then inspected as `REQUEST_NOT_FOUND`. A read-only Colab readiness check still
reported busy; the corresponding Kaggle check reported `HTTP_ERROR` and not
ready. No external cloud execute or allocation occurred. These records are
retained. A new explicit local fallback then executed the unchanged frozen
source exactly once; no unknown scientific request was duplicated.

External execution used the existing ROG CPU environment: Python 3.12.3,
Torch 2.9.1+cpu, NumPy 2.3.5, CPU affinity [31], one thread, and nice 15. It
finished in **8.566308958 scientific seconds / 9.494997518 wall seconds**, with
maximum RSS 1,071,384 KiB. The per-process limits were CPU 550/560 seconds,
address space 16 GiB, output file size 4 MiB, 64 open files, and no core dumps.
No aggregate cgroup memory or CPU enforcement is claimed. All private input
bytes were checked before and after execution. The Colab and ROG environments
differ; all external comparisons use the same ROG process and environment.

Actual external neural work was **6,120 raw windows + 2,832 gated windows =
8,952 neural windows**. Each selected policy called its model on 472 of 1,020
windows, or 46.2745%, skipping 53.7255%. Two evaluated control prediction sets
covered 2,040 windows; internal copy/mixing operations are not additional
neural windows. Weights were already resident. Timing includes single sequential
measurements of the gate and inference and is not a controlled latency or energy
benchmark; reduced call counts are not measured cold weight-loading savings.

Failures before the successful selection are also preserved: an initial
reserved-artifact-name plan rejection, a later `EDQUOT` during pre-plan source
staging, and the exact own-task duplicate-staging recovery. The earlier failed
Tomas round-1 cloud job remains a separate unresolved execution observation;
round-2 success does not retroactively mark it stopped or successful.

## Code provenance, dependencies and private input contract

The four model/config support files are byte-identical copies from
`TrillionniumFoundation/hepta-private-ci` at commit
`be766499be4916d068cc7e3b0e7f64b881433ef4`, under
`research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/source`.
`UPSTREAM_PROVENANCE.json` records exact repository paths, blob identifiers,
SHA-256 hashes and source URLs. `LICENSE.upstream.txt` contains the upstream
Apache-2.0 license. The scientific model is the actually trained small HCSN
video predictor, not a retired LLM, a synthetic parameter fixture, or another
operator's live large-model job.

The numerical code requires Python, NumPy and CPU Torch. Acquisition uses
`curl`; decoding requires NumPy, Pillow, `ffprobe` and `ffmpeg`. The exact tested
versions are recorded above and in the execution/data manifests. No dependency
upgrade, account change or quota change is part of this package.

The KTH publisher permits non-commercial use and requests citation to Schuldt,
Laptev and Caputo, ICPR 2004:
<https://www.csc.kth.se/cvap/actions/>. The original DAVIS input manifest carries
its own research/data terms. Media and model artifacts remain private; this
package grants no additional redistribution rights or repository access.

For selection, an authorized private input directory must contain exactly these
scientific files, plus the task manifest created below:

- `DATA_MANIFEST.json`, `train.npz`, `validation.npz` from the original DAVIS V2
  split: 21 training and 7 validation captures.
- `hcsn_2993.zip`, `hcsn_2995.zip`, `mlp_2993.zip`, `mlp_2995.zip`, containing the
  selected original training checkpoints.
- `selected_hcsn_2993.pt`, `selected_hcsn_2995.pt`, the exact round-1 edits.
- `R1_SELECTION_RESULT.json`, `R1_SEALED_MODELS.json`, the immutable round-1
  result and seal.

Selection checks the fixed R1 result/seal hashes and the model-state identities.
The original HCSN checkpoint steps are 400 and 200 for seeds 2993 and 2995;
both MLP checkpoints are step 400. Exact input identities are retained in the
collected selection result, seal and input attestation.

For external replay, use exactly the six checkpoint files above,
`SEALED_POLICIES_ROUND2.json`, `EXTERNAL_DATA_MANIFEST.json`, and six arrays
`kth_boxing.npz`, `kth_handclapping.npz`, `kth_handwaving.npz`, `kth_jogging.npz`,
`kth_running.npz`, `kth_walking.npz`. The fixed evaluation binding requires the
original completed policy seal and acquisition provenance. Training and
validation arrays are forbidden in external evaluation.

Each private file must be an ordinary single-link file with owner-private
permissions, not a symbolic link. CPU600 permits at most 16 declared inputs,
4 MiB per file and 8 MiB total. `make_private_manifest_round2.py` adds the task
manifest, producing 12 selection inputs or 15 evaluation inputs. Use a new
manifest/output path; the helpers refuse to overwrite existing declarations.

## Local replay entry points

These are explicit replay examples for inputs that the operator already has
permission to use. Run from this source directory with an installed CPU Torch
environment. Use new output directories for each request.

```sh
python make_private_manifest_round2.py select \
  --private-inputs /absolute/private/round2-selection-inputs \
  --request-id your-r2-selection-replay \
  --output /absolute/private/r2-selection-private-manifest.json
python run_round2.py select \
  --private-inputs /absolute/private/round2-selection-inputs \
  --output /absolute/private/r2-selection-replay-output
```

```sh
python make_private_manifest_round2.py evaluate \
  --private-inputs /absolute/private/round2-external-inputs \
  --request-id your-r2-evaluation-replay \
  --output /absolute/private/r2-evaluation-private-manifest.json
python run_round2.py evaluate \
  --private-inputs /absolute/private/round2-external-inputs \
  --output /absolute/private/r2-evaluation-replay-output
```

A selection rerun records new timestamps and timings, so its JSON seal hash will
not generally equal the original seal. The frozen external replay deliberately
requires the **original** seal SHA-256 below. A fresh study with a new seal must
use a new, explicitly frozen binding and an unused prospective roster before
its external pixels are acquired. It cannot silently replace this binding or
reuse the now-revealed 60 captures as a new blind holdout.

The acquisition helpers are snapshot-bound to the original task's exact
roster/metadata and take their declared CLI arguments (`--help` shows them).
They retain acquisition identities and refuse sample replacement. They are
included to reconstruct the completed procedure, not to authorize new media
collection or silently modify the prospective roster.

## Original HeptaRuntime Colab entry points

`frozen_cloud_sources/COLAB_SELECTION_SOURCE_V1.py` and
`frozen_cloud_sources/COLAB_EVALUATION_SOURCE_V1.py` are the exact self-contained
public-source bundles used in this study. They contain scientific source only.
The added local CLI helpers and this README were prepared after execution and
do not change those frozen bundles or any scientific source hash.

Use a new explicit request identity and the original router interface. The
following selection example uses all nine scientific artifacts:

```sh
hepta-compute plan --provider colab --account qiqian --accelerator cpu \
  --timeout 600 --request-id your-r2-selection-replay \
  --source /absolute/source/frozen_cloud_sources/COLAB_SELECTION_SOURCE_V1.py \
  --private-input-manifest /absolute/private/r2-selection-private-manifest.json \
  --colab-resource-profile private-ml-cpu600-as16g-art96m-v1 \
  --colab-private-inputs-cpu600-v1 \
  --artifact artifacts/CONTROL_WINDOWS.json \
  --artifact artifacts/SEALED_POLICIES_ROUND2.json \
  --artifact artifacts/SELECTION_RESULT_ROUND2.json \
  --artifact artifacts/CANDIDATE_WINDOWS_original_hcsn_2993.json \
  --artifact artifacts/CANDIDATE_WINDOWS_original_hcsn_2995.json \
  --artifact artifacts/CANDIDATE_WINDOWS_edited_hcsn_2993.json \
  --artifact artifacts/CANDIDATE_WINDOWS_edited_hcsn_2995.json \
  --artifact artifacts/CANDIDATE_WINDOWS_original_mlp_2993.json \
  --artifact artifacts/CANDIDATE_WINDOWS_original_mlp_2995.json
hepta-compute execute --request-id your-r2-selection-replay
hepta-compute collect --request-id your-r2-selection-replay
```

For external replay, plan the exact evaluation bundle with the external private
manifest and these eight scientific artifacts:

```sh
hepta-compute plan --provider colab --account qiqian --accelerator cpu \
  --timeout 600 --request-id your-r2-evaluation-replay \
  --source /absolute/source/frozen_cloud_sources/COLAB_EVALUATION_SOURCE_V1.py \
  --private-input-manifest /absolute/private/r2-evaluation-private-manifest.json \
  --colab-resource-profile private-ml-cpu600-as16g-art96m-v1 \
  --colab-private-inputs-cpu600-v1 \
  --artifact artifacts/EXTERNAL_RESULT_ROUND2.json \
  --artifact artifacts/WINDOW_SCORES_ROUND2.json \
  --artifact artifacts/CORRECTION_DIAGNOSTICS_original_hcsn_2993.json \
  --artifact artifacts/CORRECTION_DIAGNOSTICS_original_hcsn_2995.json \
  --artifact artifacts/CORRECTION_DIAGNOSTICS_edited_hcsn_2993.json \
  --artifact artifacts/CORRECTION_DIAGNOSTICS_edited_hcsn_2995.json \
  --artifact artifacts/CORRECTION_DIAGNOSTICS_original_mlp_2993.json \
  --artifact artifacts/CORRECTION_DIAGNOSTICS_original_mlp_2995.json
hepta-compute execute --request-id your-r2-evaluation-replay
hepta-compute collect --request-id your-r2-evaluation-replay
```

Proceed from a successful plan only. For an unknown execution outcome, inspect
and reconcile the same original identity before any further dispatch. Account
readiness never authorizes taking over another task's runtime. CPU600 adds
`hepta-input-attestation.json` and `hepta-process-resources.json` automatically;
**do not declare these reserved names as `--artifact` arguments**.

## Evidence and exact identities

The full selection evidence archive contains all cached-policy and actual gated
verification window errors. Its independent audit checked 109,480 horizon
errors and 8,640 aggregates, with maximum aggregate difference 1.39e-17.
The full external evidence archive contains all 14 score sets, six correction
records, the sealed policies, data provenance, execution receipts, cloud refusal
records and both audit versions. Its successful audit checked 57,120 horizon
errors, 4,270 score aggregates, 688 family aggregates and 1,479 comparison
aggregates. Score differences were at most 1.39e-17; the larger 2.13e-14 maximum
comparison difference is on the relative percentage scale. All audit work used
retained numerical records and performed zero new model forwards or decoding.

| Immutable artifact | SHA-256 |
|---|---|
| Frozen selection source | `b08f5a5ef513532d020a0bd208356f18698e0336ae69847ca00bcf8aafa924b5` |
| Frozen evaluation source | `f54a537fb7ebf82489670ecb05e003b3e6fb5fba3dd007122057884700facad8` |
| Original R2 policy seal | `831b6907522a45f9c2f9478ea8fa535b4fe13829774e642350e5bb0d1c5ac4f4` |
| Selection result | `f7254a68352d45b07d646e0290f08598c258905461cace4e97a6a9865a3017de` |
| External data manifest | `8d3636c082dcb822059ecc27aa53cb59a6b81fcf08a8dacc21861d0f4d75ef70` |
| External result | `27af752fd8a6ad4fbfadc736369c6d7a9d69b034bd3533b9cca038318f619083` |
| External window errors | `6f0153362356eb82b76e60a09aa6fb1694ec030546c1f9a2f9a068563cdb0c51` |
| Selection evidence ZIP | `d52ddd79ad284d805be544230570cf14e3de7350a0a992f272fd9f0c0c98a599` |
| External evidence ZIP | `f3c6e6113d275b1eb07a4f81ba724721550e27415777f149d92dcc2780f74f1b` |

The separately published pure-source and evidence manifests enumerate every
packaged file. Operational scripts and failure receipts are preserved in the
stage evidence bundle, rather than being presented as additional scientific
trials. No archived private frames or checkpoint payloads are included.
