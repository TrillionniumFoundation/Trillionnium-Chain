# How long would a customer wait for six successors?

**An empty system accepting a uniform 23.68 transfers/s cannot fill 74 blocks of 256 by second 740.** It has received 17,523 or 17,524 customer transfers by then. Only 68 complete groups fit. The remaining six slots allow included transfers to gain six successors, while another 1,420 or 1,421 customers arrive. By second 800, 1,536 requests are still unassigned under the full-group policy.

This is a [conditional calendar](PLAN.md) using the same loading patterns as the [sparse observer](../v10b_wall_confirmations/query.py) and [interior fill](../v10b_continuous_batches/dense.py). Those callers generate fixture transfers internally. Neither one supplies customer arrival times. This analysis counts hypothetical receipts at a local FIFO and a positive local reply. No clock sample is reinterpreted as a customer's submission. It adds no native measurements or qualification. Status remains HOLD_NO_GO.

## Keep the customer and block clocks separate

Use nominal intake cuts Dⱼ = 10j seconds relative to a prepared prefix, starting at j = 1. A receipt exactly at a cut qualifies. A late producer may only draw from that frozen set. The signed time increases by 10j from the prefix and the development allowance is 120 seconds. With the specified unit-rate relative clock the floor of elapsed seconds must be at least 10j − 120. The producer also waits until Dⱼ. Their maximum is Dⱼ. This plan rules out earlier work even when a header might already be time-eligible. Neither the 120 seconds nor the signed timestamps alone impose a 60-second physical delay under other calendars.

The [source check](fixture_check.py) regenerates and pins both observers, including their 128-height prefix, loading rule, elapsed time arguments and checks for depth **and** work. In this fixture each successor contributes two units, so six successors give 12 required units. Retain all checks. An assignment to j can use a successful local reply at j+6 only if the packet, activation, current read and all other conditions hold. For receipt a, assignment j and reply F set

    W = Dⱼ − a
    F − a = W + 60 + Hⱼ₊₆

H is the elapsed work and delay from the sixth successor's nominal cut through that local reply. The example envelope 0 ≤ H ≤ 6 is an **additional hypothesis** on every such reply. The six-second block target alone says nothing about a later customer reply. Zero is an optimistic bound. Without an upper bound on H, the calendar gives no upper bound on elapsed confirmation. Add any delay before the local queue and after this read separately. The quantity here excludes network return, finality, model quality, external use and payment.

## Capacity and the last six slots

Let k consecutive opportunities be followed by e closed slots. Each opportunity serves at most B = 256. The slot duration is t = 10 seconds. Repeat the pattern every P = (k+e)t. With sufficient demand and all fixed opportunities usable, the calendar ceiling is C = kB/P. Every admitted item matures six slots later in the ideal pipeline. The following rates use **nominal slot time**. Startup, execution beyond the final cut and shutdown are extra.

| Service | Intake through | Slots observed | Maximum assigned | With six successors in horizon | Nominal rate |
|---|---:|---:|---:|---:|---:|
| 10 open, 6 closed, five cycles | 800 s | 80 | 12,800 | 12,800 | 16/s |
| 74 open, 6 closed | 800 s | 80 | 18,944 | 18,944 | 23.68/s |
| 80 open, then close intake and drain | 800 s | 86 | 20,480 | 20,480 | 23.81395/s over 860 s |
| 80 open, 6 closed, customers keep arriving | 860 s | 86 | 20,480 | 20,480 | 23.81395/s sustained ceiling |
| Every slot open, first 80 observed | 800 s | 80 | 20,480 | 18,944 | 25.6/s assignment, 23.68/s mature so far |

The first two shapes follow the development callers. The last three are mathematical contrasts. An uninterrupted stream can keep the next six slots loaded while older items mature. At full load that leaves 1,536 assigned but short of successors at every cut after the initial fill. A finite 80-block service cannot claim all 20,480 replies at second 800. Even with six more slots at second 860 the last 256 replies can still be in progress until second 866 if H reaches six. Allowing H through that last deadline gives 20,480/866 ≈ 23.65 per elapsed second before other costs.

For a single aggregate regular stream use aₙ = (n−θ)/r, n ≥ 1 and 0 ≤ θ < 1. Thus A(x) = floor(rx+θ) counts receipts in (0,x]. For r > C, the number waiting after u periods is at least floor(ruP) − ukB, which diverges. At 25.6/s the three repeated shapes with six closed slots accumulate at least 7,680 per 800 s, 1,536 per 800 s and 1,536 per 860 s respectively. Closing intake at second 800 removes the final 1,536 offered arrivals from the last experiment, changing the workload. No request is dropped from a stated intake window.

