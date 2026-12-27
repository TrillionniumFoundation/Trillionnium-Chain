# Router capacity and calibration transfer

**The expanded menu lost 0.591 percentage points on held files.** It improved 7 files, regressed 15 and left the other 128 tied. There were 11 fewer correct rows. Expanding the menu strictly improved calibration in every fold. The better calibration score failed to transfer. Neither search meets the two-panel preliminary test.

These are retrospective public development experiments. The earlier [coverage study](../v10b_expert_coverage/README.md) motivated this one. Historical data and repository source had already been exposed. The [design](DESIGN.md) preceded fitting and the [frozen decisions](LOCK.md) preceded this readback. Exact grouping protects against direct reuse during the five fitted trials. It does not erase the influence of earlier public studies on the choice of method. No blind or independently administered sample, future window, active release or paid work is claimed.

## What a candidate can read

The [existing contract](../../../formal/pon-nakamoto-v1/model_contract.py) uses exactly 257 bounded integer coordinates per snippet. It chooses the first largest of three router dot products and then applies the selected delta to the base. It takes no file identifier, neighboring snippets, label, clock or feedback. Every actual variant here preserves that interface, the three deltas, the parent and all four references within its trial.

For the narrow menu, keep the old router and add one of nine offsets to each of the two specialist logits. The bias coordinate is always eight, so dividing those offsets by eight gives an exact integer weight change. For the expanded menu, add 36 more orientations from the three expert matrices with both signs and six row permutations. This yields 81 and 2,997 entries including repeats. The expanded index is 81 times the orientation number plus the index of the ordered offset pair in [the original plan](DESIGN.md). Every entry satisfies the numeric range. Earlier entries break tied calibration scores. The original router is entry zero. The calibration criterion has no panel input.

All chosen artifacts use the original [evaluator](../../../formal/pon-nakamoto-v1/evaluation_bundle.py) on same-revision trials. Its calibration-selected reference, all three expert removals and exact predictions agree with the independent arithmetic. All checks use the lowest index on ties. No service rule was changed.

## Five strict file holdouts

Split only the archived training rows by the previous sorted, class-stratified file assignment. On round k reserve fold k for evaluation and the next fold for calibration. Use the remaining three for fitting. File paths, row identities, normalized content and feature vectors are disjoint across these inputs within each round. The [fitter](fit_menu.py) reconstructs the seed on the fit rows and fits all experts, routers and the equal-step single anew. Its fold input contains no held rows. Each of the 150 files supplies held predictions once. Every model gets its own original round-one development bundle with the zero parent release. The original data split metadata remain on each row. The explicit experimental partition lists determine each fold.

| Fold | Held files / rows | Original construction | Narrow | Expanded | Equal-step single | Locked reference |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 31 / 216 | 83.489% | 83.489% | 83.177% | 82.059% | 85.629% |
| 1 | 30 / 145 | 83.860% | 83.860% | 85.632% | 86.459% | 88.625% |
| 2 | 30 / 295 | 83.448% | 83.505% | 83.141% | 85.533% | 84.281% |
| 3 | 30 / 228 | 83.091% | 82.272% | 82.272% | 82.369% | 85.063% |
| 4 | 29 / 121 | 84.924% | 84.924% | 81.528% | 85.788% | 85.446% |
| Each file once | 150 / 1005 | 83.752% | 83.600% | 83.161% | 84.417% | 85.810% |

The last row weights files equally across the five held sets. It describes five separately trained decisions. Their training sets overlap. No sixth gate or independent confidence estimate is computed. No primary or marginal is positive in the 15 original fold evaluations. In four of five folds even unrestricted routing with the labels could not yield a positive primary. The remaining fold is number 2. Its original construction would need at least seven files and at least ten changed decisions for a positive primary.

## Where accuracy is lost

For a partition of rows into cells B and expert k, define M(B,k) as the sum of 1/(F n_f) over rows in B that k gets right. Here F is the total number of files and n_f is the size of the row's whole file. A free lookup table on those cells attains exactly the sum over B of max_k M(B,k). Each cell can choose its expert independently. [The table and edit verifier](bounds.py) works in integers with the least common multiple of file sizes.

