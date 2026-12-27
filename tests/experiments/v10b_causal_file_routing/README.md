# Does earlier context help select an expert?

**The primary rule lost 0.386 percentage points on held files.** Routing from earlier original router scores changed 137 decisions and produced 10 corrections and 21 regressions. A secondary calibrated teacher changed 210 decisions and produced 51 corrections and four regressions. It improved nine files and tied 141. Its accuracy remained below the locked reference. A matched single model with its own running output scores did better than both on these files and much worse on the cross-revision panel.

This is an application-level streaming experiment. The existing [artifact interface](../../../formal/pon-nakamoto-v1/model_contract.py) takes individual snippets. It carries no document state. Only the unchanged stateless candidate was submitted to the [original evaluator](../../../formal/pon-nakamoto-v1/evaluation_bundle.py). No stream is authorized, signed, deployed or paid. There is no independently administered sample or time window here.

## Procedure

The [design](DESIGN.md) follows the already exposed [capacity study](../v10b_route_capacity/README.md). Its five outer trials each reserve one file fold for scoring and one for calibration, rebuilding the seed and all classifiers on the other three. No scored file, task identity, normalized content or feature vector enters that trial's fit. All methods and trial-level choices respond to earlier public evidence. [The action lock](LOCK.md) preceded this trial's evaluation readback.

Use one [stream](stream.py) for each file. At row t let x be its current 257-vector. The ordinary route is the first maximizer of R x. The prior-router rule chooses the unique largest component of the sum of **earlier** R x vectors. When its maximum is tied, including at file start, use the ordinary route. Predict using the chosen delta and base applied only to the current x. Then include this input in future state. There is no access to labels, source paths, eventual file size or another file's history.

The prior teacher accumulates the three logits of the original 120-step pooled control instead. A unique largest previous component selects a cell. Each cell has a locked action, either the ordinary router or a constant expert index. On calibration, the [fitter](fit_stream.py) counts correct predictions for each action in the cell with weight 1/(F n) per row, for F files and n rows in its complete file. Cells are independent because prior teacher scores do not depend on chosen experts. The sum of three maxima plus the fixed tied rows is optimal on calibration. The tests independently check all 64 action assignments per trial. No optimization step reads the scoring labels.

Output averaging is a separate use of the same available history. Compute the original per-row class logits and emit the largest cumulative component **including** the present input. This rule can choose a class no expert currently predicts. Compare it with the 5,400-step matched single, pooled control and locked reference, each using its own class history. For the two actual expert selectors, all first answers remain unchanged. For each averaged model the first answer is its own ordinary output.

## Held predictions

Each of the 150 files appears once among the 1,005 held rows. Scores weight files equally. The combined row is a descriptive comparison of held decisions. The five training populations overlap. No pooled gate or sampling probability is calculated.

| Held fold | Files / rows | Ordinary | Prior router | Prior teacher | Average candidate | Average matched single |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 31 / 216 | 83.489% | 82.183% | 85.639% | 86.168% | 86.682% |
| 1 | 30 / 145 | 83.860% | 83.509% | 83.860% | 83.333% | 89.967% |
| 2 | 30 / 295 | 83.448% | 84.003% | 84.281% | 83.676% | 89.365% |
| 3 | 30 / 228 | 83.091% | 83.099% | 85.614% | 84.333% | 90.963% |
| 4 | 29 / 121 | 84.924% | 84.100% | 86.525% | 85.013% | 90.222% |
| Each file once | 150 / 1005 | 83.752% | 83.366% | 85.178% | 84.513% | 89.416% |

The original locked reference scored 85.810%. The averaged pooled and averaged locked reference scored 88.754% and 87.810%. The matched single rose from 84.417% to 89.416% by averaging, improving 28 files and regressing six relative to itself. It beats the teacher by 4.238 points on average while losing to it on 13 files and beating it on 24.

| Rule | Corrected / regressed rows against ordinary | Files improved / regressed against ordinary | Net correct rows |
|---|---:|---:|---:|
| Prior router | 10 / 21 | 4 / 7 | −11 |
| Prior teacher | 51 / 4 | 9 / 0 | +47 |
| Average ordinary candidate | 65 / 26 | 16 / 7 | +39 |
| Average matched single | 249 / 26 | 28 / 12 | +223 |
| Whole-file router total, future inputs visible | 27 / 11 | 6 / 5 | +16 |

Seventy-six files are singletons. Both causal selectors retain the ordinary 92.105% on that subset. On the remaining 74 files the ordinary, prior-router and teacher accuracies are 75.174%, 74.391% and 78.063%. A single expert chosen from the entire file's router sum, including future inputs, scores 83.827% over all 150 files. It is a comparison only.

## A limit imposed by the first answer

For each file keep the ordinary first prediction. On every later row count a hit whenever at least one expert would be right. A selector limited to those experts cannot exceed that file count. Giving it every label would attain the count. The resulting upper bound ignores available features and the requirement to share one selection rule. An increase in individual file hits cannot reduce mean gain, lose a winning file or add a losing file. The upper fair-sign tail cannot increase when a win is added or a loss removed, by coupling to one more fair trial.

