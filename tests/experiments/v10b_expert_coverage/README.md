# File coverage for complementary experts

This development trial increased the number of source files where a specialist could correct a mistake by a fixed reference. The actual router improved fewer files. **All six primary scores are zero.** No settlement, release, independent acceptance, ordinary Hepta work or public reward follows.

The [design](DESIGN.md) fixes the comparison and its budget. The [decision record](LOCK.md) precedes this trial's evaluation readback. The archive is public and was inspected earlier. The method itself responds to earlier outcomes. None of the historical panels is a fresh blind test. No intervals or sampling probabilities are inferred.

## What changed

Reuse the [previous study](../v10b_routed_training/README.md), the original [optimizer](../../../formal/pon-nakamoto-v1/experiments/model_loop.py), integer representation, quantization, source files, parent and full [evaluation bundle](../../../formal/pon-nakamoto-v1/evaluation_bundle.py). Fit eight classifiers. Fix the main anchor to the exact previous calibration-selected single, including its integer matrix. Score the 21 remaining pairs by their coverage of files with anchor errors, using only out-of-fold training predictions and calibration. Full training uses the recorded initial base. Each of the five complementary fits starts from zero and excludes every row of the held file. The eight classifiers cost 40 units including the folds. Five trained routers cost another five. Six additional router families reuse the three selected matrices with either sign and rank their six row permutations on calibration. The router finally chosen for main uses the negative of expert 2 with row order 2, 0, 1. It reads only the 257 input coordinates.

One unit means 120 full-batch steps. The four searches together cost 11,377,800 training example-steps. A separate 5,400-step pooled single for each trial costs 11,377,800 more. This comparison equalizes optimizer example-steps only. It excludes router selection, repeated predictions, model construction, control fitting logic and evaluation. The original evaluator alone accounts for 12,184 model-row predictions across the six scored contexts. No wall time, energy, service throughput or fair price was measured.

| Trial | Train / calibration rows | Experts | Covered error files in training folds | Covered error files on calibration | Calibration macro | Research recommendation |
|---|---:|---|---:|---:|---:|---|
| Main | 1005 / 321 | 0, 2, 4 | 35/37 | 7/8 | 84.453% | Yes |
| Cycle 1 | 332 / 135 | 0, 2, 4 | 8/8 | 2/3 | 92.172% | Yes |
| Cycle 2 | 391 / 76 | 0, 4, 7 | 9/11 | 3/4 | 86.772% | No |
| Cycle 3 | 379 / 148 | 0, 2, 4 | 5/8 | 6/6 | 80.046% | No |

The recommendation requires a strict calibration gain over every original control, every uniform expert and the equal-step single, with at least two routes used. All trials stay in the readback. The three cycle splits share no files with each other, but each overlaps main by 82 files as recorded in the previous study. They cannot be added to main as independent evidence.

## Coverage and realized decisions

The comparison below uses the previous study's second candidate and the new model against **the same main anchor**. Coverage counts files containing at least one anchor error that some member can fix. Rows corrected and regressed are actual transitions. Missed choices count all rows for which some expert was right and the router was wrong. This includes regressions.

| Main panel | Files with anchor errors | Covered files before → now | Correctable rows before → now | Corrected / regressed | Missed choices | Net file wins / losses before → now |
|---|---:|---:|---:|---:|---:|---|
| A | 9 | 5 → 9 | 79 → 52 | 25 / 3 | 30 | 4 / 1 → 6 / 1 |
| B | 10 | 7 → 10 | 41 → 49 | 15 / 3 | 37 | 5 / 2 → 6 / 3 |
| Consumer | 7 | 6 → 6 | 75 → 47 | 13 / 2 | 36 | 6 / 1 → 5 / 1 |

More covered files can coexist with fewer covered rows. The anchor is available on all three routes as one of the choices. A and B now reach the file coverage of the entire eight-member bank. On consumer any pair with this anchor covers at most six files, although the full bank covers seven.

Each source file has equal mass. The last four accuracy comparisons below give percentage-point gains. E3 selects its strongest of four controls on calibration and holds it fixed. The best of three constituents and best of eight classifiers are retrospective panel maxima. Earlier candidate accuracy is the previous second candidate. The equal-step single uses the same original pooled training path as the earlier study.

