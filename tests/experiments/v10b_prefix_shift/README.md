# A label-free decision from the first twenty file openings

**Every possible twenty-file pilot on this transfer panel rejects the matched model's cumulative mode.** Static matched accuracy therefore stays at 22.082% instead of falling to 18.423%. The guard avoids the loss and does not improve on raw inference. The previously chosen static reference scored 47.787% and the same reference with cumulative class scores reached 60.591%. A gate between two weak actions cannot remove the larger model-transfer gap.

The [design](DESIGN.md) follows the public [per-file experiment](../v10b_transfer_guard/README.md). All aggregate outcomes and the change in first-vector predictions were known before this follow-up. Only source fitting and calibration determine the numerical thresholds. The study does not constitute a blind test or a confidence guarantee. No label is collected, inferred or used for a transfer decision. Static and streaming accuracies use earlier archived file hit counts. No original E3 decision changes.

## Operational rule

At the first input of each distinct file compute the top class of the 5,400-step matched single and the 120-step pooled model. Twice the first class plus an agreement bit gives one of six cells. Fit the six frequencies q from the calibration file openings. Divide the fitting files into five source subgroups using the earlier deterministic stratification. The rejection threshold is the maximum total variation distance from a fitting subgroup to q. This is variation among in-sample predictions of fitted models. It is no guarantee of exchangeability.

Count the first twenty distinct file openings of a new application cohort. Use accumulation only if their total variation distance from q is at most the [fixed threshold](LOCK.md). Total variation is half the sum of absolute differences in proportions. Equality enables the candidate.

* **Online** serves the first twenty files entirely with the fallback. The decision then applies only to new file openings. Prior decisions and each file's state stay fixed.
* **Buffered** postpones responses until twenty openings, then uses the decision on the full group. This requires a caller able to advance while earlier replies are pending.
* **Whole panel** uses all first inputs as a retrospective comparator. It may need a closed cohort and gives no guarantee at twenty files. In these particular archives it made the same decision as buffered in all nine contexts.

In the primary comparison the fallback is the same matched single with no history. If a cohort ends before twenty files the service keeps that fallback. A real application has to define distinct streams, boundaries, reset and version policy. None of these is a new inference feature of the original per-snippet contract.

## A finite certificate independent of file order

The main threshold is 141/806, approximately 0.17494. On main calibration the two models both predict M10 on the first input of 19 of 26 files. Only six of the 29 transfer files have the same property. No subset of twenty distinct transfer files can have more than six such openings. Total variation bounds the discrepancy on any one cell. Therefore every pilot satisfies

\[
D_{\rm TV} \geq 19/26 - 6/20 = 28/65 > 141/806.
\]

The conclusion uses only model predictions and group counts. [Exact enumeration](pilot_order.py) independently finds zero enabled subsets out of 10,015,005. This proof applies to this fixed population. A different model or input population could produce a different decision.

The actual first twenty transfer openings yield distance 0.53077. The first **nine** already force rejection regardless of the remaining eleven openings. The minimum possible completed distance then is 12/65 and the maximum 191/260. The supplemental calculation considers every nonnegative completion of the six cell counts to twenty. A dynamic program visits one cell at a time, retaining the minimum and maximum sum of absolute integer discrepancies for every remaining count. It makes no use of the eventual transfer histogram. This timing diagnostic preserves the decision and the recorded primary policy.

## Accuracy, delay and control comparisons

Every scored file contributes equally, including the pilot. A held file is scored by a fit excluding it. The five training populations overlap and supply no independent repeated evidence. No combined acceptance test is run.

| Cohort | Decision | Always raw | Always accumulate | Online | Buffered | Earlier requests pending at opening 20 |
|---|---|---:|---:|---:|---:|---:|
| Outer 0 | Decline | 82.059% | 86.682% | 82.059% | 82.059% | 135 |
| Outer 1 | Enable | 86.459% | 89.967% | 87.671% | 89.967% | 120 |
| Outer 2 | Enable | 85.533% | 89.365% | 88.845% | 89.365% | 114 |
| Outer 3 | Enable | 82.369% | 90.963% | 83.571% | 90.963% | 122 |
| Outer 4 | Enable | 85.789% | 90.222% | 86.621% | 90.222% | 78 |
| Each held file once | Four of five enable | 84.417% | 89.416% | 85.723% | 88.461% | Separate cohorts |
| Main A | Enable | 83.580% | 88.000% | 85.035% | 88.000% | 154 |
| Main B | Enable | 81.790% | 87.357% | 81.790% | 87.357% | 131 |
| Consumer | Enable | 81.436% | 82.996% | 81.864% | 82.996% | 179 |
| Transfer | Decline | 22.082% | 18.423% | 22.082% | 22.082% | 252 |

