# Locked follow-up to the exploratory utility replay

This file precedes the new draws. The old exploratory observations and
the moment rule are frozen at `29551ceb1807c573ec73060263d8e813e1c4e5de`.
Keep every candidate and every generated stream. Report failed checks,
unresolved runs and differences between mechanisms. These are synthetic
generators with known teachers. No production or independent-operator
claim is possible.

## Fixed population

Use the 16 shifted and 16 stationary candidates in projection.json
with SHA-256 `14afa8fe5318086af335140d536580ce49cb1dbb1afb3b613aba48711e006531`.
Use the exact mean_guard.py with SHA-256
`e3abaf2444643d14fbca1c7cb1f55b318d5d473fefcb2ec27010fc5c3af4b13f`.
Use batch 8, 256 rows maximum and threshold 640. For every candidate
compute the two population mean gains for the ordinary and reversed
directions. For the shift let q0 be the unique mixture with zero gain,
computed as ordinary gain divided by the ordinary minus reversed gain.
Require 0 < q0 < 0.19.

Each shifted candidate has five settings in order, q = 0, q0/2, q0,
q0 + 0.01, and 0.20. Each stationary candidate has one setting with T = 0
and q = 0. Every setting contains 128 independent pseudorandom streams.
There are 12,288 streams of 256 rows each. The nominal boundary is
computed with floating-point inputs and used as the design point.
The family is a power and calibration experiment. The 1/640 budget is per
stream. No simultaneous 5% claim covers 12,288 streams or multiple methods.

Initialize NumPy PCG64 separately for each roster index i starting at zero
and setting j starting at zero using SeedSequence([27419031,i,j]). Draw
128 by 256 uniform doubles first and reverse where below q. For each
successive group of eight streams draw a (2048,512) array of input signs,
then one of independent noise signs scaled by 1/16. Use the int8 draw and
conversion in factor_train.signs. Process streams and rows in row-major
order. Use the actual FP32 matrices promoted to binary64. A low-rank
evaluation of the same outputs is allowed. Compare to direct dense
outputs on the first stream of each setting to absolute error 1e−10.
Generate all rows even if a rule already stopped. Use one BLAS thread.
Do not tune rates, thresholds or seeds after seeing any follow-up data.

## Comparisons and reporting

Primary is the unchanged mean rule for the uncapped gain of the
[exploratory analysis](README.md). Report adoption count and total charged
rows at each candidate and setting. Keep the one-sided mean rule even if
it misses every near-boundary improvement. Measure empirical adoption
using the full 256-row average of raw gain above zero and the existing
five-rate clipped rule at the same threshold. A full average supplies a
plug-in comparison with no error guarantee.

Secondary is an informational comparator permitted to see the direction
labels for shifted cases. At each 8-row look compute the probability of
the observed ordered directions at q0/2 divided by that at q0. Adopt at
a ratio at least 640 and retain at a ratio at most 1/20. If neither limit
is reached by 256, report unresolved and retain the parent. Report counts
and charged rows separately. Compute the reference probabilities and
expected number of rows by summing surviving binomial prefix counts.
Stationary cases have no direction comparator. A capped run that never
crosses the lower threshold is not an observed early retention.

Report results for every setting across the 16 relevant candidates.
The primary questions concern false adoptions at and beyond q0 and how
often the rule misses at half the boundary. Report zeros, poor power and
all cost measurements. The effect of operationally serious
tail loss, change of generator and generalization to ordinary tasks all
remain separate questions.
