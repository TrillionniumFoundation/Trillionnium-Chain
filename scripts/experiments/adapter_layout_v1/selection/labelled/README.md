# A common stopping table with observable direction labels

This post-study calculation targets the [shortfall](../FOLLOWUP.md)
near the synthetic mixture boundary. It requires the true direction of
every scored row. An observed task label must have that meaning for this
analysis to transfer. The procedure does not infer a latent label or use
a model's own assessment as the label.

## Uniform design

The 16 shifted candidates have 5% gain boundaries q0 in
[0.1120747, 0.1122840]. Use the common null reversal rate 560/5000
and alternative rate 281/5000. These bracket the individual design
problems outward in error probability. Every actual q0 is at least
560/5000, and every q0/2 is at most 281/5000. Require type-I error
at most 1/640 and a miss probability at most 1/20. Use independent
Bernoulli labels, one table at a time, batches of eight and the same
equal weighting of the two design-point costs. These endpoints are
conservative for errors. They supply no worst-case expected time claim.

At each look, let k be the cumulative number of reversals. A row [u,v]
adopts if k < u, retains the parent if k ≥ v, and continues otherwise.
The root forces sampling and the final row has u = v. These choices are
monotone for every prefix. Coupling two streams by adding reversals
cannot turn retention into adoption. Thus the common endpoint guarantees
apply to each of the 16 corresponding design pairs. No conclusion about
power arbitrarily close to the boundary follows.

## Equal-budget comparisons

The [fixed-size calculation](fixed_common.py) uses exact binomial masses
and the likelihood ordering from the follow-up. At cap 528 the optimal
fixed randomized rule adopts below 39 reversals and splits 39 with
probability about 0.24543. Power is 0.951865. The first feasible
nonrandomized count threshold on this grid is 536, adopting below 40.
It can stop as soon as either decision is inevitable for all completions.
This preserves its exact decisions and reduces the mean to 360.60 rows
at the null and 528.36 at the alternative, or 444.48 on average.

The [search](price.py) also tried caps 528 and 544. Its local deterministic
price scan found no feasible table at those caps. This is a search outcome.
At 544 a feasible fixed cutoff exists, demonstrating that the scan is
incomplete. Tables below use no policy randomization.

| Cap | False adopt | Miss | Null rows | Benefit rows | Average | Lower bound | Gap at most |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [576](grid576.json) | 0.00155106 | 0.04948956 | 160.93 | 340.84 | 250.883 | 249.713 | 1.170 |
| [640](grid640.json) | 0.00155842 | 0.04962945 | 146.93 | 327.61 | 237.273 | 236.809 | 0.464 |
| [768](grid768.json) | 0.00156152 | 0.04992302 | 136.06 | 321.41 | 228.734 | 228.657 | 0.077 |
| [1024](grid1024.json) | 0.00154923 | 0.04933658 | 133.82 | 318.41 | 226.117 | 225.436 | 0.682 |

Values are rounded for display. At cap 768 the deterministic table
uses 56.68% fewer expected rows than the randomized fixed test and
48.54% fewer than early termination of the fixed cutoff. It still needs
a worst-case budget of 768 and may use 96 rounds. Moving from 768 to
1,024 saves about 2.62 expected comparisons and increases the maximum
by 256. These are label counts under the two design distributions.
Neither total training cost nor wall time follows from this table.

## Independent integer verification

For each table the [checker](verify_grid.py) propagates counts of
surviving ordered prefixes. A terminal prefix of length n with k
reversals contributes p^k (5000−p)^(n−k) 5000^(H−n) in units of
5000^(−H), for p equal to 560 or 281. Its cost is n times that mass.
Both terminal probability totals must be exactly one. The two budget
inequalities use integers before converting any result to decimal.

Independently, take x and y to be the nonnegative prices stored in
thousandths. Let A and B be the prefix masses above, with a common
denominator omitted. At a node use the smallest of xA, yB and the
sum of 8(A+B) and the binomial-multiplicity-weighted child values.
Require continuation at zero and stopping at H. Divide the root value
by 5000^H, subtract x/640 and y/20, then divide by two. This is a
lower bound for every feasible policy at that cap by the same
[penalized recursion](../README.md). The checker also
accounts for the price scale. Its calculation never invokes the
floating-point search and covers policies that could use extra
independent randomness. The gap column bounds possible improvement
over each saved table. No equality claim is made.

Run `python3 -OB verify_grid.py`, `python3 -OB fixed_common.py` and
`python3 -OB test_grid.py` from this directory. The [tests](test_grid.py)
also compare ordered binary paths with the count recursion on a small
tree. To explore the floating-point search, run price.py by absolute
path in a fresh directory using NumPy 2.3.5 and SciPy 1.17.0. Search
output is sensitive to numerical versions and tie breaking. Only a
table passing the exact checks supports a bound.

The table uses a model of reversal labels specified after observing the
earlier experiment. This is an analytical design calculation. It cannot
qualify an ordinary task, an external evaluator, a monotonic learning
history, or payment. Applying it to a new distribution needs independent
label availability and a justified link between the design points and
that task's utility.