Outer 0 shows the cost of a false decline. All 31 files keep raw prediction despite a 4.624-point advantage for the cumulative policy on that fold. Across the five folds only 39 of 150 files start after an enabling decision. Earlier assignments cannot be changed without a different service contract.

The pilot can be observed with two model predictions at each file opening and six counters. A matched raw prediction already supplies one of the required labels. The additional information is the other model's prediction. A simple buffered implementation retains 257 input bytes per pending request, excluding metadata. At the twentieth transfer opening, 252 prior requests would occupy 64,764 input bytes. Releasing on a forced decision after the ninth opening instead would require 133 earlier requests and 34,181 bytes. With arrivals one unit apart, pending delay sums to 31,878 versus 8,911 arrival intervals. These are logical costs derived from the archive order. They do not measure network delay. The primary online service requires no such buffering.

Two prespecified alternatives use the historical reference as fallback. The locked static reference is directly available in the source bundle. Its cumulative variant is an earlier application-level comparison. Both use a different model from the primary. Their transfer results simply reproduce the retained fallback because the pilot always declines.

| Fallback | Always fallback, held | Online, held | Buffered, held | All three, transfer |
|---|---:|---:|---:|---:|
| Raw matched | 84.417% | 85.723% | 88.461% | 22.082% |
| Locked static reference | 85.810% | 85.460% | 89.199% | 47.787% |
| Cumulative reference | 87.810% | 87.133% | 90.229% | 60.591% |

The buffered cumulative-reference result has no operational meaning for a caller that blocks on the first response. Both reference-based online alternatives trail their own uniform fallback on the combined held sets. No action is promoted from these comparisons.

## Exact dependence on opening order

Hold within-file order fixed. For cell sizes n_j and pilot occupancies k_j, the number of possible pilot sets is the product of binomial(n_j,k_j). Each subset has the same number of full permutations. For a fixed count vector the decision is determined. When enabled, the online gain equals the sum of per-file gains among the suffix, divided by the full file count. In each cell, assigning the smallest or largest n_j − k_j gains to the suffix gives exact conditional extrema. Their conditional expectation under a uniform file order is the cell gain sum times (n_j − k_j)/n_j for occupied cells. Independent cells allow the extrema to be attained together. The [tests](test_prefix.py) check the grouped calculation against explicit subsets.

Across all nine settings the calculation covers 196,666,560 pilot subsets via 1,465 count vectors. These are finite combinatorial possibilities, with extensive overlap. The uniform-order means below are conditional calculations. They do not estimate real traffic probabilities.

| Panel | Enabled pilots / all | Online minimum | Uniform-order online mean | Online maximum |
|---|---:|---:|---:|---:|
| Main A | 53,027 / 53,130 | 83.580% | 84.462% | 87.840% |
| Main B | 802,560 / 888,030 | 81.790% | 83.032% | 87.048% |
| Consumer | 732,602 / 888,030 | 78.566% | 81.736% | 85.867% |
| Transfer | 0 / 10,015,005 | 22.082% | 22.082% | 22.082% |

Consumer admits orderings that do worse than uniform raw. The transfer proof does not extend to any unseen cohort, even one of the same size.

## Reproduce

Keep the original v10b_transfer_guard and its prerequisite studies alongside this directory. Use Python 3.11 or newer with NumPy, the ledger dependencies and local Git objects for the original archive and V10b. Set REPO to the public checkout. The full replay restores the six source fits, threshold records and the exact previously used sequence of 1,962 unlabeled inputs and model matrices. Transfer is the same 29-file panel from 7f00287d4b0a1a6af9bc55d33b002afc1de5556c.

~~~sh
python3 -B test_prefix.py
python3 -B test_prefix.py --repo "$REPO"
python3 -B fit_prefix.py --repo "$REPO" | cmp - thresholds.json
python3 -B replay_prefix.py --repo "$REPO" | cmp - results.json
~~~

The initial test uses stored [results](results.json), exact arithmetic and independent enumeration. The remaining commands retrain the earlier models. [Thresholds](thresholds.json) store counts and exact cutoffs. The three actual and order-bound entries use raw matched, locked static reference and cumulative reference fallbacks respectively. Ratios are exact numerator and denominator pairs. The supplemental decision record gives the earliest forced opening and the two extreme completed distances.
