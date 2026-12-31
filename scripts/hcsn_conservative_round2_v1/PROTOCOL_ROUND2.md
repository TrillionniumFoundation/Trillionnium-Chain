# Frozen protocol: conservative output calibration, scientific round 2

## Separation from round 1

Round 1 is immutable in `gains_r2`. Its six original/edited HCSN and original MLP
models were trained or selected using DAVIS only. The 36 revealed KTH captures
(people 02, 03, 05, 06, 07, 08, scenario d1) are now development diagnostics.
They will not enter training, validation selection, or any claim of a new blind
test in this round. No model weights change in round 2.

The observed issue motivating this experiment is larger error than copy-last
in three hand-action categories, despite improved pooled MSE. The proposed
method shrinks an already completed model trajectory towards copy-last and can
skip neural inference using an input-only gate. It does not feed the shrunken
trajectory back into the recurrent model. The algebraic guarantees and their
limits are stated separately in `MATHEMATICAL_SCOPE_ROUND2.md`.

## Inputs and candidate construction

Use only original DAVIS V2 `train.npz` (21 captures, 357 windows) and
`validation.npz` (7 captures, 119 windows), their original manifest, the four
original checkpoint ZIPs, and the two exact round-1 selected HCSN checkpoint
files. Verify the round-1 seal and every weight identity. Keep all six models:
original HCSN, round-1 edited HCSN and original MLP, each at seeds 2993 and 2995.
MLP receives the identical new calibration class and selection budget.

For a four-frame context x, compute an input-only motion statistic

`q(x) = mean((x[:, 1:] - x[:, :-1])^2)`

over its three temporal differences, channels and pixels, in F64. This contains
no future frame, action label, source label, person identity or scenario label.
Derive six thresholds only from the training q distribution, at quantiles
`[0, .1, .25, .5, .75, .9]`, with NumPy's explicit linear interpolation method.
Repeated threshold values remain in the record as repeated candidates.

For each model, cache its original, unchanged full four-step forecast P on the
original training and validation inputs. Let C copy the final context frame
four times, R=P-C, and E=Y-C. For each active set q>threshold, fit

`alpha_F64 = clip(sum(R*E) / sum(R*R), 0, 1)`.

If the denominator is zero or the active set is empty, alpha is zero. Report
both numerator and denominator, the F64 coefficient, and its F32 representation.
All predicted pixels used to score a candidate use the actual F32 coefficient
and F32 mixing followed by clipping to [0,1]. A cache is a computation reuse;
it is not an additional neural forward for every policy candidate.

Each of the six models has exactly nine candidates, in this order:

1. Pure copy-last (alpha=0; no neural inference).
2. The unchanged full model (alpha=1; all inputs active).
3. The fitted global coefficient (all inputs active).
4. Six fitted coefficients, one for each training-derived threshold above.

This enumeration contains 54 policies total. Every candidate retains its
training and validation capture/horizon/window errors, active-window fraction,
fitted scalar statistics and rejection reason. There is no gradient update,
optimizer update, backbone edit or additional head fit.

## Validation guard, selection, and actual conditional implementation

A candidate is admissible only if **every** original validation capture's
measured MSE is no more than its copy-last MSE plus 1e-12. This is a finite
validation check, not an out-of-distribution theorem. Pure copy-last is always
available. Among admissible candidates, rank by mean validation capture MSE,
then smaller active-window fraction, then lower candidate index.

Verify the ranked choice using actual gated inference: compute q first, return
C immediately for inactive inputs, and execute the unchanged model only for
active inputs. Compare its forecast to the cached-policy forecast, with maximum
pixel difference at most 2e-6, and recheck the same capture guard. If a candidate
fails that verification, retain the failure and try the next admissible ranked
candidate. Copy-last is the terminal fallback. This entire procedure occurs on
the original training/validation data before any new evaluation pixel is read.

Seal the six selected policies, all coefficients and thresholds, parameter
digests, checkpoint-file hashes, input hashes and source hashes only after both
seeds and all three model families finish. No choice is changed after sealing.
The seal must precede acquiring/decoding new held-out AVI payloads and any new
external inference. Public ZIP-directory/roster metadata may be inspected first.

## Prospective held-out captures

The fixed prospective roster is in `HOLDOUT_ROSTER_ROUND2.json`: actions boxing,
handclapping, handwaving, jogging, running and walking; previously unused people
01, 04, 09, 10 and 22; scenarios d1 and d4. This makes 60 captures. These people
do not overlap round 1. The labels describe our experimental partition; no claim
is made that all five belong to one particular publisher classifier test split.

Use the first 24 decoded RGB frames, Pillow BILINEAR 32x32, 17 overlapping four-
context/four-future windows per capture. No source substitution, crop, temporal
interpolation, or outcome-based sample selection is permitted. A missing or
corrupt member is an acquisition failure, not a license to choose another clip.
Retain normal-TLS HTTP range/ETag receipts, CRC, original AVI identity, frame
hashes and decoder versions. Keep all media private, with no audio used or added.

The KTH publisher describes six actions, static-camera 25fps footage at 160x120,
with d1/outdoor and d4/indoor conditions. It permits non-commercial use and asks
for citation to Schuldt, Laptev and Caputo, ICPR 2004:
<https://www.csc.kth.se/cvap/actions/>. This is a new person/capture evaluation
inside a source already revealed in round 1. It is not a new third source.

If this external phase is executed, retain all six uncalibrated models, all six
selected conservative policies, copy-last and clipped constant velocity.
Average seeds within captures before aggregation. Report all category, scenario,
capture and person outcomes. The five people are clusters across both scenarios
and all actions; overlapping windows are not independent trials. No full
source-by-category Cartesian qualification, population guarantee or production
activation follows automatically from positive averages.

## Resource and measurement contract

Prefer a new task-owned HeptaRuntime Colab CPU600 request after current original-
interface readiness. Do not reuse another task's runtime or replay an unknown
request. Retain readiness/allocation/execution failures. If cloud execution is
unavailable, an explicit ROG single-CPU, nice-15, 600-second fallback is allowed.
Record actual backend and per-process limits; never claim aggregate cgroup limits.

Selection baseline neural windows are 6*357=2,142 training and 6*119=714
validation. Actual gated-verification windows are counted separately; inactive
windows do not count as neural forwards. Candidate pixel-score computations on
cached forecasts are reported separately from actual model execution. Retain
per-model raw and gated inference durations, motion-gate overhead, RSS, active
window fractions and model identities. Single sequential timings are diagnostic,
not a controlled latency benchmark. Avoided compute is not proof of avoided
weight-loading cost, because selection already has weights resident.
