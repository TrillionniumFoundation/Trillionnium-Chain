# Retrieval of a complete release over repeated requests

This experiment informs PN5 in the [development plan](../../../docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md).
It uses synthetic failures, zero live operators and zero operator hours.
There is no change to the native wire format, erasure code or release policy.
The optional outer parity below is a hypothetical additional code over equal-sized
logical blocks. No outer encoder or decoder is exercised here.

## Workload and assumptions

There are 65 distinct required blocks. Each uses six distinct shard positions,
of which four suffice. The same three or six failure domains host the same
number of positions per block. Each domain is down with stationary probability
0.05. At the next opportunity it keeps its state with probability ρ and
otherwise redraws from stationarity. Domain paths are mutually independent.
Conditional on those paths, every readable position independently returns a
shard with probability 0.98. This excludes shared bottlenecks, targeted
placement, repairs, cross-region dependence, durable local caching and
selective withholding. The model counts 72 requests, without assigning them
a duration. Every request needs the full release from peers.

For D domains and i currently up, the next count is the sum of two independent
binomials with parameters (i, 1 − 0.05(1 − ρ)) and (D − i, 0.95(1 − ρ)).
Call its transition matrix P. For a given count i, define u as the probability
that at least four of 6i/D positions respond. Each group of k data blocks
requires at least k successes out of k+a, where a is extra parity. Multiply
group success probabilities at this fixed i to obtain r(i). Group sizes
are 10, 10, 10, 10, 10, 10 and 5. The partial group gets the same amount of extra parity.

Starting with the stationary row π, the all-success mass after t requests is
π diag(r) [P diag(r)]^(t−1) times a column of ones. Subtract the analogous
all-failure probability from one for any success. The structural upper bound
replaces r with the indicator that four shard positions are online. Given the
stationary one-read rate p, the expected misses equal 72(1 − p), even when
the failures cluster. These are finite-state recursions evaluated in double
precision. Rounded values of 1 do not guarantee success.

## Observations

| Domains | Extra per group | One read | All 72, ρ=0 | All 72, ρ=.90 | All 72, ρ=.99 | Expected misses |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 0 | .849603 | .000008009 | .144200 | .376785 | 10.829 |
| 3 | 2 | .949233 | .023488 | .369491 | .777096 | 3.655 |
| 6 | 0 | .908725 | .001017 | .083958 | .298650 | 6.572 |
| 6 | 2 | .987934 | .417272 | .744948 | .931299 | .869 |

The extra parity raises the number of stored shard positions from 390 to 474
(+21.54%). The ordering by all-success changes with persistence even at equal
storage. With zero extra parity, three domains outperform six at ρ=.90 on
this statistic while missing more requests on average. Correlated runs of
good service and long gaps can coexist. With three domains and no outer
parity, the probability of at least one success falls from approximately one
at ρ=0 to .946381 at ρ=.99. Measure miss counts and gaps as well as uptime.

## Reproduction and uncertainty

Two CPU runs in Colab on 2026-12-25 used NumPy 2.4.6. Local NumPy 2.3.5
produced identical numeric rows. The archived [path run](data/paths.json)
and [resampled run](data/resampled.json) include seeds, sizes and estimates.
The raw source and result digests are pinned in [verify.py](verify.py).
From this directory, with NumPy installed, run the following commands.

```sh
python3 -B test_window.py -v
python3 -B verify.py
```

The first job is [window.py](window.py). The second uses the exact stdout
of `python3 standalone.py`. Each job writes result.json once in a fresh
directory. The first draws 50,000 full domain paths and integrates out shard
outcomes. For the rarest all-success event its estimate was 6.873288e−7
versus 8.008699e−6 by recursion. A sample standard error from paths that
miss most high-weight trajectories can be misleading.

The follow-up uses 20 independently seeded replicates of 2,500 particles.
At each step multiply the current estimate by the average conditional
success weight, then resample parents proportional to those weights and
propagate individual domains. With ρ=0 the independent redraw drops the
parent indices. An extinct population contributes zero. For any function f,
conditional expectation of the resampled next average of f times the weight
increment equals the current average of r times Pf. Iterating and starting
at π proves unbiasedness of the unnormalized all-success estimator in exact
arithmetic. The implementation reports standard errors across replicates,
without treating the descendants of a shared parent as independent.

The second estimate for the rarest event was 7.972074e−6 with replicate-mean
standard error 1.210426e−7. The maximum relative mean error across the 12
settings was 1.037%. This is an observed diagnostic. The two simulations
share conditional block probabilities with the recursion. The separate
small-case test enumerates all domain paths and all six shard outcomes.
This exercise supplies no live WAN latency, repair rate or consensus evidence.

## Fixed storage with shared regions

[placement.py](placement.py) and the [120-row study](data/placement.json)
keep 65 equal data blocks, 14 outer parity blocks and 474 shard positions.
The six-site layout places one share on each of two sites in each of three
regions. The three-site layout places two shares at the first site in each
region. Every block shares the layout. For regional downtime q between
0 and .05, conditional site uptime given the region is up is .95/(1−q).
Thus all sites have the same marginal uptime of .95. All three region
and six site processes independently retain or redraw their own bit using
the same persistence ρ. An actual site requires both bits. Retaining nine
bits matters because the effective site state need not itself be Markov.

