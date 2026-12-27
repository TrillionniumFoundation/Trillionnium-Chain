# A calibration-only guard for cumulative single-model inference

**The guard reduced the transfer loss but failed its primary comparison.** The matched single scored 22.082% using only the present input and 18.423% with cumulative class scores. The guard reached 21.638%. Even a choice with perfect hindsight between those two actions per file reaches only 24.155%. A different previously fitted single, using the same stream of available inputs, reached 60.591% by averaging the locked reference. Restricting attention to the matched model leaves most of the shift unresolved.

All values are development diagnostics on previously exposed public data. The [design](DESIGN.md) followed earlier experiments that documented the regression. The [calibration record](LOCK.md) preceded this trial's readback. No new labels were collected or inferred. The unmodified public corpus routine constructs ordinary task records. The scoring view discards the label before selection, prediction or ordering analysis. Correct counts come solely from the archived [single-model file summaries](../v10b_cumulative_single/outcomes.json), [causal comparisons](../v10b_causal_file_routing/readback.json) and [static controls](../v10b_route_capacity/readback.json). A transfer label is never an input to any policy, fit or extreme-value calculation. The class composition analysis uses old training labels and the already reported target totals.

## What the rule can decide

The [fitter](fit_guard.py) restores five previous whole-file holdouts and the original main fit. Each fold already isolates its fitting, calibration and held files, rows, exact content and input vectors. Every policy uses that fit's own calibration files. At file start the 5,400-step matched single and the 120-step pooled control each predict a class on the first input. Twice the matched class plus an agreement bit gives one of six cells. The choice remains fixed for the file. The rule needs one extra pooled prediction at file start, a six-bit decision table, a per-file choice bit and three integer sums where accumulation is enabled. Only the application knows the stream boundary and order. No later input, file name or file length participates.

For a calibration file let d be its cumulative accuracy minus its ordinary accuracy. A cell permits accumulation only when the sum of d exceeds the larger of zero and the largest d in the cell. This is equivalent to a strict gain on the cell and after removing any one of its files, since deleting the largest contribution is the worst case. Empty cells decline. This criterion concerns sensitivity within calibration. It cannot guarantee a gain on another population. Positive-total drops the deletion condition. Agreement-only enables every matching first prediction. Neither comparison replaces the predeclared primary rule.

| Source | Files | Raw | Always accumulate | Guard | Positive-total | Agreement-only | Guard enabled |
|---|---:|---:|---:|---:|---:|---:|---:|
| Outer 0 | 31 | 82.059% | 86.682% | 82.059% | 85.249% | 86.682% | 0 |
| Outer 1 | 30 | 86.459% | 89.967% | 86.459% | 88.615% | 88.755% | 0 |
| Outer 2 | 30 | 85.533% | 89.365% | 88.009% | 89.005% | 89.005% | 25 |
| Outer 3 | 30 | 82.369% | 90.963% | 85.292% | 90.963% | 90.963% | 3 |
| Outer 4 | 29 | 85.789% | 90.222% | 86.823% | 87.923% | 90.222% | 1 |
| Each held file once | 150 | 84.417% | 89.416% | 85.697% | 88.333% | 89.102% | 29 |
| Main A | 25 | 83.580% | 88.000% | 86.578% | 87.840% | 87.738% | 18 |
| Main B | 27 | 81.790% | 87.357% | 84.171% | 86.668% | 87.048% | 22 |
| Consumer | 27 | 81.437% | 82.996% | 84.244% | 82.427% | 83.282% | 19 |
| Transfer | 29 | 22.082% | 18.423% | 21.638% | 20.743% | 19.862% | 6 |

Every file contributes equally, including all declines and singletons. The five fitted populations overlap. The combined row describes held predictions once per file. The comparison does not create a pooled acceptance test or a new evaluation bundle. The previous E3 decisions stand.

On the 150 held files the guard avoided all six losses but also declined 23 opportunities. Five files improved and none regressed relative to raw. On transfer it enabled accumulation in the six files where both models first predicted M10. One file improved and two regressed. The 23 declined files included 11 avoided losses and four forgone gains. Avoided losses account for 5.000 points and missed gains for 1.786. The net gain over always accumulating is 3.215 points. The guard is still 0.444 points below raw.

The 64 policies that choose one action in each first-input cell have a retrospective maximum equal to raw accuracy plus the positive parts of the six cell gain contributions. The cells are disjoint. Their optimal choices are independent. This gives 22.263% on transfer. Only the cell with two first predictions of M00 has positive net transfer gain. There is no authority to select it after seeing the results. Even the unrestricted file maximum is below the 47.787% static reference and 60.591% cumulative reference. The latter comparison uses the same context and a different model. Its availability in the historical trials does not justify retroactively choosing it for future files.

## Class composition and missing support

The matched single's held scores by historical class and reweighted scenarios follow. Each class-conditional row uses the appropriate old training-file label and a prediction from a fit that excluded that file. The scenarios assume class-conditional means are stable across the whole change in fit, data and revision.

| Population or scenario | Raw | Cumulative | Gain in points |
|---|---:|---:|---:|
| Old M00, 14 files | 45.937% | 55.649% | +9.713 |
| Old M04, 11 files | 69.818% | 89.511% | +19.692 |
| Old M10, 125 files | 90.011% | 93.190% | +3.179 |
| Old mixture | 84.417% | 89.416% | +5.000 |
| Remove M04, preserve remaining proportions | 85.572% | 89.409% | +3.837 |
| Reweight M00 and M10 to 20 and 9 | 59.615% | 67.300% | +7.685 |
| Observed transfer | 22.082% | 18.423% | −3.659 |

