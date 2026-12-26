# Frozen follow-up on paired raw loss

The [plan](FORWARD.md) was committed at
`b3c81899fbfde085ae4fe681743c13413eda794c` before drawing these streams.
The [runner](forward.py) produced the same [capture](forward.json) on two
local CPU hosts. The SHA-256 digest is
`ec8ee4fdba4dd590839fd5e995375454499f74570fe7471f6f1c80583afe448d`.
They used the same streams. The replication checks execution and does
not increase the population.

All 96 scheduled settings completed, with 128 streams each and 256
generated comparisons per stream. The maximum absolute difference between
factored and dense outputs across the designated first streams was
1.11e−15. The experiment used 3,145,728 synthetic comparisons, 32 fitted
adapters and zero independent operators. No learning, payment, admission,
Hepta invocation or network transfer occurs in this replay.

## Decision quality

For each shifted candidate q0 is its reversal probability at the 5%
population loss improvement boundary. It ranges from 0.112075 to
0.112284 when rounded. The stationary candidate for each seed has zero
teacher signal. Each row below contains 2,048 streams. The decision
columns are adoption counts. The cost columns count the total comparisons
charged through the first crossing or the cap. The full mean uses 524,288
comparisons per row.

| Reversal law | Mean rule | Rows | Capped rule | Rows | Full mean |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 | 2,048 | 180,032 | 2,048 | 151,584 | 2,048 |
| q0/2 | 115 | 508,248 | 2,048 | 178,216 | 2,040 |
| q0 | 2 | 523,992 | 2,048 | 219,080 | 1,040 |
| q0 + 0.01 | 0 | 524,288 | 2,048 | 225,648 | 726 |
| 0.20 | 0 | 524,288 | 2,001 | 331,560 | 0 |
| Stationary | 0 | 524,288 | 0 | 524,288 | 0 |

The primary rule detects every large improvement and only 5.62% at half
the reversal boundary. It averages 248.17 rows at the latter point. Two
crossings at the nominal boundary are compatible with a per-stream
1/640 bound. This observation alone does not validate the bound. The
[derivation](README.md) assumes a valid conditional moment envelope.
The raw full-mean threshold is sensitive but adopts 726 times at the
mildly unfavorable point. Capping changes the decision criterion and
performs particularly poorly there.

## Additional information from direction labels

The comparator uses the true latent direction on each row. The likelihood
ratio compares q0/2 with q0. An unresolved stream keeps the parent, and
is shown separately from an early or terminal lower-threshold crossing.
The last two columns average the corresponding reference law across the
16 candidates. For stationary candidates the direction comparator is
undefined and omitted.

| Law | Adopt | Retain | Unresolved | Total rows | Reference adopt probability | Reference rows/stream |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 2,048 | 0 | 0 | 229,376 | 1 | 112 |
| q0/2 | 749 | 48 | 1,251 | 477,296 | 0.352745 | 233.657 |
| q0 | 0 | 1,757 | 291 | 268,704 | 0.000445 | 131.329 |
| q0 + 0.01 | 0 | 1,914 | 134 | 228,320 | 0.000095 | 108.702 |
| 0.20 | 0 | 2,048 | 0 | 85,432 | <0.000001 | 41.222 |

The [reader](forward_reader.py) returns the counts and costs for each
candidate and setting. It independently propagates one-step probabilities
and compares them with the runner's eight-row prefix enumeration. In each
stream the first five fields are mean decision and rows, capped decision
and rows, and the full-mean decision. Shifted streams append the direction
decision (1 adopt, −1 retain, 0 unresolved) and rows.

## Power ceiling after observing the shortfall

The [oracle calculation](power_limit.py) is a post-study analysis.
Conditional on all reversal labels, the inputs, noise and observations
have identical laws at q0 and q0/2. An oracle can simulate a policy using
the full labels and auxiliary randomness. A policy stopping early can also
be simulated after generating the full row cap. Thus the most powerful
randomized test on the complete labels is an upper bound for every policy
that receives only these observations and respects the same type-I budget.

For k reversals in n draws the alternative-to-null likelihood ratio is

```math
2^{-k}\left(\frac{1-q_0/2}{1-q_0}\right)^{n-k}.
```

It decreases in k. Allocate the 1/640 null mass to the smallest counts
first and randomize at the last count. Moving any available null mass
from a larger to a smaller count cannot decrease power. The code uses
integer binomial masses at the exact rational value of the recorded
binary64 q0. Monotonicity in n follows by ignoring the final draw.

At n = 256 the ceiling ranges from 56.416% to 56.516% across the 16
settings. The primary rule has considerable headroom even at this cap.
95% power needs at least 520 observations on 14 settings and 521 on the
other two. With multiples of eight the respective minima are 520 and 528.
These are minima for a randomized label oracle. They do not ensure that
a raw-loss evaluator can reach the target, nor do they change the locked
256-row result. The follow-up constrains this synthetic distribution only.

Run `python3 -OB forward_reader.py`, `python3 -OB power_limit.py` and
`python3 -OB test_forward.py` here to inspect or [test](test_forward.py)
the results. A full rerun needs NumPy 2.3.5. Use an empty directory,
set PYTHONPATH to the absolute adapter_layout_v1 directory, set
OPENBLAS_NUM_THREADS, OMP_NUM_THREADS and MKL_NUM_THREADS to one,
and run forward.py using its absolute path. Compare forward.json
with the archived bytes.

A later [common decision table](labelled/README.md) studies larger caps
under the label assumption. It leaves all 256-row results unchanged.
