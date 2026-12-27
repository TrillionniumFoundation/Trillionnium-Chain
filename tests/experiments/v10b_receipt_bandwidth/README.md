# What bandwidth can still meet the original demand time?

For the two 1.15 s worker trials, after actual local checking and with a
further 100 ms one-way delay, a 250 ms budget requires at least
**27,622,605 and 29,453,305 bit/s**. At 16 Mbit/s, ideal earliest-deadline
transmission still misses 9 and 12 of the 100 deadlines respectively.
At a one-second budget the same two traces need less than 4.6 Mbit/s.
No physical link ran in this calculation.

## Timing assumptions

Use [all eight historical receipt traces](../v10b_pinned_delivery/README.md)
as measured, 100 requests each, with 25,811,700 serialized response bytes
per stream. Each job has original demand time D, size s bytes and
availability A. Earliest send time is r = max(D,A), independent of how
long the client has already waited. Latest completion at the transmitter
is d = D + budget − one-way delay. A finite link cannot meet a positive
payload when r ≥ d. No early pushes or reuse across clients.

* `at_receipt` sets A to the recorded start of ownership transfer. This
  is an optimistic alternative where the separate transmitter can already
  read the native payload. It ignores dispatch and in-process delivery.
* `after_read` sets A to actual completion of the local copy, digest and
  byte comparison. All delay before this completion remains charged.

In both cases the calculation assumes a dedicated, lossless link and a
fixed extra propagation delay per payload. No protocol framing, new CPU,
ingress, retries, congestion, authentication or interference with local
read work is included. This is a conditional calculation over replayed
events. The result cannot certify a WAN operator.

## Minimum whole bit/s after the actual local read

Columns give the budget and propagation in ms. A dash means some
positive payload already has no transmission time, even at unbounded
finite rates. The complete [results](report.json) retain the witness
intervals, indices, bytes and service outcomes for both availability
assumptions and the [planned fixed rates](PLAN.md).

| Run | Arm | Spacing ms | 250 / 0 | 250 / 100 | 1000 / 0 | 1000 / 100 |
|---|---|---:|---:|---:|---:|---:|
| 0 | inline | 1000 | — | — | — | — |
| 1 | worker | 1000 | 16,526,501 | 33,223,229 | 4,594,435 | 4,725,872 |
| 2 | worker | 1150 | 16,551,891 | 27,622,605 | 4,349,396 | 4,591,244 |
| 3 | inline | 1150 | — | — | — | — |
| 4 | inline | 1150 | — | — | 13,897,675 | 22,775,623 |
| 5 | worker | 1150 | 16,524,914 | 29,453,305 | 4,130,212 | 4,589,166 |
| 6 | worker | 1000 | — | — | — | — |
| 7 | inline | 1000 | — | — | — | — |

The limiting interval in run 2 at 250 / 100 contains two jobs.
In run 5 it contains just one. In run 3 all four targets would be
feasible at finite rates with instantaneous access to generated receipts.
Once the real local delivery has been charged, all four become impossible.
In runs 0, 6 and 7 even the optimistic access time is too late.

## Why the interval calculation is exact under this model

Let w = 8 × 10⁹ × s for times in ns. For each interval [a,b] add w for
every job with r ≥ a and d ≤ b. All of that work belongs inside the
interval. Its sum divided by b−a bounds the necessary rate from below.
A nonempty constraint can be tightened by moving a to the earliest
included release and b to the latest included deadline. Only release
and deadline endpoints need enumeration.

Allow interruption at arbitrary instants and always transmit available
work in order of earliest deadline. If a deadline b is missed, consider
the last busy interval ending at b during which the link continuously
transmitted jobs due by b. At its left boundary there was no unfinished
earlier arrival due by b. Such a job would have had priority and
continued the interval farther left. Thus the jobs inside this constraint
need more work than the interval can transmit. This contradicts the
bound. The maximum ceiling over those finite ratios is therefore necessary
and sufficient for integer bit/s. [Implementation](reservation.py) also
replays the exact integer-scaled event queue at that rate and one bit/s
below it, with no floating-point timestamps.

In the finite archived cases with an attainable bound, uninterrupted
earliest-deadline service after local read also meets that same rate.
That equality is specific to these arrivals. [Independent sweeps](slots.py)
enumerate 4,560 workloads, with 1,860 unusable windows and 2,700 finite
rates. At 70 of those minimum rates the uninterrupted rule misses a
deadline. The sweep checks 13,680 yes/no results against a separate
integer byte-slot search. With integral endpoints and integral bytes per
tick, available slots can be assigned a byte at a time. Any fluid
solution induces a fractional matching from byte demands to their
eligible slots. Integral bipartite flow gives an integral matching.
Including an idle slot while an eligible byte remains cannot help because
that byte can move earlier. These arguments justify the finite check
without making the uninterrupted scheduling problem equivalent.

Run `python3 -B test_link.py`. To regenerate the archive run
`python3 -B windows.py` and compare stdout with `report.json`.
Qualification remains HOLD_NO_GO.