## What fits from cold

**Full** dispatches exactly 256 when available and otherwise skips that opportunity. **Partial** dispatches up to 256 and would require a different application workload. The native fixtures always construct 256 on a loaded block. Both queue policies below are analytical. The first three rows use each repeating shape's capacity. Counts span every arrival phase.

| Shape and offered rate | Received | Partial assigned | Full assigned | Full still waiting | Opening stock for all slots full |
|---|---:|---:|---:|---:|---:|
| 10/16 × 5 at 16 | 12,800 | 11,840 | 11,776 | 1,024 | 960 |
| 74/80 at 23.68 | 18,944 | 17,523–17,524 | 17,408 | 1,536 | 1,420–1,421 |
| 80/86 at 1024/43 | 20,480 | 19,051–19,052 | 18,944 | 1,536 | 1,428–1,429 |
| 80 then stop at 800 s, 25.6 | 20,480 | 20,480 | 20,480 | 0 | 0 |
| 80/86 continuing at 25.6 | 22,016 | 20,480 | 20,480 | 1,536 | 0 |
| All 80 open at 25.6 | 20,480 | 20,480 | 20,480 | 0 | 0 |

Opening inventory precedes the customer window. Its age is unknown. It cannot be counted as new intake. Write Lⱼ for cumulative opportunities by j and truncate A at the intake cutoff. The least inventory allowing every batch to be full is max(0, maxⱼ(BLⱼ − A(Dⱼ))). Necessity follows at every prefix. Sufficiency follows by serving B from the available inventory at each open cut. Even if later cuts have spare capacity they cannot fill a missed earlier one.

These metrics apply to customers assigned slots. For the cold full 74/80 case, 17,152 have replies by second 800 under the entire H envelope and at most 17,408 can have replies by then. At second 806 all 17,408 must have replies if the hypothesis holds. The remaining 1,536 need later open slots and successors. A strict policy can leave a partial group waiting indefinitely once intake ends. At 1024/43 per second with intake closed after 800 seconds, 107 or 108 requests remain even if later opportunities are offered without any further arrivals.

## A wait bound for continuing traffic

For 0 < r ≤ C, a partial queue starting empty is bounded. Pick a receipt and the last open cut s at which no work remained before it arrived, or use s = 0. If p open opportunities intervene before its assigned cut, each must serve B. At least pB+1 receipts occurred after s through this customer, giving a−s > pB/r by the regular arrival count. The (p+1)st opportunity is no later than

    s + t [p+1 + e(1+floor(p/k))].

There is at most one closed run before the first opportunity and one more per k further opportunities. Subtract the arrival lower bound and use B/r ≥ t(1+e/k). This gives W < t(e+1). The customer must eventually be served because it has finite rank and there are infinitely many opportunities. Newer arrivals cannot pass it.

For full groups, apply the same proof to the stream of group-ending receipts a_B, a_2B, … with unit batch capacity and rate r/B. The first receipt in each group waits another (B−1)/r for assembly. Thus W < t(e+1) + (B−1)/r under full service. The extra term requires continuing arrivals. These bounds and the 60+H term are additive. At exact capacity there is no spare capacity for a persistent loss of slots.

### Sharper at capacity

Let N = kB, r = C, and q be the number waiting at the first period boundary. The first open run takes all available items or complete groups by each cut because at most B arrive per tick. Thus q is N − A(kt) for partial service and N − B floor(A(kt)/B) for full service. The same arrival increments repeat each period. This q covers every subsequent prefix deficit, so every opportunity is full and q recurs. In the next period the oldest rank served at j is N−q+(j−1)B+1, hence its wait is

    t + (q + θ − 1)/r − (j−1)(B/r − t).

The largest wait occurs at j = 1. [The exact calculation](client_calendar.py) takes all customers arriving in period two, including those served in period three, and counts deadlines from their own receipt. The table gives suprema across phases and H, plus the inclusive number of full-service customers reaching individual deadlines across both extremes. One period of 10/16 is 160 seconds.

| Period | Customers | Partial reply sup, s | Full reply sup, s | Full by 120 s | Full by 136 s |
|---|---:|---:|---:|---:|---:|
| 10/16 | 2,560 | 136 | 140 | 1,920–2,179 | 2,496–2,560 |
| 74/80 | 18,944 | 136 | 140 + 32/37 | 13,928–15,836 | 18,538–18,944 |
| 80/86 | 20,480 | 136 | 140.5 | 15,181–17,244 | 20,102–20,480 |
| 80/80 continuing | 20,480 | 76 | 76 | 20,480 | 20,480 |