| Panel | Rows / files | Earlier | New | E3 | Best of 3 | Best of 8 | Equal-step single | E3 wins / losses |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Main A | 170 / 25 | 76.787% | 82.096% | +9.723 | +0.858 | +0.858 | −1.485 | 6 / 1 |
| Main B | 184 / 27 | 82.105% | 82.590% | +6.233 | +0.764 | −0.646 | +0.800 | 6 / 3 |
| Main consumer | 213 / 27 | 82.178% | 82.217% | +1.802 | +0.058 | +0.058 | +0.781 | 5 / 1 |
| Cycle 1 | 114 / 21 | 80.214% | 89.005% | +0.471 | +0.471 | −1.600 | +1.473 | 2 / 2 |
| Cycle 2 | 56 / 21 | 93.838% | 96.429% | −3.571 | −1.190 | −1.190 | +0.840 | 0 / 2 |
| Cycle 3 | 125 / 21 | 75.449% | 79.699% | +10.112 | −1.253 | −1.253 | +6.261 | 6 / 1 |

All three main panels show a small advantage over the best fixed constituent with all routes occupied. The model trails the equal-step single on A. Neither of the two fixed-expert columns includes every historically tried model. The original control on each main panel is the anchor. The three cycles respectively select a different best single, mean merge and pooled. These controls remain unchanged for each comparison even where the new anchor differs.

The [directional test](../../../formal/pon-nakamoto-v1/evaluation.py) requires at least 20 files, positive mean gain, more wins than losses and a corrected upper binomial tail at most 1/80. Six wins and one loss require 80 × 8 ≤ 128, which fails. Only the three cycle expert-0 removal comparisons yield positive marginal scores of 579916, 747665 and 610808. They give no shared A/B evidence. The main candidate fails the [preliminary filter](../../../formal/pon-nakamoto-v1/experiments/settle_model.py) before any payment or release.

## Exact retrospective bound

For each file f with n rows, let r be correct reference rows, c correct routed rows and u rows where any of the chosen experts is correct. Each choice makes at most one prediction per row, so c ≤ u. With unrestricted knowledge of each label a row-wise selector can attain u simultaneously on every file. The best possible file gain is (u − r)/n. Counting signs gives simultaneous upper wins and lower losses. Taking the unweighted mean of these gains bounds macro gain. Adding a win or removing a loss cannot increase the directional tail probability, by coupling the shorter binomial experiment with the extra fair trial. This ceiling also bounds the score under the fixed reference. An external reference can have u < r even on a file containing a correctable row. Keep such forced losses.

For main A and B the label-informed relaxation gives 9/0 and 10/0 and could meet the primary directional count alone. Consumer reaches only 6/0. The relaxation ignores shared decisions, available features and expert-removal obligations. It never enters the evaluator. [Independent enumeration](finite_support.py) checks 110,592 assignments on two unequal files with three experts and all reference patterns. Of 2,744 cases where the reference vector differs from every expert, 511 force at least one file loss.

## Reproduce

Use a complete local checkout of V10b at 7f00287d4b0a1a6af9bc55d33b002afc1de5556c or an equivalent main checkout with matching source pins and archived Git trees. Keep the sibling v10b_routed_training directory. The original public sources are under formal/pon-nakamoto-v1 and the historical model and cycles trees under evidence/pon-native-node-v1/model-current. The [source reader](../v10b_routed_training/source_rows.py) checks the pins and reads local Git objects only. Use Python 3.11 or newer, NumPy and the original ledger's cryptography dependency. The recorded environment used Python 3.12.16 and NumPy 2.3.5. From this directory run the following commands, with REPO set to the checkout root.

~~~sh
python3 -B test_coverage.py
python3 -B test_coverage.py --repo "$REPO"
python3 -B coverage_fit.py --repo "$REPO" | cmp - fit.json
python3 -B coverage_fit.py --repo "$REPO" --model model | cmp - research-model.json
python3 -B replay_coverage.py --repo "$REPO" | cmp - coverage.json
~~~

The first command skips fresh fitting and original evaluation. The second restores all four fits and replays every panel with original controls, ablations and exact integer predictions. The remaining commands are optional byte comparisons and repeat the training cost. [The canonical research artifact](research-model.json) contains 13,889 bytes and has artifact ID 490a5b5908251adf1c1dd3ed98295958952593fd03a40b3f6dc69388ddde7290. Floating-point fitting outside the acceptance rule can vary across stacks. A changed decision record stops replay before evaluation.

[The fit record](fit.json) gives each pair's covered files, rows, recoverable macro mass and covered error-file fraction. [The outcomes](coverage.json) store exact rational pairs. Each score vector gives wins, losses, mean gain, directional gate and integer score. Per-file rows in sorted source order record size, reference correct, any expert correct, routed correct, correctable reference errors, actual corrections and regressions. The controls field equals the string anchor when predictions coincide. No model in this directory has independent authorization.
