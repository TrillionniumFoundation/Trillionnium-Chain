# Extending the same historical worker from 80 to 160 blocks

**All six long runs met the measured block conditions through block 80.
Four of the six failed by block 160.** Both 1.45 s runs met the block
conditions and all 400 historical response deadlines at 250 ms. This
is a finite local observation using development time.

## Observations in actual execution order

The [plan](PLAN.md) fixes the two short controls, six long runs,
cadences and quota. The [external caller](horizon.py) permits the
already exercised end height 288. The observation path remains the
[historical worker](../v10b_pinned_delivery/README.md). Requests are
due 6 s and 8 s after the original producer response becomes ready.
Every request copies and checks the full serialized historical answer.
Each live interval starts 10 s after receiver replay begins and ends
after both the last application commit and the actual worker drain.

| Run | Blocks | Period s | Worst block s | Above 6 s | Binding above 1 s | Within 250 ms | Within 1 s | Worst read s | Confirmations/s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 80 | 1.15 | 3.935 | 0 | 0 | 100/100 | 100/100 | 0.002 | 128.930 |
| 1 | 160 | 1.15 | 21.684 | 63 | 4 | 121/200 | 124/200 | 15.114 | 125.504 |
| 2 | 160 | 1.30 | 6.792 | 9 | 1 | 200/200 | 200/200 | 0.112 | 119.023 |
| 3 | 160 | 1.45 | 4.047 | 0 | 0 | 200/200 | 200/200 | 0.001 | 107.207 |
| 4 | 160 | 1.45 | 4.143 | 0 | 0 | 200/200 | 200/200 | 0.001 | 107.208 |
| 5 | 160 | 1.30 | 11.593 | 44 | 4 | 157/200 | 163/200 | 4.702 | 118.459 |
| 6 | 160 | 1.15 | 18.102 | 58 | 3 | 127/200 | 131/200 | 11.397 | 128.116 |
| 7 | 80 | 1.15 | 3.365 | 0 | 0 | 100/100 | 100/100 | 0.020 | 129.030 |

Block times are measured from the unshifted planned starts, including
handoff. Every startup was within 6 s. The last column counts 12,800 or
25,600 distinct newly confirmed transfer IDs **within that run** divided
by the live interval above. It includes late results. Repeated reads and
the prefix are excluded. It omits archive creation, startup and final
recovery. The repeated streams share the same identities. These are
neither independent transactions across runs nor measured production TPS.

## Carrying work past the split

At the scheduled beginning of live block 81, runs 1 and 6 had already
released the first 80 blocks but had two application completions pending.
The last of those first 80 finished 1.777 and 1.109 s after the split.
Each run still had 12 future requests for the first half. Neither
1.30 s run had a block pending then. Both still failed later. Every
block and binding miss in the long runs occurred after the first half.
In run 2 block timeliness failed even though all reads were within budget.

For m handoffs the receiver walks 7, 23, …, 16(m−1)+7 parents or
8m²−m packet reads. Five changes read 195 packets and 16,600,620 bytes.
Ten read 790 packets and 65,868,440 bytes. Full SQLite copies totaled
79,654,912 and 196,206,592 bytes respectively. This is measured work.
The extra reads alone do not identify the cause of the queue. The largest
service peak was 445,833,216 bytes under 25% CPU, 2 GiB and no swap.

The [clock study](../v10b_observer_clocks/README.md) distinguishes scheduled
issuance from real-time eligibility. Both the 500 s limit per service and
the development clocks here are those of the earlier short measurements.
No cross-machine delivery or unbounded service rate is established.
Qualification remains HOLD_NO_GO.

## Reproduction

Run `python3 -B test_backlog.py` and compare
`python3 -B backlog.py` with `summary.json`.
Follow the earlier worker procedure using this directory's
`repeat.py CHECKOUT STREAM OUTPUT` and
`read_horizon.py --archive OUTPUT NEW_FOLDER`. Use
`backlog.py --folder NEW_FOLDER` on new timings. The collector cross-checks
block identities and response records with both original horizon controls.
