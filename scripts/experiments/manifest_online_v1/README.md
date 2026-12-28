# Learning a Cell layout from earlier releases

The [primary criterion](design.md) **failed**. Looking only at earlier
releases, the leader beat the best single fixed layout on 3 of the
18 phased sequences. The three wins used one reader and one directory.
Adding readers did not reproduce that benefit. With point and hot demand
alternating, the leader won 18 of 18. It won none under constant hot
or independent regimes. These results do not support turning on general
automatic repacking.

## Evidence and what is known at decision time

The [frozen design](design.md) and [event generator](episodes.py) were
fixed before scoring. The design SHA-256 is
`ac8288e9978277b50fd87e25617648e192a3a0aeb4655bd97af8e5f82ab70c97`.
These are finite simulated release histories using observed application
framing from the [directory experiment](../discovery_cost_v1/README.md).
A reader starts cold and the publisher publishes every group on the
first step. No charge for transferring an old layout between windows
is assumed in the primary comparison.

The [CPU observations](segments.json) cover 12 streams with 1,152 releases
and 891,648 triples, each a count of accesses, publications and misses.
Both CPU implementations share input generation. The first tracks one
dirty bit for each reader and group. The second splits each group's
timeline at writes, including the write step in the new segment, and
counts segments in which that reader requests it. A cold segment needs
exactly one download if at least one such read occurs. Repeated reads
within that segment add no downloads. All input hashes and all ordered
counter hashes matched. The exact integer [scores](scores.json) are
recomputed from those counts. They cover 72 cases and 6,912 choices.

**The additional T4 check is pending.** During the recorded attempts
no eligible allocation was available. This panel has CPU evidence only.
The earlier accelerator checks for [aggregate loads](../manifest_fanout_v1/README.md)
cannot qualify it. The prepared source has SHA-256
`4b6a7f98b4b2667825af678f2a41c43c1103f0cc5b767a16ea4bec13ff643b4e`.
The primary comparison already fails on the CPU record.

At boundary t, the [controller](online.py) sees the configured directory
count, prior cost tables and losses on previous releases. It knows no
current reads, writes or future regimes. It compares the directory fit,
fixed widths six and three, one- and two-period lags and a fit over
the last eight windows. It chooses the method that has paid the fewest
bytes so far. It scores all alternatives after each release. This needs
complete access traces or equivalent counters from each reader. A
deployed publisher does not acquire that information from a manifest.

## Transfer results

Each number below is the largest percentage excess over an oracle that
can choose a different optimal layout for each of 96 releases. The
maximum is taken separately for each column across 18 comparisons.
The preselected criterion above uses a stronger fixed comparator than
a chosen baseline. On these data, width six attained that fixed optimum
in all 72 cases, even when per-release choices could improve on it.

| Regime | Directory fit | Six | Three | Lag 1 | Lag 2 | Last 8 | Leader | All past |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Phased | 26.474 | 7.814 | 49.306 | 8.130 | 16.392 | 9.741 | 8.586 | 9.434 |
| Alternating | 25.574 | 13.487 | 42.668 | 214.604 | 1.330 | 17.260 | 1.788 | 17.260 |
| Hot | 24.744 | 0.007 | 57.002 | 0.272 | 0.533 | 0.272 | 0.272 | 0.272 |
| Independent | 26.310 | 9.435 | 50.423 | 100.196 | 94.219 | 13.305 | 11.904 | 12.697 |

The alternating case is informative. Reacting to the last release
selects a layout for the opposite regime. Following a two-release lag
matches the repeating regime, even though the realized reads change.
The leader chose lag two on 1,586 of the 1,728 alternating decisions.
It did not choose it once on the phased panel. The point-specific
layouts can save little in a long stream dominated in bytes by mixed
and hot reads. The phased leader's net saving relative to the best
fixed choice ranged from −4.24% to +1.51%.

The [sensitivity check](sensitivity.py) is a post-run calculation.
It adds a hypothetical fixed fee per change of the selected partition
without reoptimizing decisions. If B is the fixed optimum, A is the
leader's cost, K is its number of changes and h is a nonnegative
fee, strict improvement requires B − A > hK. With K positive the
break-even fee is (B − A)/K. The smallest positive break-even fee
was 1,382,390/41 bytes on the alternating panel.

| Regime | Changes in 95 transitions | Wins at 0 | 16 KiB | 64 KiB | 128 KiB | 256 KiB | 1 MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Phased | 4–32 | 3 | 3 | 3 | 3 | 3 | 0 |
| Alternating | 82–94 | 18 | 18 | 16 | 15 | 15 | 9 |
| Hot | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| Independent | 1–6 | 0 | 0 | 0 | 0 | 0 | 0 |

These fees are assumptions. Warm cache invalidation, catalog publication,
traffic to recover reader statistics, partial releases and actual service
latency require separate observations. A new grouping is never by itself
an authorized model version.

## Two deterministic checks

Write L(t,i) for the cumulative bytes of strategy i through release t,
and c(t,i) for its bytes during that release. The strategies themselves
can change layouts causally. Let i(t) minimize L(t−1,i) and let M(t)
be the minimum cumulative loss through t, with M(0)=0. At every t,

```math
 M(t)-M(t-1) \ge c(t,i(t+1)).
```

This follows by subtracting M(t−1) from L(t,i(t+1)) and using
L(t−1,i(t+1)) ≥ M(t−1). Summing gives

```math
 \sum_t c(t,i(t)) - M(T)
 \le \sum_t [c(t,i(t))-c(t,i(t+1))].
```

The right side measures how much the current observation changes
the preferred method. It is checked at every prefix. It does not
imply a sublinear bound for arbitrary sequences.

For the one-release lag let x minimize previous cost, y minimize
current cost and D be the edge-wise current minus previous cost.
The previous cost of x is no larger than that of y. Hence the
current excess is at most D(x)−D(y), bounded by the maximum minus
minimum feasible path sums of D. The code computes both by shortest
paths on component boundaries using D and −D. The first period uses
its exact startup excess. All tests use integer comparisons. This
is a data-dependent diagnostic, with no guarantee of small drift.

If the next cost vector is independent of history with the same
distribution each period, conditioning on history leaves any causal
choice with expected cost at least the minimum expected cost of
one fixed layout. Summing and taking expectations preserves this
inequality. The expected cost of the best fixed path selected
after the fact is at most that of the best path in expectation.
Consistent strict savings against that comparator require additional
predictive information or another source of benefit under this model.
The finite independent panel is only an illustration.

## Repeat

After the repository preflight, run these from this directory with
Python 3.11+ and NumPy. The first three commands need no accelerator.

```sh
python3 -OB test_online.py
python3 -OB replay.py
python3 -OB sensitivity.py
python3 -OB build.py > "$NEW_SOURCE"
```

The last command only assembles the standalone T4 source from pinned
public inputs. For a separately collected windows.json, run
`python3 -OB online.py /path/to/windows.json` to compare traces,
counters and scores. Runtime identity and collection evidence also
need independent confirmation.
