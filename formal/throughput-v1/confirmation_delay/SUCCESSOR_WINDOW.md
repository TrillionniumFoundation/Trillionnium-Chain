# Bounding successor milestones on one retained development branch

[successor_window.py](successor_window.py) supplies a finite arithmetic
subproblem of the [receipt-delay calculation](README.md). It uses the installed
[development constants](../../../config/pon/devnet-v1.json) and the periodic
[integer retarget and work functions](../../../trillionnium/crates/trnm-pon-node/src/consensus.rs).
No consensus packet, clock sample, chain selection, settlement, user action or
production parameter is created by this calculation.

From the directory containing this file run the following commands.

```sh
python3 -B -m unittest -v test_successor_window
python3 -B - <<'PY'
from successor_window import project, crossing, observe_clock
prefix = [500 + 5 * i for i in range(17)] + [580 + 15 * i for i in range(1, 15)]
future = [(766, 850)] + [(900 + 5 * i,) * 2 for i in range(22)]
rows = project(prefix, future)
print(crossing(rows, 30))
print(observe_clock(rows[31], 700))
PY
```

Here the inclusion has height 30. The first arithmetic crossing cannot be
earlier than height 38, and must have occurred by 41 if the assumed branch
reaches it. The future-time check at height 31 and observer second 700 is
undetermined. These are synthetic timestamp constraints. They cannot certify
an accepted block. The tests also enumerate 4,096 complete combinations of
two possible timestamps per height around the first two retarget boundaries.

## Inputs and conclusions

Give exact integer timestamps from genesis through the inclusion, plus a
closed interval for every following header through a finite horizon. The
caller must establish all of the following premises for any actual application.

* The inclusion is already fully verified. The timestamps are for the same
  valid, retained, consecutive ancestry with no missing heights. The installed
  profile and initial target are unchanged throughout.
* Every realized successor second lies inside its stated interval. The
  analyses of real availability, delivery, persistence and clock bounds
  require independent evidence. This calculation never treats header seconds
  as elapsed service or work time.
* All applicable native checks still run on the actual branch and query.
  A usable observation requires an active view and an eligible current clock
  at the recipient. A changed branch needs a new calculation.

For an inclusion at height b, `earliest_not_excluded` is an absolute height
below which the joint depth and work requirement cannot be satisfied under
the premises. A missing value excludes it throughout this horizon.
`sufficient_if_retained` gives an absolute height by which those arithmetic
requirements are certain under the same premises, conditional on reaching
that height. A missing value leaves sufficiency unresolved. Neither endpoint
asserts feasibility or the actual moment of a receipt. If no eligible history
satisfies the input constraints the implication is vacuous. An empty
median-adjusted interval raises an error.

## Proof of the enclosure

Initialize the target at the limit 2^255−1 and count no genesis work. At
height h use the last min(h,11) timestamps and the sorted element of index
floor(min(h,11)/2), with zero-based indexing. This upper median is monotone
in every input. Thus the realized timestamp must be at least one more than
the upper median of the prior lower bounds. Taking the larger of that and
the supplied lower bound is safe. Leave the supplied upper bound in place.

Outside a multiple of 16, copy the target interval. At a boundary, subtract
the seconds at h−16 from those at h−1. A lower bound subtracts the earliest
header's upper endpoint from the parent's lower endpoint. Reverse the
endpoint choices for the upper bound. Clamp each difference to [38,600].
This is equivalent to the native saturating subtraction, positive minimum
and clamp since 38 is positive. For each endpoint pair take the parent
target times the clamped span divided by 150, rounding down, and clamp the
result to [1,2^255−1]. Both factors are positive, so the result is monotone
in each. This proves by induction that each derived target band contains the
realized target. No independence is required. Lost correlations can widen
the bounds.

The contribution floor(2^256/(T+1)) is nonincreasing in T, so exchange
endpoints before summing contributions. A u64 count of contributions each
at most 2^255 fits the native 512-bit accumulator. Inclusion work and its
cumulative value are exact. Compare the cumulative bands to the cumulative
value at b plus six times that block's contribution. This excludes the
inclusion block from the increment. Only consider h at least b+6. Until
the first upper crossing, one of the two conditions must fail. At the first
lower crossing and every later retained height, both must hold. With point
intervals all arithmetic endpoints coincide. Summing the lower contributions
after b also supplies a lower progress curve indexed by height. A guaranteed
mapping from elapsed ticks to serviceable consecutive heights would still be
needed to use that curve in a real delay bound.

For a current view the future-skew predicate for all non-genesis headers
requires an observer second at least max(0, max(timestamp)−120). Running
maxima preserve both endpoints. The observer is certainly too early below
the lower endpoint, certainly covers this predicate at or above the upper
endpoint, and otherwise may require exact timestamps. This statement only
concerns that one read. It cannot establish clock synchronization, the
original admission times, availability or the continued retention of the view.

## Scoped scheduling implication

A single-writer observation experiment that knows its validator cannot be
ahead of height h may defer a positive confirmation query whose earliest
height is greater than h. Preserve the original pending batch and all initial
membership checks. At the earliest feasible observation issue the normal
native query and recheck all rows. Retain every unconfirmed batch. Deferral
does not supply a result, and it changes the schedule of early observations.
Do not apply this argument to monitoring revocations, departures, faults or
tip changes. A remote owner with an independent head can already have reached
a greater height. A local production counter is insufficient for this premise.