The 120 s customer deadline here is only a comparison value. It does not follow from the development tolerance. Six seconds from receipt is impossible for every row under the stated plan. Moving from 10/16 to 74/80 raises nominal throughput 48% but leaves the same six-slot gap. It does not improve the worst full-group customer wait at the new capacity.

## Uniform households can coincide

The [extension](HOUSEHOLDS.md) separates an aggregate regular stream from K separate households with individually regular arrivals. For rates rᵢ summing to r, any interval of length x > 0 contains strictly fewer than rx+K and strictly more than rx−K arrivals. The same intervening-slot proof gives W < t(e+1)+(K−1)/r under partial service. For full groups, take the last cut before a group-ending receipt after which there were fewer than B waiting. Each intervening gate served B, so the ending receipt needs at least pB+1 new arrivals after that cut. For B ≥ 2 allow another (B−2+K)/r from a group's first receipt, enough for B−1 more by the strict lower count. Overload still diverges for r > C.

There is a tighter result for **equal rates and partial service**. Just before dispatch at time x, the backlog including all arrivals tied at x is the maximum, over s = 0 and previous open cuts, of arrivals in (s,x] less B per open cut strictly between s and x. This follows by unrolling the positive part in the FIFO recurrence. Each such interval contains at most K ceil((x−s)r/K) customers. All these upper counts are attained simultaneously if every household has a receipt at x. Choose the last tied customer. Its FIFO position dominates every other phase placement at x, hence the latest assignment is found by sweeping common phases. This argument needs a work-conserving partial queue. Full groups may wait for later arrivals.

At r = C choose K dividing N. A common phase has A(x) = K floor(rx/K+θ). The repeating partial backlog is the maximum prefix deficit above over one period. Unrolling the service recurrence gives that deficit after the first period since there are exactly N arrivals and N slots for individual customers. For full service round the deficit up to a multiple of B, equivalently count complete groups at each cut. The next period then dispatches every opportunity at B. The oldest served rank n now arrives at (ceil(n/K)−θ)K/r. The [household calculation](households.py) checks each j and phase interval.

| Uniform households at a common phase | Partial reply sup with 6 empty slots | Partial reply sup with all slots open |
|---|---:|---:|
| 1 | 136 s | 76 s |
| 16 | 136 s | 76 s |
| 256 | 136 s | 76 s |
| 512 | 146 s | 86 s |

For example, 512 households receiving at the same instant 1 ms after the open run ends need two gates. In each of the three repeating six-empty calendars the last of these customers waits 79.999 s to its cut, then 60 s plus the reply lag. The finite queue tests reproduce that case. There is no independence or measured population assumption.

## Reproduction and output

Run with Python 3.11+ in this directory. The first three commands use only this directory. The final command needs the two earlier caller generators and their experiment dependencies as siblings.

~~~sh
python3 -B -m unittest -v test_calendar test_households
python3 -B client_calendar.py
python3 -B households.py
python3 -B fixture_check.py
~~~

For phase θ the only assignment changes occur when rDⱼ+θ crosses an integer. Include each tie in the interval to its right. For fixed ranks, customer ages increase linearly within each interval. With deadline d and lag H the first timely rank at j is ceil(r(Dⱼ₊₆ + H − d)+θ). This count uses the left endpoint for the best case and the left-hand limit at the right endpoint for the worst. Ceil is left-continuous so substitution at that right endpoint is exact. The endpoints are rational and the supremum of an age need not be attained.

[The calendar](calendar.json) stores exact fractions as strings. Finite limits on offered, included (assigned), waiting, full groups and inventory span all phases. The at_end_min and at_end_optimistic fields count replies by the nominal end at lag six and zero. The latter also counts replies by end plus six under the envelope. needs_successors counts only assigned ranks lacking six more scheduled slots in the horizon. max_cut_wait_s covers assigned customers only. The stationary hits bounds include all period-two arrivals. [The household table](households.json) reports synchronized extrema and the separate general bound on W.

[Direct tests](test_calendar.py) independently enqueue each receipt on integer ticks, check 3,240 small service traces, brute-force initial stock, enumerate all small rate phase crossings and their interiors, and replay the larger rank assignments at three offsets. [Household tests](test_households.py) compare 1,566 equal-rate and 2,592 mixed-rate queues plus the 512-household examples. All tests are deterministic. No source change, clock qualification, CPU, storage or public service measurement is implied.
