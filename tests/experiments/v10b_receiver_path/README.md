# Which observed delays could a faster reader change remove?

Two 1.15 s runs still have **53 and 47 late blocks** in a model
that assigns zero time to all ten receiver changes. In run 5 at
1.30 s, removing all change time gets the block delay below 6 s.
Even then the recorded order of historical replies cannot meet a
one-second budget. The ten handoffs are not the only constraint.

## Frozen trace comparison

Use the [eight measured services](../v10b_double_receipts/README.md).
Keep every producer readiness timestamp, historical demand time,
reply service duration, response order and all other service charges
fixed. Preserve the observed nonnegative gap from the later of block
availability and previous receiver completion through actual receiver
dispatch. Dispatch of historical replies is immediate once available,
due and next in the recorded order. These assumptions allow a
conditional comparison without a claim about a new implementation.
In particular, CPU contention can change in a real run.

| Run | Period s | Blocks | Original late | Free restoration | Free open | Free entire change | Free entire peak s |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 1.15 | 80 | 0 | 0 | 0 | 0 | 2.034 |
| 1 | 1.15 | 160 | 63 | 63 | 61 | 53 | 12.180 |
| 2 | 1.30 | 160 | 9 | 3 | 0 | 0 | 3.085 |
| 3 | 1.45 | 160 | 0 | 0 | 0 | 0 | 2.432 |
| 4 | 1.45 | 160 | 0 | 0 | 0 | 0 | 2.425 |
| 5 | 1.30 | 160 | 44 | 43 | 42 | 0 | 4.200 |
| 6 | 1.15 | 160 | 58 | 58 | 58 | 47 | 9.573 |
| 7 | 1.15 | 80 | 0 | 0 | 0 | 0 | 2.041 |

Restoration begins when the successor is open and extends through
reconstruction of omitted history. Open
itself is measured from the prepared backup to the opened handle.
The entire change is from entering the handoff through releasing
the old handle. Its parts include checkpoint preparation, backup,
open, restoration, confirmation and retirement. Freeing the whole
interval is an optimistic mathematical limit. None of these checks
were omitted from any native measurement.

At 1.30 s, reducing every handoff duration by a common fraction
requires at least 791,969,334 / 7,724,441,952 (10.253%) in run 2 and
5,593,102,704 / 8,365,399,815 (66.860%) in run 5 for block delivery
alone. Both exact witnesses extend from heights 231 to 279. The
binding condition remains independently failed in runs 1, 2, 5 and 6.
At 1.15 s in run 1, the subinterval from height 215 to 236 alone needs
3,944,703,403 ns saved against just 3,891,076,942 ns available.

## Why the interval calculation is exact for this model

Let rᵢ be producer readiness, Fᵢ the measured receiver completion and
wᵢ the charge Fᵢ − max(rᵢ,Fᵢ₋₁). The first block is ready after startup.
Let aᵢ be a chosen handoff suffix charge or a subinterval of it.
The historical answer transfer occurs before that handoff. For a common
saved fraction x between zero and one the new finish is

    fᵢ = max(rᵢ, fᵢ₋₁) + wᵢ − x aᵢ.

Expansion gives the maximum over every k ≤ i of rₖ plus the sum of
wⱼ − x aⱼ from k through i. For a deadline Dᵢ every such interval
must therefore save at least rₖ + Σwⱼ − Dᵢ. A positive need exceeding
Σaⱼ proves infeasibility. Otherwise the maximum of zero and the
positive ratios need/Σaⱼ is necessary and sufficient. The program
checks each candidate fraction with a forward replay.

For historical answers, work backwards through the recorded delivery
order. A reply must finish by the earlier of its own deadline and
the latest permissible start of its successor. Subtract its measured
duration to obtain its own latest start. If this precedes demand,
the order is infeasible. Otherwise the release from the producing
receiver step must be no later than that start. It occurs at a fixed
offset from max(rᵢ,fᵢ₋₁). Subtract the offset. The result must admit
rᵢ and becomes another upper bound on fᵢ₋₁. These conditions suffice
by running each reply as soon as its demand, release and predecessor
allow. No reordering or preemption is assumed.

In run 5 the observed 8 s request for origin 276 preceded the 6 s
request for origin 277. At the one-second budget their fixed order
requires a start at least 95,948,855 ns before demand. This only rules
out the recorded order with the stated assumptions. It does not imply
all schedulers fail. Qualification remains HOLD_NO_GO.

Run `python3 -B test_path.py` and compare
`python3 -B receiver.py` with `report.json`. Tests include 432
small ordered cases, exact rational grid checks and all measured
schedules at four distinct saved fractions.