All ceilings below use labels on the panel in question. The five-fold column averages the separate per-fold optima by file count. They are diagnostics only.

| Retrospective restriction | Five folds | Main A | Main B | Consumer | Transfer |
|---|---:|---:|---:|---:|---:|
| One fixed constituent | 85.648% | 81.238% | 81.826% | 82.160% | 67.237% |
| Any table on three expert votes | 86.671% | 83.683% | 83.082% | 82.610% | 76.092% |
| Best of 81 menu entries | 84.876% | 83.232% | 83.219% | 82.718% | 47.223% |
| Best of 2,997 entries | 88.840% | 89.016% | 85.698% | 84.629% | 77.288% |
| One expert chosen per file | 94.131% | 95.683% | 94.193% | 90.160% | 94.655% |
| Any table on input vectors | 94.221% | 95.683% | 94.193% | 90.212% | 95.320% |
| Independent choice on every row | 94.221% | 95.683% | 94.193% | 90.212% | 95.320% |

The held input vectors are unique within each tested panel. That makes an arbitrary feature table as expressive as memorization there. A three-vote table is cheaper to describe, but would need the predictions of all three experts and labels for choosing table entries. It has no direct representation guarantee in the deployed format. Only three of 150 held files require within-file switches to attain all possible correct rows. Choosing an expert per file from labels is equally unavailable. An actual group policy would require a defined input boundary, ordering, resource accounting and an independent evaluation.

For each fold let R be original accuracy, N and W the hindsight narrow and expanded maxima, C the expanded calibration choice, X the input table maximum and U the row upper bound. Equal file weighting gives the following two identities in percentage points.

* C − R = (N − R) + (W − N) − (W − C) = 1.124 + 3.964 − 5.679 = −0.591, up to rounding.
* U − C = (U − X) + (X − W) + (W − C) = 0 + 5.382 + 5.679, up to rounding.

The 5.382 points compare only this finite menu with an unrestricted table. They are no bound on every linear router. The 5.679 points measure the empirical gap to choosing an expanded option after seeing each held panel. Neither difference is guaranteed recoverable. A high hindsight maximum can coexist with zero positive primary decisions.

## Historical and cross-revision readback

| Panel | Files / rows | Original construction | Narrow | Expanded | Equal-step single | Locked reference | Positive primaries in expanded menu |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 25 / 170 | 82.096% | 80.066% | 76.500% | 83.580% | 72.373% | 0 |
| B | 27 / 184 | 82.590% | 81.678% | 83.367% | 81.790% | 76.357% | 0 |
| Consumer | 27 / 213 | 82.217% | 82.061% | 83.860% | 81.437% | 80.415% | 0 |
| Transfer | 29 / 390 | 40.983% | 42.171% | 38.232% | 22.082% | 47.787% | 18 |

The first three panels reproduce the original candidate and original evaluation bundle exactly before comparing new variants. The [replay](replay_menu.py) counts all positive primary and marginal possibilities via integer file totals across the finite menu. For each expert removal, only the rows routed to that expert change and those revert to the base. The official evaluator cross-checks the three fixed choices. There is no entry with both positive primaries or both primaries and a shared positive marginal on A and B.

The [transfer reader](transfer.py) runs the original corpus generator on public revision 7f00287d4b0a1a6af9bc55d33b002afc1de5556c. From 2,020 rows in 101 files it retains the 390 rows from 29 paths absent from the entire original tree at 9fedf7ecbbe07177069c030592b4e03dcffebb81. No retained task identity, normalized digest or feature vector appears in any archived model or cycle partition. This filter uses 3,649 previous row records with 1,893 distinct content digests and 1,887 distinct input vectors. It cannot exclude related or moved code. There are 20 M00 and 9 M10 files and **no M04**. Earlier public work used the V10b revision. This shift is outside the original bundle. Only the original inference and assessment routines score it with the previously locked comparator. No mixed-source bundle was made.

