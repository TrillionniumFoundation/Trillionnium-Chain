# Is the recorded reply order necessary?

In trial 5 the recorded order fails even if every handoff takes zero time.
Allowing an independent serial responder to change order removes that
constraint. Reducing the handoff charge by exactly 1,864,367,568 /
2,788,466,605 (about 66.860%) suffices **in a frozen service model**.
The producer still misses its separate one-second binding target four
times. These schedules have not been deployed.

## Exact bounds for these traces

Use the [receiver path](../v10b_receiver_path/README.md) with its measured
release, charge and handoff duration at every height. An old answer becomes
available at the measured offset from the new start of its receiver step,
before any discount on that step. Keep original answer demand times,
nonpreemptive service durations, producer availability and a six-second
block budget. The objective is the smallest common fraction of each
handoff charge that must be removed to satisfy every block and historical
answer deadline. Check both 250 ms and 1 s from demand. Both give the
same result on each row.

| Trial | Period s | Blocks | Demand inversions | Recorded order | Best serial order | Producer binding misses |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 1.15 | 80 | 0 | 0 | 0 | 0 |
| 1 | 1.15 | 160 | 48 | infeasible | infeasible | 4 |
| 2 | 1.30 | 160 | 0 | 10.253% | 10.253% | 1 |
| 3 | 1.45 | 160 | 0 | 0 | 0 | 0 |
| 4 | 1.45 | 160 | 0 | 0 | 0 | 0 |
| 5 | 1.30 | 160 | 27 | infeasible | 66.860% | 4 |
| 6 | 1.15 | 160 | 42 | infeasible | infeasible | 3 |
| 7 | 1.15 | 80 | 0 | 0 | 0 | 0 |

For a necessary condition, remove every other job from the responder
for each answer in turn. Its release and demand must individually permit
completion before its deadline. This relaxation preserves block work.
Intersect all resulting upper bounds on receiver completions with the
block deadlines. By the interval expansion in the linked study, the
largest required saving ratio is an exact lower bound on the objective.
An impossible block alone rules out any reply policy for trials 1 and 6.

For sufficiency, replay nonpreemptive schedules at that lower bound.
One enforces global demand order, possibly idling. Another picks the
earliest demand among available jobs at each decision and advances to
the next release only if idle. Both meet every deadline for each finite
lower bound on these traces. In trial 5 a demand inversion spans
1,193,106,182 ns. The second policy changes 54 response positions.
The offline bound does not require the online scheduler to know future
jobs, but selecting the discount itself uses the completed trace.

This proof applies only where a constructive witness matches the bound.
The 108 small comparisons enumerate every permutation of three jobs
and include cases where singleton bounds miss shared responder load.
Those cases remain unresolved by the lower bound alone. CPU sharing,
different release offsets, contention during reordering, active replies
and producer service require new measurements. Qualification remains
HOLD_NO_GO.

Run `python3 -B test_order.py` from this directory. Compare
`python3 -B order.py` byte for byte with `report.json`.
