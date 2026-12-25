# How many paired evaluations does one decision require?

This is a finite statistical problem under declared laws. It has no authority
over Hepta, consensus, payment or live weights. The [solver](selection_dp.py)
and [record](result.json) use synthetic binary scores. The [independent
calculation](dp_checker.py) checks the recorded bound without calling the
search. Inputs and outputs are integer ratios. A second local CPU ran the
solver with Python 3.14.4 and produced byte-identical output. A separate
cloud CPU plan had no ready account. It supplied no observations.

## Scope and objective

Freeze a parent, one permitted candidate, a sampling law and a scoring
rule before looking at the paired outcomes. A comparison returns one bit.
The candidate wins with constant probability p independently on each row.
At p = 1/2 allow an erroneous adoption probability at most 1/640. At
p = 7/10 allow retaining the parent with probability at most 1/20. Stop
only at multiples of the chosen batch size b, take at least one full
batch and stop by 256 rows. Minimize the equally weighted average of the
two expected sample sizes. These design points and weights are assumptions.

For up to 32 trials, the sum of the per-trial false adoption bounds is
0.05. The union bound needs no independence across trials, provided
the conditional guarantee holds at each frozen trial. Use fresh draws
after nomination. Reusing scores for nomination, retrying until success,
or spending another 32 slots silently changes the experiment. The 5%
miss constraint is per candidate. There is no promise of a 5% family
miss rate, nor a power guarantee in the gap between the two design points.

## Optimality for a fixed grid

At a prefix of length n with s wins, let L be its likelihood under the
alternative divided by its likelihood under the null. For nonnegative
prices x and y, penalize false adoptions by x and misses by y. Under the
null, the conditional minimum of the **sum** of the two expected sample
counts plus the error prices satisfies

```math
L_{n,s} = 7^s 3^{n-s}/5^n,
\quad
V_{n,s}=\min\left\{x, yL_{n,s},
b(1+L_{n,s})+\sum_{j=0}^b{b\choose j}2^{-b}V_{n+b,s+j}\right\}.
```

Remove continuation at the cap. At the root require continuation. Each
row costs one under each law, so changing measure gives the factor
1 + L. Given a history, the future has the declared law, and the two
stop costs depend on the prefix only through n and s. Backward induction
therefore lower bounds even a history-dependent randomized decision.
Any feasible policy has summed expected rows at least

```math
V_{0,0}-x/640-y/20.
```

The search uses a three-column basis for unit probability mass and the two
error constraints set to equality. It prices an additional policy by the
recursion, then changes the basis while keeping all mixture weights
nonnegative. Intermediate equality prices may have either sign. The
final prices must be nonnegative. A repeated basis, excess iterations,
invalid prices or a nonzero gap prevents a result. The search has no
general termination claim.

A policy row stores two integers r and a. Retain the parent for s < r,
continue for r ≤ s < a and adopt for s ≥ a. Draw the policy once before
seeing the stream using the exact listed mixture probabilities. Rounding
those numbers, selecting the cheapest policy or sharing its realization
with a trainer before the candidate is frozen need separate analysis.
The comparison table integrates the mixture exactly. No production
randomness protocol is implemented here.

The solver sums terminal path multiplicities forward. The checker instead
computes conditional adoption probability and expected remaining draws
backward under each law. It also computes the lower bound above in a
different normalization. Feasibility and equality with that bound hold
by integer arithmetic for all nine grids. This proves optimality for each
declared problem without relying on successful search alone.

Each recorded threshold policy is monotone in the outcome stream. Under a
coupling by common uniforms, more wins cannot turn an adoption into a
retention. An earlier stop with more wins must be an adoption if the lower
stream continues or adopts. Thus the endpoint **error** bounds extend to
p ≤ 1/2 and p ≥ 7/10 respectively. They also apply under the corresponding
one-sided bounds on the conditional win probability given the past and
the policy draw. The expected sample counts are for the two IID endpoints.

## Results

The fixed-size comparator uses the smallest positive multiple of b that
can meet both budgets. At each n it spends the false-adoption budget on
the highest win counts first and splits the marginal count as needed.
An exchange of equal null mass toward higher counts cannot reduce power
because L increases with s. This solves the randomized fixed-size
comparison. A second column disallows a split threshold.

| Batch | Expected rows at 0.5 | At 0.7 | Average | Expected batches | Fixed randomized | Fixed cutoff |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 34.41 | 72.33 | 53.37 | 53.37 | 126 | 129 |
| 2 | 34.76 | 72.50 | 53.63 | 26.82 | 126 | 132 |
| 4 | 35.31 | 73.04 | 54.18 | 13.54 | 128 | 132 |
| 8 | 36.60 | 74.12 | 55.36 | 6.92 | 128 | 136 |
| 16 | 38.92 | 76.42 | 57.67 | 3.60 | 128 | 144 |
| 32 | 45.56 | 81.43 | 63.50 | 1.98 | 128 | 160 |
| 64 | 67.63 | 91.70 | 79.67 | 1.24 | 128 | 192 |
| 128 | 128.00 | 128.00 | 128.00 | 1.00 | 128 | 256 |
| 256 | 256.00 | 256.00 | 256.00 | 1.00 | 256 | 256 |

Batch 8 saves 56.75% in expected rows relative to the 128-row randomized
fixed test under equal endpoint weights. The one-row policy saves a few
more rows and requires many more sequential decisions. These numbers
exclude fixed startup, transmission, model loading, crash recovery and
batch parallelism. Comparison counts alone do not measure network TPS.

A high win probability can coexist with a worse mean loss or a large
retention regression. An evaluation owner still needs task utility,
tail loss, retention, budget and independence checks. An early decision
to keep the parent supplies no evidence of complete paid execution.

From this directory run `python3 -OB dp_checker.py` and
`python3 -OB test_allocation.py` with Python 3.11 or newer.
The [tests](test_allocation.py) also exhaust the two-draw history tree.
Run the solver by absolute path in an empty working directory, then
compare its result.json to the archived bytes or pass its path to
dp_checker.py. The solver refuses to overwrite an earlier result.
