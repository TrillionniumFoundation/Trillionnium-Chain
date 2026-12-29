# One reduction for a leave-one-out score baseline

For a fixed batch of N ≥ 2 fresh independent samples, define Z = ∑W, A = ∑WD, B = ∑WS, and C = ∑S. The baseline for sample i is the mean weight of all other samples, (Z−Wᵢ)/(N−1). Expanding each score term yields

    [A + ∑(Wᵢ − (Z−Wᵢ)/(N−1)) Sᵢ/η] / Z
      = A/Z + (N B/Z − C) / ((N−1)η).

The sum runs over the entire batch. A slot of size one is valid. Its own local leave-one-out mean is undefined. Workers send the additive quantities once. Each payload has one mass and three 16-byte fields per coordinate, in a distinct plan context that includes the rational risk parameter. The final block is the unweighted score sum scaled by 2⁶⁴. As W ≥ 1 it fits the existing envelope. Use ScoreBatch for both ends.

For the unnormalized numerator the expected subtracted term is zero if each score has conditional mean zero given all other samples' weights. This follows by iterated expectation. Independent trajectories and a regular normalized policy with zero mean score suffice. Sampling after selection, interacting trajectories or dropping slow workers can break the argument. The random denominator may still bias the ratio. No uniform variance improvement is asserted.

The bound on the two weighted ratios is e=(1+2H)δ each for a common coordinate bound H and δ=2⁻³³. The unweighted score mean changes by at most δ. The triangle inequality gives e + N(e+δ)/((N−1)η) for the final coordinate. These are errors in reducing fixed input fields. They exclude statistical uncertainty and arithmetic producing the input observations.

## Reproduction

From the same directory use the source described in [the reference procedure](README.md).

```sh
python3 -B -m unittest -v test_moments test_score_moments
python3 -B compare_scores.py "$HEPTA_SAMPLED_ROOT_PY"
```

For θ=.4, η=1.5, 128 new batches per horizon, 2,048 samples per batch and 64 unequal slots, the Python 3.12.16 / NumPy 2.3.5 trial yielded these counts of estimates opposite to the analytic population direction. The last three columns give root mean squared error against the population gradient.

| Horizon | Ordinary | Constant 1 | Leave one out | Ordinary error | Constant error | Leave-one-out error |
|---:|---:|---:|---:|---:|---:|---:|
| 4 | 0 | 0 | 0 | .010970 | .005482 | .002367 |
| 64 | 23 | 5 | 0 | .049939 | .026243 | .005859 |
| 256 | 45 | 32 | 0 | .114918 | .060562 | .010632 |

The scalar reports occupy 6,656 bytes per batch. Compared with direct floating evaluation of all individual baselines, maximum observed absolute error was below 6.3e−11. These are paired results on a fixed synthetic model. They do not establish a zero sign-error rate, a production training speedup or a benefit to an actual user.

## Missing reports

Assume faithful summaries and the common per-row box 1 ≤ W ≤ R, |D|, |S| ≤ H.
For one coordinate let Z, A, B, C be observed sums of W, WD, WS, S and put
k=(N−1)η. Use N for the full count and m for the missing count.
The exact per-coordinate interval returned by ScoreBatch.bounds() is for
the completed quantized estimate. The endpoints can require different completions
across coordinates. Expand each end by rounding_error to cover the original
bounded binary64 fields.

For the upper endpoint, all missing derivatives can equal H. For fixed scores
the objective is linear fractional with positive denominator in each unknown
weight individually. Moving each to an endpoint in turn cannot reduce the maximum.
If t missing weights equal R and the remaining m−t equal 1, let U=tR+m−t.
The score coefficient has the sign of NW−(Z+U). Since N ≤ Z+U ≤ NR,
choose H at R and −H at 1, with either sign for ties. The maximum is therefore
the maximum over integer t from 0 through m of

    [A + HU + N(B + H(tR − (m−t)))/k] / (Z+U) − [C + H(2t−m)]/k.

This expression has the form (a+bt)/(c+dt) + e − ft with c,f positive and d
nonnegative. Its forward difference is
(bc−ad)/[(c+dt)(c+d(t+1))] − f. If bc−ad ≤ 0 the function decreases.
Otherwise its differences are nonincreasing. A binary search thus finds
a peak using O(log(m+1)) rational comparisons after summing observed reports.
Negating A,B,C gives the negated lower endpoint. Each construction uses
representable box endpoints, so these bounds are sharp even on the Q32 grid.
Further model-specific restrictions can shrink the feasible set.

Run the checks from this directory with the input in the reference procedure.

    python3 -B -m unittest -v test_moments test_score_moments test_completion
    python3 -B compare_completion.py "$HEPTA_SAMPLED_ROOT_PY"

The new independent synthetic batches have N=4096, R=5 and H equal to the
horizon. The table counts prefixes whose padded interval excludes zero
out of 128 per row. Every estimate was computed only after all reports arrived.

| Horizon | Missing 64 | Missing 16 | Missing 4 | Missing 1 | Complete |
|---:|---:|---:|---:|---:|---:|
| 4 | 0 | 0 | 128 | 128 | 128 |
| 64 | 0 | 0 | 0 | 5 | 128 |
| 256 | 0 | 0 | 0 | 0 | 128 |

A certified sign refers to completions of this fixed sample under the declared
box. It conveys neither population accuracy nor worker honesty. In particular,
these diagnostics grant no early acceptance, payment, or model update.