The full distribution has 512 states. Each propagation applies nine two-state
kernels to different axes of a tensor of row masses. The [placement tests](test_placement.py)
compare that calculation to a separately constructed 512 by 512 transition
matrix. The zero shared-outage endpoint reproduces the previous count model.
At .05 both layouts agree since the two local sites always share fate.

All rows below use six sites with q=.03 and ρ=.90. The last two columns
refer to uniform single-block demand with one direct attempt followed,
only on failure, by a single parallel request to the rest of its group.

| Grouping of data and extra parity | One release | All 72 | Requested block | Mean shard requests |
| --- | ---: | ---: | ---: | ---: |
| Six 10+2 and one 5+2 | .963657 | .515152 | .989151 | 7.054 |
| Two 10+2 and five 9+2 | .964584 | .518318 | .989214 | 7.023 |
| Nine 5+1 and five 4+1 | .939129 | .459311 | .988386 | 6.466 |
| One 65+14 | .990346 | .877880 | .990414 | 13.744 |

For the first grouping the six-site all-success rate falls from .744948 to
.369491 as q moves from 0 to .05. Counting site names alone misses that
dependence. At .03 the pooled code has a higher full-release availability,
at the price of greater single-block retrieval work. The model assumes
ideal equal-sized outer erasure coding without encoding, decoding or metadata
costs. Recycling one site for many blocks could create a queue that would
change every rate here.

## Limiting the number of parallel recovery requests

[demand.py](demand.py) optimizes backup batch widths for one failed primary
in a group with k data and a extra blocks. The fixed site state is latent.
An observation reports only whether a whole block is readable. Conditional
on a site state with read probability u, distinct block outcomes are iid.
There is one attempt per block, six shard requests per attempt, no retries
and no site-state changes during this demand. Let π be the prior on u.
After the primary fails and the backups return s successes and f failures,
the probability of an ordered history is

```math
W(s,f)=\sum_u \pi(u)u^s(1-u)^{f+1}.
```

Stop on s ≥ k or f ≥ a. In the latter case even all remaining blocks could
supply at most k−1 successes. Otherwise, with h backup waves left and
L = k+a−1−s−f blocks outstanding, ask for a batch of b ∈ [1,L]. The last
wave asks for all remaining blocks. A price λ ≥ 0 per wave is measured in
units of a single block request. The minimum unnormalized future cost obeys

```math
D_h(s,f)=\min_b\left((b+\lambda)W(s,f)
+\sum_{j=0}^b {b\choose j}D_{h-1}(s+j,f+b-j)\right).
```

Each particular observation order extends the current history with the
same weight for equal counts. Grouping the extensions gives the binomial
factor. Terminal cost is zero. Every live state with one wave left has a
completion where the last block matters. Sending all remaining requests is
therefore necessary under the requirement of exact pathwise agreement with
full fallback. Induction gives the minimum expected cost among these
bounded-wave policies. The successful cases are identical for every
complete assignment of block outcomes. Equality can fail with live
timeouts, retries, correlated read errors beyond the latent state or an
extra failure during the decision process.

The [demand tests](test_demand.py) enumerate all bit patterns for small
groups, independently evaluate every two-wave first width, and check
the one-wave result against the placement model. They also check that
extra permitted waves cannot increase the optimal expected request count.

With six sites and q=.03, the [48 policy observations](data/demand.json)
give the following results for zero wave price. Every row includes the
direct attempt. A wave count is averaged over all demands, including
those that complete on the direct attempt.

| Group | Backup wave cap | First backup width | Mean backup waves | Mean shard requests | Success |
| --- | ---: | ---: | ---: | ---: | ---: |
| 65+14 | 1 | 78 | .01655 | 13.744 | .990414 |
| 65+14 | 2 | 14 | .02353 | 10.070 | .990414 |
| 65+14 | 3 | 14 | .02534 | 9.852 | .990414 |
| Balanced | 1 | 10 or 11 | .01655 | 7.023 | .989214 |
| Balanced | 3 | 2 | .02604 | 6.513 | .989214 |
| Narrow | 1 | 4 or 5 | .01655 | 6.466 | .988386 |
| Narrow | 3 | 1 | .02874 | 6.234 | .988386 |

The pooled policy saves 28.32% of modeled shard requests relative to sending
all 78 backups together whenever the direct attempt fails. A request budget
of 1,000 shards would support about 100.53 useful blocks on average at the
modeled ratio, up from 72.06. These ratios omit bytes, RTTs, queueing and
CPU. They cannot be reported as TPS or measured network throughput.
Higher wave prices can favor larger batches. The narrow layout still uses
fewer requests for an individual block. The pooled layout has the higher
whole-release success rate in the reported experiment.

The placement and demand jobs ran on Colab CPU. The first placement launch
failed during preparation before any remote execution. The original request
then ran successfully. For reproducibility the placement source is the
unchanged file and the demand source is the stdout of `python3 demand_job.py`.
Run `python3 -B verify_policy.py` to check source and artifact digests and
repeat the numeric calculations. Run `python3 -B -m unittest discover -v`
from this directory for all three test modules.
