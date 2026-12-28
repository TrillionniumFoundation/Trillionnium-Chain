# Local admission cost, block width and time to collect compatible transfers

The existing [Node pool](../../../trillionnium/crates/trnm-pon-node/src/store/mempool.rs)
accepts an atomic local reservation of up to 16 compatible transactions.
We measured when using it helps. Each experiment adds one Rust test to a
private export of the [original suite](../../../trillionnium/crates/trnm-pon-node/tests/local_mempool.rs).
Production code, grouping limits, per-transfer checks, the executor and
the work verifier are unchanged. An application must already permit the
whole group to succeed or fail as one local submission. Block producers
have no obligation to preserve the group. No signed command is rewritten.

## Setup and controls

* Both integrations used locked Rust 1.95.0 release builds of native tree
  `a60131473c1c9e2780703eec8b4c58e192b174ce` and the development PNX1 profile.
  Every row starts from a fresh store. Each uses the same already-signed
  256 transfers, one sender and consecutive nonces. Each destination
  and fee is fixed. Width also sets the local pool record capacity.
* The clock runs from just before the first admission to the end of the
  final activation check. It includes cloning, submission, status snapshots,
  batch validation, work, block admission, activation, packet encoding and
  exact ordered transaction comparisons. The subsequent reopen and checks
  of active tip, sender nonce and both balances have a separate clock.
  Signing, prior queueing, network transfer and ten-second waits are excluded.
* The rotations balance each position and every ordered pair of distinct
  neighbors once within rounds. Each test ran with one thread on a shared
  host. In each suite 15 tests passed, none failed and one long pool
  control was ignored. That separate test is covered in the
  [lifecycle run](../native_lifecycle_v1/README.md). Both instrumented
  targets passed strict Clippy.
* The first export came from af10920 and the follow-up from e41783b.
  The first used memory-backed temporary storage. The second used a
  disk-backed temporary directory. A first launcher for the second
  export stopped before building because it read a directory marker
  relative to the checkout. The corrected launcher ran all eight rounds.
  Compare times within each cohort only.

## What changes when the block gets wider

[First cohort](widths.jsonl) has six rotations with one submission per
transaction. Values are medians in milliseconds for 256 transfers. Column
medians need not add up. The two timer regions exclude status snapshot time.

| Width | Total | Submit | Mine through readback | Packet bytes |
|---:|---:|---:|---:|---:|
| 1 | 4526.46 | 173.03 | 4342.23 | 12,725,504 |
| 4 | 1053.06 | 234.15 | 815.57 | 3,219,968 |
| 8 | 728.20 | 338.74 | 387.23 | 1,635,712 |
| 16 | 818.11 | 564.92 | 251.35 | 843,584 |
| 32 | 1211.74 | 1009.62 | 200.50 | 447,520 |
| 64 | 2266.93 | 2072.69 | 192.71 | 249,488 |

A wider block amortizes the 49,188-byte proof. At width 64, submission
consumes most elapsed time. Each call enters the parent reconciliation,
group read and admission path. The stage data do not identify how much
time any one internal operation accounts for.

## Paired local reservations

The [second cohort](groups.jsonl) holds width fixed in each comparison.
Each larger reservation uses the same bytes in the original order. All
32 paired comparisons had lower elapsed time with grouping. The speedup
is the median of eight within-round ratios, computed before rounding.
Every width has the same tip across all runs at that width, including
the first cohort. Local group history differs by design.

| Width | Group | One at a time ms | Grouped ms | Paired speedup | Range |
|---:|---:|---:|---:|---:|---:|
| 8 | 8 | 1957.99 | 908.00 | 2.54× | 1.65–5.90× |
| 16 | 16 | 2116.86 | 429.30 | 4.53× | 3.12–6.81× |
| 32 | 16 | 2405.85 | 337.07 | 6.98× | 4.66–9.03× |
| 64 | 16 | 3351.01 | 324.46 | 10.63× | 9.52–13.01× |

This is a single-machine service-cost comparison for compatible inputs.
It supplies no public transaction rate, effective model throughput or
consensus safety claim. The change in local grouping has **zero** effect
on encoded block bytes at the same width. Arbitrary independent users'
requests must retain their own admission outcomes.

## Arrival cost

For a separate model suppose mutually compatible transfers arrive as
a Poisson process of rate λ. Start a clock with the first transfer.
Submit when the group reaches size g or the deadline T expires. Assume
immediate service and an empty next group. Define Q(k) as the probability
that a Poisson variable of mean λT reaches k. Then

```math
 E[B]=1+\sum_{k=1}^{g-1}Q(k),\qquad
 E[W_{head}]=\frac{E[B]-1}{\lambda},\qquad
 E[W_{item}]=\frac{\sum_{k=1}^{g-1}kQ(k)}{\lambda E[B]}.
```

The size formula sums tail probabilities. Integrating the probability
of exactly k−1 extra arrivals from zero to T gives Q(k)/λ. The head
waits in each such state. Summing the same integrals with weight k counts
total waiting in a group. Dividing expected total by expected batch size
gives the long-run per-transfer mean. The tests separately condition on
the arrival count and use uniform order statistics.

At T = 100 ms and g = 16, ten compatible arrivals/s give a mean size of
about two and a mean wait of 75 ms. At 100 arrivals/s the group fills
only 8.35% of the time. At 500 arrivals/s it is nearly always full and
the mean wait is 15 ms. These are analytical examples. A service would
need explicit admission semantics, deadlines, a distribution of partial
sizes and a measured queue under load.

## Independent repeat and reproduction

The [fresh lifecycle repeat](repeat/summary.json) on e41783b matched all
three ordered packet digests and every non-clock field in the pool and
renewal summaries. The evaluation completion bytes matched exactly. The
[executable digests](repeat/digests.json) agree except for the evaluation
binary. Its CLI path is supplied at build time. The cause of the binary
difference has not been isolated. The pool loop ran at 39.25 admissions
per elapsed second here and 245.34 in the earlier run. Storage medium,
order and concurrent load differed. A causal estimate from this comparison
would be unwarranted.

Run `bash scripts/experiments/native_batch_v1/run.sh` from a clean Linux
checkout as an ordinary user. This retains fresh rotated logs and counters
in the printed directory. Choose an appropriate private temporary volume.
The two tests run consecutively there. To check the committed observations
without a new build, use Python 3.11 or later from this directory.

```sh
python3 -OB repeat_check.py
python3 -OB test_analyze.py
python3 -OB analyze.py
python3 -OB test_fill.py
python3 -OB fill.py
```
