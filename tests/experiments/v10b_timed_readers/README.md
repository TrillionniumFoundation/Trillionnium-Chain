# What did the reader actually serve at a scheduled time?

**All 900 repeat responses were verified. No complete stream met all
three live timing conditions.** Of 720 scheduled live blocks, 182 took
more than six seconds from the original planned start. The nine startup
checks all passed. Four streams met the one-second binding condition.
Every stream includes five changes of authenticated receiver. The
[plan](PLAN.md) and [external caller](deadline.py) leave the native
libraries unchanged. These are development results on a shared host.

## Fields and outcomes

A batch of 256 transaction IDs becomes positive at its sixth successor.
An extra read is due at the producer's ready mark for this successor plus
6 or 8 seconds, with one of each for every populated live batch. Each
reply queries the reader's actual current view. It checks all identities,
the inclusion and observed heights, policy, amounts of work, branch and
confirmation fields. These repeat reads add no new transfers to the
12,800 distinct live confirmations per trial. All nine full trials use
one-second block requests, 25% of a CPU, 2 GiB and zero swap. Three shorter
pilots contribute to neither the results nor the denominators.

| Mode | Reads | Within 250 ms | Within 1 s | p95 ms | Worst ms | Wait fraction | Late blocks / 240 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Serial close | 300 | 122 | 259 | 1,589.43 | 3,317.37 | 92.29% | 44 |
| Quiescent copy | 300 | 102 | 213 | 4,512.45 | 6,204.72 | 95.65% | 82 |
| Copy with retiring worker | 300 | 126 | 251 | 4,403.57 | 6,510.05 | 94.17% | 56 |

Use the nearest-rank p95 on each pooled set of 300, and the sum of
waiting times divided by the sum of end-to-end delays. The three
cyclic orders balance position. The trajectories have different
backlogs and different overlap with the five handoffs. Three runs per
mode on one host do not support general performance rankings.

| Run | Mode | Worst block s | Max binding s | Late blocks | p95 query ms | Worst query ms | Ordering inversions |
|---|---|---:|---:|---:|---:|---:|---:|
| 0 | serial | 7.995 | 0.90428 | 12 | 1,205.80 | 2,105.23 | 3 |
| 1 | copy | 8.506 | 0.99183 | 14 | 1,609.50 | 3,099.97 | 5 |
| 2 | serve | 13.313 | 1.00085 | 42 | 6,110.11 | 6,510.05 | 31 |
| 3 | copy | 10.723 | 1.00361 | 26 | 3,597.67 | 3,908.58 | 16 |
| 4 | serve | 7.384 | 1.09165 | 8 | 900.74 | 1,300.09 | 0 |
| 5 | serial | 10.099 | 0.90427 | 20 | 3,099.24 | 3,317.37 | 14 |
| 6 | serve | 6.693 | 0.99117 | 6 | 905.57 | 1,202.23 | 0 |
| 7 | serial | 7.802 | 1.00069 | 12 | 1,105.54 | 2,904.74 | 0 |
| 8 | copy | 12.987 | 1.09806 | 42 | 6,000.12 | 6,204.72 | 29 |

## Which ordering passed?

The first offline check required replies in global order of due time.
That check failed on the first stream. Six positions differ, forming three
inversions. Preserve that finding. The revised [reader](read_timed.py)
first verifies every planned request exactly once with its **original**
due time. It then verifies the earliest tuple (due, period, inclusion)
among the requests whose sixth successor was already known to the
serving handle. The generator and measured data were unchanged. This
checks the caller's actual order. A global first-due rule still fails.
For instance in run 0 the eight-second read of inclusion 195 was served
while the six-second read of 197, due about 298 ms earlier, was waiting
for local receipt of height 203.

For due time D, predecessor finish P in execution order, start A and
finish C, the exact elapsed delay is

    C − D = max(0, P − D) + (A − max(D, P)) + (C − A).

The first term includes all time until the prior completion, including
any intervening unrelated activity. The second includes dispatch,
waiting for an eligible locally observed view, or other block work.
Only the final term measures service after starting. Do not equate any
term with pure CPU time. Depth counts all other already due but incomplete
requests, including those still unknown locally.

## Handoff observations and the measured end

At due times, serial has 4 requests with no qualified reader, 37 with a
reader behind the required height and 259 with a sufficiently new reader.
The corresponding copy counts are 0, 78, 222. The retiring-worker counts
are 0, 48, 252. The worker served nine requests, all of which were already
due outside the interval from starting the copy to qualifying the new
handle. Four requests came due inside such intervals in the worker arm.
None was served there by the worker. Deliberate demand at a change would
test a different schedule. The observations do not establish continuous
availability, response guarantees or independent operations.

[Results](summary.json) include both the last-live-block cut and the
later deadline cut. Here the last reader actually remained open until
after both deadlines and all completions. All four binding-eligible streams
pass the original finite participation checker at both later cuts. At the
earlier cut run 6 has a censored eight-second obligation. The checker
projects successive qualified identities plus the continuing source. It
does not certify query latency or finality. Qualification stays HOLD_NO_GO.

Run `python3 -B test_delay.py` for offline reconstruction and
`python3 -B delay.py --source ROOT` for a complete comparison with
`summary.json` including the pinned participation checker. Repeat the
[receiver protocol](../v10b_reader_overlap/README.md) with this directory's
`repeat.py CHECKOUT STREAM OUTPUT` and
`read_timed.py --archive OUTPUT NEW_FOLDER`. The latter reads new results
against the exact build and response expectations. Use
`delay.py --source ROOT --folder NEW_FOLDER` to grade fresh timings.
