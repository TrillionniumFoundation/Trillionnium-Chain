# Scheduling against planned starts and repeated handovers

This experiment derives an exact test for an **assumed periodically repeating pair of cost sequences** and replays the [twelve quota observations](../v10b_quota_handoff/). It keeps the original startup cost and accounts for producer delay. It adds no native measurement. One finite run cannot establish that its costs or storage footprint will repeat indefinitely.

## Clock and measured differences

Job i is requested at Tᵢ = L + iP, with i starting at zero and L = 10 seconds. Let Rᵢ be ready-to-send and Cᵢ application completion. At opening, the producer is free at zero and the reader at B. Taking R₋₁ = 0 and C₋₁ = B, recover two positive sequences

    Aᵢ = Rᵢ − max(Tᵢ,Rᵢ₋₁)
    Wᵢ = Cᵢ − max(Rᵢ,Cᵢ₋₁).

They include scheduler delay and shared CPU contention. The first 16 or 80 positions, including the actual handover, are observed. Under the assumed model the same A,W repeat with period n. We require Cᵢ ≤ Tᵢ + D for **every** i. Startup within D of the original request is an additional separate test. The earlier criterion Cᵢ ≤ Rᵢ + D starts later.

At D = 6 seconds the saturated 100% runs s5 and s6 have 60 and 59 late completions from the planned start compared with 50 and 42 from release. The other ten runs have unchanged late counts. All six 25% runs miss the first planned deadline even at arbitrarily large P because B + W₀ alone exceeds L + D. A longer interval after the first request cannot undo that delay.

| 100% sample | Actual period ms | Smallest one-pass ms | Smallest repeated ms |
|---|---:|---:|---:|
| s1 | 250 | 193.365316 | 230.821305 |
| s2 | 954 | 0 | 212.995232 |
| s5 | 0 | 141.638528 | 214.358402 |
| s6 | 0 | 172.697362 | 243.382393 |
| s9 | 954 | 0 | 132.903340 |
| s10 | 250 | 84.483946 | 157.782769 |

These cutoffs are exact to one integer nanosecond for frozen costs. Their apparent precision does not transfer to hardware. [Full output](result.json) includes the eight-second scenario, each binding constraint, observed delays and the independent opening flag. A zero one-pass period indicates a finite burst. The same schedule can fail on repetition.

## Necessary and sufficient conditions

Write A[j,k] and W[k,i] for inclusive cyclic sums, with absolute indices. Repeated substitution in the two recurrences gives Cᵢ as the maximum of

* the inherited path B + W[0,i], and
* all paths Tⱼ + A[j,k] + W[k,i] for 0 ≤ j ≤ k ≤ i.

Indeed a producer path starts on one scheduled release and accumulates source costs through k. The reader then starts at this release or carries forward its own previous path. At the turn, job k consumes **both** costs. This gives the claimed expression by induction, including i = 0.

For a finite trace one tests all these paths with i < n. For infinite repetition the following finite family is exact.

1. Require both full sums to be at most nP. If one is larger, an arbitrarily long path in that stage eventually violates any finite D.
2. Check B + W[0,i] ≤ L + iP + D for 0 ≤ i < n.
3. For each phase 0 ≤ j < n, check A[j,k] + W[k,i] ≤ (i−j)P + D for 0 ≤ k−j < n and 0 ≤ i−k < n.

Necessity follows because these are actual paths. To see sufficiency, remove n positions from any too-long stage segment, keeping its turn job and at least one cost in each stage. The path excess over its deadline cannot decrease since the removed cost is at most nP. The phases at the join stay fixed. For an inherited path the same shortening applies to the reader suffix. Translate any remaining start j by whole cycles to its first occurrence. The result is one of the tested paths. A violating path would yield a violating member of the finite family.

At distance zero the isolated bounds must hold for any period to exist. Every remaining inequality gives an integer ceiling bound on P. Taking their maximum with zero gives the least period. All finite witnesses for repeated paths end by index 3n−3. When both cycle means fit, three periods therefore also give the exact maximum delay by direct simulation. An independent binary search uses this linear-time predicate. If the isolated tests pass, taking P at least the larger full sum suffices. Each single stage cost is at most P. For any path remove all costs except the turn pair, charging at most P per other position. Handle the inherited path by the analogous argument retaining only W₀.

Cycle means alone are insufficient. With A = (1,1,1,4,4), W = (4,1,1,1,1), B = L = 0 and D = 6, the ceiling of the larger mean is 3. P = 3 suffices in one pass. Across the boundary, the path from j = 3 through k = 4 to i = 5 costs 13, exceeding 2P + D = 12. The least repeating integer period is 4. An initial example in the test development tied its source mean and failed to isolate this distinction. The current example requires the crossing constraint.

## Checks and boundaries

Run from this directory with Python 3.11 or newer and the sibling experiments present.

```sh
python3 -B test_period.py
python3 -B cycles.py
```

[Tests](test_period.py) compare the path calculation with a separate finite-state simulation on 36,288 small scenarios. The independent solver tracks remaining work relative to requests until a miss or an exactly repeated state. All twelve real arrays reconstruct every recorded production and completion time, then the path and three-period solvers independently agree for both budgets. No retiming of actual jobs occurred. Growing databases, evolving cache behavior, backpressure, drift across periods, network delivery, changing operator sets and correlated contention are outside this model. Qualification remains **HOLD_NO_GO**.