Changing the mixture alone cannot reproduce the observed reversal under this assumption. The difference in gain from the class-reweighted scenario is −11.344 points. This residual includes any within-class changes, changed paths, feature or model fit effects and finite-sample differences. There is no unique causal attribution.

The missing class also yields an exact accounting identity. Every M04 prediction is wrong on transfer. M04's equal-file prediction share falls from 40.970% to 37.043% under accumulation. Errors among predictions of the other two classes rise from 36.948% to 44.534% of total file mass. Thus the regression coexists with a **decrease** in errors attributable to predicting the absent class.

### Joint class and length bounds

| Files by length | 1 | 2–4 | 5–8 | 9–16 | 17+ |
|---|---:|---:|---:|---:|---:|
| Historical M00 | 4 | 5 | 2 | 1 | 2 |
| Historical M04 | 1 | 1 | 0 | 4 | 5 |
| Historical M10 | 71 | 31 | 9 | 6 | 8 |
| Transfer total | 2 | 5 | 2 | 12 | 8 |

The historical score conditional on both length bucket and class is a second, stronger scenario assumption. Only the aggregate margins are available to the analysis. The target has 20 M00 and nine M10 files with 267 and 123 rows respectively. The [dynamic program](limits.py) keeps a count and separate extreme additive sums at each pair of processed M10 file and row totals. A file of length n either leaves these indices unchanged or adds one and n. Two prefixes at the same indices have identical possible continuations, so their coordinate extrema suffice. No assignment or individual class is recovered.

There are 150,633 feasible allocations under those margins. Using the historic cell means gives raw accuracy between 43.829% and 48.775%, cumulative between 68.339% and 84.179%, and gain between 19.565 and 39.475 points. These are separate extrema under the assumption, never confidence intervals. All target-relevant cells have old observations. One relevant M00 cell has only **one** old file for a length bucket containing 12 target files. The discrepancy with actual results illustrates why even a more detailed reweighting can be unreliable.

## Within-file effects and ordering

For files of at least two rows, draw one file uniformly and two distinct rows uniformly without replacement. If e of n predictions are wrong, the chance of two errors in that file is e(e − 1)/(n(n − 1)). For comparison draw two distinct files uniformly and one row from each. This uses the product of the two error fractions. Repeating the calculation for each predicted class and adding gives prediction agreement. These are exact retrospective frequencies, with no assumption of statistical independence.

| Source and method | Two errors, same file | Two errors, different files | Same prediction, same file | Same prediction, different files |
|---|---:|---:|---:|---:|
| Held raw | 7.764% | 4.230% | 72.371% | 54.272% |
| Held cumulative | 4.826% | 1.058% | 88.366% | 57.342% |
| Transfer raw | 61.419% | 57.994% | 49.289% | 37.614% |
| Transfer cumulative | 70.418% | 64.046% | 71.339% | 41.212% |

On transfer, 18 multi-row files started with an incorrect answer. Of the subsequent 237 rows, correct decisions fell from 56 to 38. Those files account for −3.049 points of the total change. On the nine multi-row files that started correctly, later correct answers fell from 42 to 36 of 124, contributing −0.609 points. The first answer's actual correctness is never available to the policy. Errors frequently co-occur, and the data cannot separate order dependence from the common underlying task.

Reverse-order cumulative predictions differ from forward predictions on 27.945% of equal-file mass on transfer and 7.374% on the held population. A file has a constant class. For a hypothetical class c, reversing changes its hit fraction by the change in the frequency of predicting c. The same margin-only dynamic program bounds the reverse-minus-forward gain on transfer between −17.897 and +5.933 points. Its sign is unidentified. Future inputs never enter the live decision. This range uses class margins and prediction histograms only. It does not infer labels from file correctness.

## Reproduction

Keep the previous cumulative-single, causal-file-routing, route-capacity, expert-coverage and routed-training studies as sibling directories. Use a public checkout with the pinned formal sources and Git archive objects for 9fedf7ecbbe07177069c030592b4e03dcffebb81 and 7f00287d4b0a1a6af9bc55d33b002afc1de5556c. Set REPO to that checkout. Python 3.11 or newer, NumPy and the ledger's existing dependencies are required.

~~~sh
python3 -B test_guard.py
python3 -B test_guard.py --repo "$REPO"
python3 -B support.py --repo "$REPO"
python3 -B fit_guard.py --repo "$REPO" | cmp - calibration.json
python3 -B replay_guard.py --repo "$REPO" | cmp - evidence.json
~~~

The full test regenerates every fit before the scoring readback. [The replay](replay_guard.py) checks all 1,962 unlabeled inputs and exact model bytes against the previous service digest. The initial readback stopped on this check because the input sequence was in file-name order. The corrected reader preserves original archive order for this digest and sorted file order for joining archived hit counts. The calibration, rule and prior records stayed fixed.

[Calibration](calibration.json) lists exact per-cell file gains. [Evidence](evidence.json) uses rational pairs. Policies are in robust, positive-total and agreement order. The two conditioned rows group incorrect and correct first responses among multi-row files. They give files, later rows, later raw and cumulative hits and contribution to total gain. The bound rows give raw accuracy, cumulative accuracy, their difference and reverse-order change. [Tests](test_guard.py) independently enumerate small deletion, cell and allocation problems. No model or service release is generated.
