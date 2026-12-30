# Frozen HCSN head editing and external-source evaluation, round 1

This experiment reuses the two actually trained DAVIS video V2 HCSN checkpoints,
seed 2993 at step 400 and seed 2995 at step 200. It does not train or revive an
external language model. It does not alter the original experiment or deploy an
edited checkpoint.

## Training and selection

Use only the original DAVIS V2 train (21 captures) and validation (7 captures)
arrays to create and select candidates. The frozen backbone and first head
layer remain byte identical. The final affine head has 32 features plus bias
and 48 outputs. In no-grad mode, obtain fixed designs from the original model's
four-step autoregressive training rollout. For each output coordinate, transform
the desired residual relative to that rollout's current last image with
`atanh(clip((target - last) / 0.1, -0.95, 0.95))`.

Let X include a constant column and W0 be the original last-layer coefficients.
For each lambda in [0.0001, 0.01, 1, 100], solve

`Delta = (X'X/n + lambda I)^(-1) (X'T/n - (X'X/n) W0)`.

All 33 coordinates including bias receive the same ridge penalty. This is an
exact minimizer of the stated fixed-design quadratic surrogate in real
arithmetic; it does not minimize the nonlinear closed-loop pixel loss. Use F64
normal equations, record residual and conditioning, round the edited head back
to its original F32 dtype, and evaluate the actual full four-step autoregressive
model. Alpha is one of [0.25, 0.5, 1]. The unchanged original is candidate 0.
Select minimum mean validation capture MSE, with exact ties resolved by lower
candidate index. No gradient or optimizer step occurs.

Create both seeds' selected candidates and freeze their tensor hashes before
loading any external-source evaluation pixels. All failed or rejected
candidates and all validation capture scores are retained. The two seeds are
replications, not independent environmental samples. Existing disclosed DAVIS
test results are historical development evidence; any new forward there is
explicitly a diagnostic, not a new blind test.

## New external evaluation source

KTH official action data: https://www.csc.kth.se/cvap/actions/ . Official site
states non-commercial use. Fixed action categories: boxing, handclapping,
handwaving, jogging, running, walking. Fixed subjects: 02, 03, 05, 06, 07, 08;
fixed scenario d1. These subjects occur in the publisher's original test list.
Use exactly the first 24 decoded frames of each selected capture, converted to
RGB then resized with Pillow BILINEAR to 32 x 32. Every complete capture gives
17 windows of four context and four future frames. No crop, mask, interpolation,
label-based window selection, or new fit uses KTH. Clips shorter than 24 frames
or any missing/corrupt source are reported as acquisition failure, never
replaced with a convenient clip. This fixes 36 captures in six categories.

Before fetching pixels, retain the official sequence metadata and ZIP central
directories, select the exact entries, and bind each to compressed extent, CRC,
size and archive identity. Download only these entries with normal TLS and
bounded byte/time budgets. Preserve failed retrievals. The footage is research
action capture; no audio is used, rendered, or added.

Primary paired comparisons are selected head versus its original checkpoint,
and each of those versus copying the last frame. Also report the two originally
trained MLP checkpoints as a strong prior comparator if retained exact weights
are available. Freeze all models before KTH inference. Report mean MSE and
per-horizon MSE by original source capture, subject and category. Average seeds
within each capture before any environmental aggregation. Treat the person as a
cluster across actions; overlapping windows and seeds are not independent
trials. No significance or stable-usefulness qualification follows just from
positive pooled means or six small groups. Retain every category including
regressions. This tests visual prediction transfer, not action recognition or
general agent-task benefit.

## Cost and provenance

Prefer a newly allocated, task-owned HeptaRuntime Colab CPU600 job. Use one CPU
thread and the installed private input resource contract; do not raise limits
or occupy another task's runtime. Record actual source hashes, input manifest,
weights before/after, forward-window counts, extraction/solve/selection/test
times, RSS and provider receipts. All original data/checkpoints stay read-only.
The result does not activate a model, send an effect, make a payment, or change
Chain/Hepta production or cryptographic qualification.
