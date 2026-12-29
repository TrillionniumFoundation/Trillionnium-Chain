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
