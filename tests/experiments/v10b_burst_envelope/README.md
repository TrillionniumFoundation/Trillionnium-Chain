# Which observed bursts can follow one another?

This experiment reuses twelve quarter-core trials from [retained stream](../v10b_retained_stream).
It tests a conditional statement about an infinite, fixed-cost replay with arbitrary
switches. It does not collect WAN timings, estimate the distribution of unseen costs,
or authorize an admission policy. Status remains HOLD_NO_GO.

Each aligned block retains both stage costs in their original order. Split each
80-job observation into blocks of 80, 16 or 1. Apply the same decomposition to both
trials originally paced at 1 s, then to all six per initial prefix, including the
250 ms and 1.5 s trials. The observer derives the two costs from actual elapsed
spans after subtracting waiting for the schedule and upstream readiness. They already
include local contention and handover where it was incurred. Pairing is important.
The model permits any block to follow any other including itself, with no reset.
It grants the ten-second lead only once. It may allow sequences a real system would
never produce and omits costs outside the observed menu.

## Exact bound in integer nanoseconds

Job i is requested at T(i) = L + iP. Its production time is x(i), and y(i)
includes reader service. Initial reader release B is the largest observed startup
duration in the panel. With a bounded additional handoff h(i) in [0,H], define

    R(i) = max(T(i), R(i-1)) + x(i)
    C(i) = max(C(i-1), R(i)+h(i)) + y(i)
    R(-1) = 0, C(-1) = B

The metric is max(C(i) - T(i)). Requests keep their scheduled times. A separate
test compares B to D. Increasing any h can only increase the completion times,
so constant H is exact for this box. The delay represents an extra nonqueuing
hop without extra serialization or resource consumption.

* If any word of length n has either stage total above nP, its repetition makes
  lateness unbounded. Repeated work in that stage alone grows faster than the clock.
* Otherwise expand the recurrence into paths ending at i. The startup path is
  B plus the reader prefix. Each other path starts at T(j), visits producers
  j through k inclusive, takes H once, then visits readers k through i inclusive.
  Subtract T(i). The stage change charges **both** services at k.
* A whole interior word containing none of j, k or i and lying on a single
  stage can be deleted. Its cost minus nP is nonpositive, so the resulting path
  has at least as much lateness. Any prefix before the word containing j can be
  dropped by translating both target times equally. For a startup path, all
  complete words before the last are removable. These deletions preserve legal
  sequences because switches are unrestricted. Thus at most three words attain
  the supremum, even when lengths differ and stage utilization is exactly one.
  Constrained switching or state-dependent costs would require a separate proof.

Only two boundary maxima need to be propagated. For a fixed suffix each output
is a maximum of a term using just the previous producer, a term using just the
previous reader, and terms from new releases. Each predecessor can keep its own
maximizing history. The code replays one concrete winning history. In the small
three-word regression, pairs reach 15 while a,c,b reaches 16 at job 8 (zero based).

The objective is nonincreasing in P by the same path expansion. An upper search
limit equal to the largest individual stage cost removes all positive increments
from additional jobs on each stage. The turning job and initial reader intercept
can no longer be improved by raising P, and any job can occur in the first word.
If H=0 is feasible, the maximum H is D minus the worst latency with B=0.
For B=0 the startup term is dominated by a producer path from the first job.
For B>0 the inherited path is independent of H. The checker verifies the exact
delay boundary and first failing nanosecond, and the period predecessor.

## Results

All times below are seconds. The 6 s deadline for ongoing service is measured from
scheduled request. The startup gate is separate. A dash denotes unbounded live
delay at P=1. These are replay bounds, not observed rates of the implementation.

| Prefix | Input pace | Block size | Stability floor | Smallest live P | Worst at P=1 |
|---:|---|---:|---:|---:|---:|
| 115 | 1 | 80 | 0.858577186 | 0.871784403 | 3.508477601 |
| 115 | 1 | 16 | 1.073926810 | 1.073926810 | — |
| 120 | 1 | 80 | 0.667011793 | 0.667011793 | 2.502973515 |
| 120 | 1 | 16 | 0.894018026 | 0.894018026 | 2.502973515 |
| 120 | 1 | 1 | 1.689263466 | 1.689263466 | — |
| 120 | mixed | 80 | 0.993108551 | 1.234590919 | 12.863668667 |
| 120 | mixed | 16 | 1.386449604 | 1.386449604 | — |

The 115 one-second pair already misses startup at 7.079781433 s. The corresponding
120 pair passes startup at 3.610604519 s and leaves 3.497026485 s of extra hop
budget for blocks of 16 or 80 with P=1. Switching between all six 80-job words
can increase the maximum from 11.833242462 s under individual repetition to
12.863668667 s on live-6, live-5, live-6 at job 192. An average utilization
below one alone cannot justify six-second service. Finer blocks remove some
observed correlations. That changes which histories must be admitted.

Run with Python 3.11+ from this directory.

    python3 -B test_switch.py
    python3 -B menu.py | cmp - summary.json

The tests use an independent finite-state queue closure for 4,560 cases and
enumerate period and delay endpoints. Reproduction requires the sibling receipts.
