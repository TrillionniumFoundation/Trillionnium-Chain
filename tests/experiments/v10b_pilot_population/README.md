# Counting all distinct twenty-file pilot sets on a second engine

A CUDA run on a Colab Tesla T4 counted 196,666,560 pilot sets across
nine development panels. All eight integer statistics per panel match
a local Python check. On transfer all 10,015,005 sets reject cumulative
mode. The least distance is 448/1040. The threshold is 141/806, so even
the closest observation exceeds the threshold by more than five times
1/20. On outer-0 alone 17,160,990 rejected sets are within 1/20 of
the threshold.

A change to the predicted category of one file can move the empirical
distribution by at most 1/20 in total variation. By the triangle
inequality the distance to the calibration center can change by at most
that amount. This explains the margin diagnostic. Closeness alone
does not guarantee a different decision. It does not bound accuracy.

## What was independently checked

[Input](../v10b_prefix_shift/README.md) is the published six-bin
histogram of first predictions, fixed calibration center and rational
cutoff for each panel. The program sends no individual record, label
or weight. Number the files locally in any order consistent with the
histogram and split the indices in half. For every feasible k, pair
every size-k subset of the first half with every size-(20−k) subset of
the other. Each twenty-file set occurs exactly once by intersection
with the first half. Files in the same bin remain distinct. The GPU
computes all distances from these pairs using integer sums and products.

Let M be calibration size, c the six calibration counts and q the
twenty-file counts. Define z as the sum of |M qᵢ − 20 cᵢ|. The distance
is z/(40 M). The [archived result](population.json) contains, per panel,
the number of sets, number enabled, ties, sum of z, sum of z squared,
rejections within 1/20 of the threshold, minimum z and maximum z.
The largest M is 30. Consequently z ≤ 1200, each square and each
cross-multiplied comparison fits int32, and even the largest panel's
sum of squares fits int64. A separate exact Python implementation
enumerates possible count vectors and weights each by the product of
the six binomial multiplicities. It also checks the previous acceptance
counts and the exact inputs of the accelerated job.

Across the nine rows 99,354,308 sets enabled cumulative mode, 26,386,648
were near rejections and none tied. Their populations overlap. These
totals measure computational coverage only. The run did not retrain
or use unseen labels. The prior transfer outcome and production hold
remain unchanged.

## Reproduction

Run `python3 -B verify.py` using Python 3.11 or later with the sibling
pilot study. For a fresh measurement run `python3 -B /path/to/population.py`
from a new output directory with PyTorch installed. Compare the results
field. The recorded script used PyTorch 2.14.1+cu130 and measured 1.980 s
inside the program through the materialization of results. This excludes
allocation, imports and artifact collection. The code reports the selected
device and performs the enumeration tensors on it. The device report is
an application observation, without independent hardware attestation.
