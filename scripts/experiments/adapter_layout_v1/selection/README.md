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

## Round cost

For a fixed batch b and a per-round overhead h in units of the cost of
one comparison, total cost is N(1 + h/b) on every path. The same rule
is optimal at that b. The [exact intersections](frontier.py) use the
rational expectations in the record. The table gives the winning batch
until the next crossover. At the boundary both neighbors are optimal.

| Minimum h, rounded | Batch |
| ---: | ---: |
| 0 | 1 |
| 0.00986 | 2 |
| 0.04110 | 4 |
| 0.17840 | 8 |
| 0.69784 | 16 |
| 3.59453 | 32 |
| 21.86910 | 64 |
| 197.45226 | 128 |

Batch 256 is dominated by 128 for linear cost. The comparison assumes the
same overhead at every round, no overlap and one fixed grid per trial. It
does not optimize variable batch sizes, parallel hardware or queueing.

## A win can be a regression

The [discovery replay](utility_replay.py) takes the exact 32 previously
fitted [adapters](../README.md). Keep the fitted matrices frozen and
generate 256 fresh rows per case. Score a win if the candidate squared
error is strictly less than 95% of the parent's. Apply all three batch-8
policies and integrate their exact mixture. No policy random draw is used.

For each of the 16 shifted candidates also use a new distribution with
an independent direction coefficient c equal to 1 with probability 4/5
and −3 otherwise. With independent random signs x and e, teacher T and
adapter M, the residual observation is y = cxT + e/16. The stationary
case sets T to zero. The common base cancels. At reversal probability q
the population mean squared errors per component are exactly

```math
P=(1+8q)\|T\|_F^2/d+1/256,
\qquad C=P+(\|M\|_F^2-2(1-4q)\langle T,M\rangle_F)/d.
```

These formulas use the actual fitted FP32 factors interpreted as real
numbers. The implementation computes in binary64. The [48 records](replay.json)
are 32 original candidates and 16 additional conditions. They are a
diagnostic comparison. They do not constitute a 48-test family at 5%.

| Condition | Cases | Median wins of 256 | Win rule adopts | Capped rule adopts | Mean rule adopts | Meets 5% population goal | Median C/P |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Shift | 16 | 256 | 16 | 16 | 16 | 16 | 0.1124 |
| Stationary | 16 | 0 | 0 | 0 | 0 | 0 | 1.0294 |
| Mixture | 16 | 202.5 | 16 | 13 | 0 | 0 | 1.2206 |

For the capped rule, limit each loss to 0.25 separately. Divide the
difference of 95% of the capped parent and the capped candidate by 0.25.
For this score Z, average the five running products of 1 + rZ with rates
0.25, 0.50, 0.75, 0.90 and 0.99, and adopt at the first batch end with
average at least 640. Under a nonpositive conditional mean of Z this
controls erroneous adoption for the *capped* metric. In the mixture
628 of 4,096 rows exceed at least one cap. Capping changes the objective.
The original two rules and all observations were preserved when adding
the uncapped rule. This last rule was designed after seeing the failures.

## Sequential evidence for raw mean loss

Write G = 0.95 times parent loss minus candidate loss on one paired row.
Suppose the conditional mean is nonpositive and the following envelope
is available at every draw with predetermined a and b, both nonnegative.

```math
\mathbb{E}[G^2\mid\mathcal F] + b\mathbb{E}[G\mid\mathcal F] \le a.
```

For a predictable positive rate t with tb ≤ 4 use the factor

```math
F(G)=\frac{(1+tG/2)_+^2}{1+t^2a/4}.
```

The conditional expectation of the numerator is bounded by
1 + t²a/4 + (t − t²b/4) E[G given the past]. Its last term is nonpositive.
Starting from one, the product is a nonnegative supermartingale under
this null. Stopping by the finite cap gives a probability of ever reaching
640 of at most 1/640, including when checking only at batch ends.
Failure to cross retains the parent. There is no miss guarantee for this
rule. A marginal nonpositive average without the conditional hypotheses
does not suffice.

The [moment calculation](mean_guard.py) obtains the envelope from the
known synthetic generator. Conditional on c put U = cT. The quadratic
form for dG on the independent signs has diagonal blocks
A = −0.05 UUᵀ + UMᵀ + MUᵀ − MMᵀ and −0.05 I/256, and off-diagonal block
H = (M − 0.05 U)/16. Its mean is the trace. Only off-diagonal entries
contribute to variance, since squared signs equal one and differing
unordered coordinate pairs have zero covariance. Thus

```math
\mathrm{Var}(G\mid c)=
2(\|A-\mathrm{diag}(A)\|_F^2+2\|H\|_F^2)/d^2.
```

Here diag(A) is the diagonal matrix. Fit the nonnegative slope b to the
two conditional points in (mean, second moment) coordinates using the
negative secant slope truncated at zero. For a, take the maximum second
moment plus b times mean across those two points and zero. Convexity of
mixtures preserves the inequality for every reversal probability. The
rate and an extra 1e−12 numerical margin are fixed before reading rows.
The margin has no formal floating-point error proof.

Median rows used by the mean rule are 88, 256 and 256 in table order.
The replay generates all 256 rows even after a decision, so these counts
are stopping indices. The rule uses knowledge of both synthetic mechanisms
including the teacher. Such an envelope has not been established for
ordinary Hepta work. Independent task data, distribution changes, error
budgets and retention still require their own checks.

Run `PYTHONPATH=.. OPENBLAS_NUM_THREADS=1 python3 -OB test_utility.py`
from this directory for the [regression tests](test_utility.py) with
NumPy 2.3.5. Run frontier.py with Python 3.11 or later. A fresh utility
replay writes replay.json into a new working directory with the adapter
directory on PYTHONPATH. Existing output is refused.

The [frozen follow-up](FOLLOWUP.md) reports the eligible population,
inconclusive decisions, poor near-boundary power and a finite-sample
ceiling under the prescribed error budget.
