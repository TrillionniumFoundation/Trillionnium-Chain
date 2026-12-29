# Aggregate a fixed batch before normalizing

This research reference joins the [Hepta sampled-root experiment](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/89d163d27b29ea433cd22a4e784b2340d008d18f/experiments/multimodal_output_portfolio/sampled_root_training_20261228/sampled_root.py) with a finite, preassigned collection of worker reports. It does not change ledger messages, award credit, authenticate participants, select a model or confer execution authority.

## Which quantity is being estimated?

Freeze the model, sampling law, risk parameter, feature and cost definitions, any score baseline, and the ordered sample assignment before collecting work. Use one slot per disjoint slice. The context supplied to Plan must identify all those choices. The caller must establish them independently. In the scalar experiment the weight is W = exp(eta C) and the vector is X = D + S/eta. The default score baseline in the separate [HCSN implementation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/89d163d27b29ea433cd22a4e784b2340d008d18f/experiments/multimodal_output_portfolio/initial_state_hcsn_sampling_20261228/model.py) instead corresponds to X = D + (1 − 1/W) S/eta with cost anchor zero. Keep these two profiles separate.

For each slice send its mass Z = sum(W) and moment A = sum(W X). Add these quantities across all assigned slices. For a normalized batch return A/Z. For the zero-shift partition surrogate with score baseline one, return A/n using the centered X and total count n. The latter is the sample gradient of the exponential moment divided by eta under the stated sampling assumptions. Exact reduction cannot remove statistical bias, omitted score terms, selection bias, or version drift.

The mean of local ratios weights each slot equally, whereas the pooled ratio weights it by mass. Even equally sized slots can disagree in sign. Two one-row slots (W,X) = (1,−1), (3,1/2) give a local average of −1/4 and a pooled ratio of +1/8.

## Representation and incomplete reports

The implementation rounds W and each coordinate X to integers in units of 2⁻³², ties to even. It multiplies those integers before summing. The positive weight range is [1,R] and |X| ≤ B. Both R and B are integers at most 2¹⁸. At most 2²⁰ samples give a mass at most 2⁷⁰ and a moment magnitude at most 2¹²⁰. The 16-byte integer fields suffice. For d coordinates the research encoding has a 4-byte tag, 32-byte plan identifier, 4-byte slot index, unsigned mass and d signed moments, all big-endian. This totals 56 + 16d bytes per report. Transport, plan distribution, provenance and external proofs are excluded.

Identical reports for a slot are idempotent. Divergent reports for a slot stop aggregation. No estimate is returned before all slots arrive. The reducer retains the individual reports to deduplicate overlaps. It needs space proportional to slots times coordinates. Count and envelope checks cannot establish that a worker actually performed the task. A fresh sample is a different experiment. Recovery of the same slice must preserve the original sample identity.

For one coordinate let A and Z denote received moments and mass in real units, m the unresolved count. For missing mass t the extremes are (A ± Bt)/(Z+t). Since |A| ≤ BZ, the upper expression is nondecreasing in t and the lower nonincreasing. Setting t=mR attains both coordinate extremes under the rectangular bounds. This also gives [−B,B] with no observations. Actual model constraints may narrow the range.

For the ratio on the original binary64 fields, expand both endpoints by (1+2B)δ with δ=2⁻³³. Rounding X costs at most δ. Changing the weights costs at most 2Bδ since each centered coordinate is at most 2B in magnitude and the rounded mass is at least n. For A/n the corresponding bound is (R+B)δ by expanding the product with one rounded factor at a time. These bounds compare exact arithmetic on the supplied fields. They do not bound an upstream floating point calculation or define a confidence interval for a population gradient.

## Reproduce the finite checks

From this directory use Python 3.11 or later. The unit tests use the standard library. The optional experiment needs NumPy and the unmodified source linked above. It verifies the digest before importing the file.

```sh
python3 -B -m unittest -v test_moments.py
python3 -B compare_hepta.py "$HEPTA_SAMPLED_ROOT_PY"
```

On Python 3.12.16 and NumPy 2.3.5, each horizon had 128 batches of 4,096 samples. The first three columns count strict sign disagreements between the average of the indicated number of local ratios and the same batch pooled once. The final column compares that pooled batch with the analytic population gradient.

| Horizon | 64 slots | 512 slots | 4,096 slots | Pooled vs population |
|---:|---:|---:|---:|---:|
| 4 | 0 | 1 | 128 | 0 |
| 64 | 0 | 6 | 91 | 12 |
| 256 | 0 | 6 | 43 | 47 |

At 64 slots each scalar batch used 4,608 report bytes. Two merge orders agreed exactly on 384 batches. The largest absolute difference from the floating reference was below 4.7e−11. The separate baseline-one ratio and mean differed from their own vectorized formulas by less than 4.4e−11. When the largest-mass slot was deferred, none of the 384 initial intervals certified a sign. Every completed fixed-point ratio fell within the initial interval. This is a deterministic missing-data study, with no network loss model, physical worker benchmark or natural task quality conclusion.