All three fixed transfer choices regress relative to the reference and have zero primary scores. Their expert-0 removals yield positive marginal scores. The 18 positive expanded entries appear only under retrospective enumeration. They include repeats and have no selection authority. This result gives no evidence for adopting them.

## Minimum changes for a positive primary

For each file record size n, reference hits r, present hits c and hits u if every correct option were chosen. Replacing a correct answer by a wrong one can only hurt the mean and the directional count. An optimum may therefore use only wrong-to-right changes. Every count from c to u is attainable by independently correcting individual rows. For changed-file cost it suffices to keep c or take u because partial changes cost the same full file. Adding a decisive win or removing a loss cannot increase the upper fair-sign tail, by coupling with one extra fair trial.

The dynamic program tracks wins, losses and total cost and retains only the maximum equal-file gain sum at those coordinates. Any lower sum remains dominated under all remaining choices. It applies the original minimum file count, corrected directional condition and millionth score floor. This gives **two separate exact minima** in the unrestricted label-aware problem. They need not come from the same assignment. They are necessary lower bounds for the actual selector. For the original A decision the minima are one file and four rows. For B they are three files and four rows. Consumer remains impossible. None of these minima checks the additional coupled marginal requirements.

[The small-domain test](finite_edits.py) independently checks 29,568 explicit edit subsets over 9,072 cases. Of these, 5,076 cases are impossible and 1,788 require changes. Another 24,576 explicit table assignments verify the cell optimum on two unequal files.

## Work and readback

Five fits and five equal-step singles each consume 16,281,000 optimizer example-steps, with 2,400 additional seed example-steps shared by each paired comparison in total. Restoring main costs 5,427,000 example-steps per arm of that comparison. The expanded calibration grids account for 3,011,985 policy-row choices on the five folds and 962,037 on main. The narrow menu is contained in these counts. Reusing 37 matrix products per row for all bias combinations is an experimental search convenience. Ordinary inference still runs a single router, base and selected delta, each of shape 3 × 257. Candidate sizes range from 13,799 to 13,918 bytes. There are 61,344 model-row predictions in the original bundle evaluator, including repeated calibration. These counts exclude control construction, independent diagnostics, transfer and extra replays. They cannot be converted to hardware performance, useful work TPS, or payment.

Use Python 3.11 or newer, NumPy, Git and the existing ledger dependencies. The recorded stack used Python 3.12.16 and NumPy 2.3.5. Keep the sibling experiments v10b_expert_coverage and v10b_routed_training. Set REPO to the local public checkout with the pinned formal sources and model archive. Full transfer additionally requires local Git objects for the original source tree and the V10b corpus. The scripts disable lazy fetching.

~~~sh
python3 -B test_capacity.py
python3 -B test_capacity.py --repo "$REPO"
python3 -B test_capacity.py --repo "$REPO" --transfer
python3 -B fit_menu.py --repo "$REPO" | cmp - selection.json
python3 -B replay_menu.py --repo "$REPO" --transfer | cmp - readback.json
~~~

The first run checks the stored evidence, exhaustive domains and arithmetic without fitting. The second restores all fits and same-revision evaluator outcomes. The third includes the transfer panel. The final two optional commands repeat training for direct byte comparisons. The first synthetic tie fixture passed a NumPy router where the contract expects a nested list. The fixture was corrected before the successful test rerun. No fitting or scoring logic changed.

[Selection](selection.json) records each locked index, work count, model identity, fitted source summary and comparator. [Readback](readback.json) uses exact numerator and denominator pairs. Per-file records list size, reference hits, row upper hits, per-file upper hits and the three actual hit counts in original, narrow and expanded order. The five decomposition entries are N − R, W − N, W − C, X − W and U − X. Each edit pair gives minimum changed files and rows, with null for impossible. Primary and marginal vectors give wins, losses, mean gain, gate bit and score. The pooled outer vector lists reference, row upper, per-file upper, original, narrow and expanded values.