On held files this first-answer constraint reduces the label-aware maximum from 94.221% to 89.828%. On fold 2 it changes seven wins and no losses against the locked reference into six wins and no losses. The corrected test requires 80 ≤ 2⁷ and fails at 2⁶. All five folds now have **zero upper primary scores** under that constraint. The conclusion concerns selecting one of the three current experts, with that first response and comparator. It does not apply to a different first response or to averaging class outputs.

## Historical and transfer panels

| Panel | Ordinary | Prior router | Prior teacher | Teacher files improved / regressed against ordinary | Average matched single | Average locked reference |
|---|---:|---:|---:|---:|---:|---:|
| Main A | 82.096% | 80.066% | 83.647% | 2 / 2 | 88.000% | 75.273% |
| Main B | 82.590% | 81.568% | 84.985% | 3 / 2 | 87.357% | 82.172% |
| Consumer | 82.217% | 81.534% | 78.727% | 2 / 3 | 82.996% | 78.839% |
| Transfer | 40.983% | 42.117% | 48.612% | 13 / 6 | 18.423% | 60.591% |

The teacher improves main B by only one net correct row against ordinary, with nine corrections and eight regressions. Compared with the calibration-locked reference it produces seven winning files and no losses. Applying only the primary arithmetic gives 86,286 on B and zero on A. This number is a diagnostic. The properly submitted original candidate still has zero primary scores and no A/B admission. The teacher is outside the stateless artifact format. Its calibration success also coexists with a loss of 3.491 points on consumer, including one file losing three quarters of its accuracy.

Transfer reuses 390 snippets from 29 V10b paths absent in the earlier source tree. None share task ID, content digest or input vector with the original archives. Twenty files are M00 and nine are M10. M04 is absent and related code is possible. The public revision was previously inspected. Separate comparisons on this shift include 13 file improvements and six regressions for the teacher, but it loses 11.979 points to averaging the locked single. There is no mixed-revision bundle.

## State, replay and cost

The caller must establish the file boundary, order, reset point, routing version and exactly which inputs have already contributed. Actual concurrent delivery, retries, replacement models and crash recovery are outside this test. A prospective service would need to persist an ordered offset with model identity and state, or reconstruct the exact prefix before resuming. The input order in this trial is archived order. File membership can be informative and is extra application context.

Under the original input and coefficient bounds and a 32,768-row experimental limit per stream, even a summed base-plus-delta logit is bounded in absolute value by 32,768 × 2 × 257 × 8 × 32,767 = 4,415,091,638,272. The maximum observed was 1,303,255. Three signed 64-bit accumulators therefore suffice for any one rule. At 4,096 simultaneous files that is 98,304 bytes for the sums alone. Python objects, identities, offsets and retention overhead are excluded. The combined harness stores separate states to compare multiple rules.

The ordinary and prior-router paths each need three 3 × 257 projections per row, for router, base and chosen delta. The teacher uses a fourth for the pooled scores. A static single with its effective matrix materialized requires one projection and three running sums. These are logical arithmetic counts. No wall time, host memory, energy or transaction rate follows.

For all nine scoring contexts including transfer there are 1,962 rows across 258 file instances. The [replay](replay_stream.py) uses the following separate checks.

* The eight same-revision ordinary evaluations account for 20,448 model-row predictions in the unmodified evaluator, including its calibration checks. Bundle construction and fitting are additional.
* Ordinary, locked, matched single and three constant-slot checks add 11,772 calls counted in model rows. Each uses original integer inference.
* Archive and round-robin executions together process 3,924 stream events. The joint comparison shares projections and computes eight matrices per event, or 31,392 matrix-vector products. All emitted labels and routing decisions coincide across the two schedules.
* A separate check reconstructs prefix decisions from cumulative **input vectors** and independently computes every class prediction. Its 11 matrix projections per row and one whole-file comparison per file total 21,840. This includes the maximum-score check. Across two real stream orders all ties after the first row numbered zero. [Small exhaustive tests](finite_interleave.py) cover tied maxima and 6,144 events across 1,536 file interleavings.

Training reuses the previous fixed example-step budgets. Restoring the earlier fit still incurs that search and single-model cost. Teacher action fitting additionally computes one pooled, one router and three expert projections per calibration row on 1,326 rows. No public-work credit is inferred.

## Reproduce

Use the same offline Python and Git environment as the sibling v10b_route_capacity, v10b_expert_coverage and v10b_routed_training directories. Set REPO to the local public checkout with the pinned source and archive trees. Full transfer needs the original and V10b Git objects. The public revision is 7f00287d4b0a1a6af9bc55d33b002afc1de5556c.

~~~sh
python3 -B test_stream.py
python3 -B test_stream.py --repo "$REPO"
python3 -B test_stream.py --repo "$REPO" --transfer
python3 -B fit_stream.py --repo "$REPO" | cmp - decisions.json
python3 -B replay_stream.py --repo "$REPO" --transfer | cmp - readback.json
~~~

The first command skips retraining. The second restores all same-revision trials. The third includes transfer. The remaining byte comparisons each repeat training. [Decisions](decisions.json) record calibration weights and the three chosen actions. [Readback](readback.json) gives per-file counts in sorted file order. The first four fields are size, locked-reference hits, free upper hits and first-answer constrained upper hits. The remaining fields are ordered as in labels. Accuracy omits file size. The diagnostic gates omit both size and reference. Comparisons and edits use the ordinary candidate as baseline. All ratios are exact rational pairs.
