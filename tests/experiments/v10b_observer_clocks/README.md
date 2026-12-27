# Which clock the measured rates refer to

All six services finished. The 1.15 s stream from height 128 to 208
passed the 6 s block and 1 s binding measurements. At **66 of 80**
observed receiver admission starts its proposed header would nevertheless
be too early for the conditional real-time interpretation below. The
10 s controls had no such points. Actual native calls here used their
original development timestamps throughout.

The [plan](PLAN.md) fixes the order. [External instrumentation](dualtime.py)
adds samples around the existing [overlap experiment](../v10b_reader_overlap/README.md)
without changing any clock argument. All runs used the pinned V10b
library objects, 256 transfers per block, a 25% CPU cap, 2 GiB and
zero swap on one host. The short and long cases retain 9/16 and 120/128
then add 16 and 80 blocks with one and five copy handoffs respectively.

| Run | Period s | Live | Worst scheduled delay s | Above 6 s | Defer | Greatest excess s | Best unit residual s | Best nominal residual s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 1.15 | 16 | 1.104 | 0 | 2 | 13 | 66.523 | 2.130 |
| 1 | 10 | 16 | 1.088 | 0 | 0 | 0 | 0.288 | 0.288 |
| 2 | 1.15 | 80 | 4.286 | 0 | 66 | 578 | 349.851 | 18.006 |
| 3 | 10 | 16 | 1.005 | 0 | 0 | 0 | 0.243 | 0.243 |
| 4 | 1.15 | 16 | 1.116 | 0 | 2 | 13 | 66.528 | 2.022 |
| 5 | 1 | 80 | 7.902 | 12 | 66 | 586 | 355.753 | 39.455 |

## Two distinct tests

1. Anchor a hypothetical unit-rate clock at the prefix timestamp at
   the first sample. For the known headers advancing ten seconds at a
   time the newest timestamp bounds the whole prefix. At each observed
   receiver admission start check whether ten times the live height
   increment exceeds the integer elapsed wall seconds plus the configured
   120 s allowance. See [native eligibility checks](../v10b_clock_eligibility/README.md).
   The first excess is at the fifteenth new height in all four fast runs.
   The table counts observations in the original trace. Actually deferring
   a call changes later start times, so these counts do not give the
   queue length or the number of sleeps under a paced policy.
2. Allow the best common additive offset. For projected time T and
   slope p/q, observing a monotonic bracket [a,b] gives the numerator
   interval [qT−pb,qT−pa]. Here p is 10,000 and q is either 10,000 for
   unit slope or the declared block interval in milliseconds for nominal
   slope. Let L be the greatest lower bound among samples and U the
   smallest upper bound. Enlarging each side by integer e admits a common
   offset exactly when L−e ≤ U+e. Thus the least e is the positive part
   of ceil((L−U)/2). The table reports e/q rounded up to ns for all
   producer and receiver admission, activation and live answer start
   markers together. T is the view tick since the starting height.
   Reopens are sampled for actual clock consistency only. A view tick
   can be deliberately shared by many calls at different physical times.

For actual relative wall readings W, the same intersection on [W−b,W−a]
had a solution with zero enlargement in each individual run. There were
2,458 brackets, none wider than 4,320 ns and no observed backward wall
steps. This only bounds the sampled relation on one host. It cannot
certify absolute time, drift between samples, network clock agreement,
or safe operation under arbitrary scheduling. No new timestamp policy
is installed. Qualification remains HOLD_NO_GO.

## Reproduction

Run `python3 -B test_fit.py` and compare
`python3 -B time_fit.py` with `summary.json`. The tests include
3,375 exhaustive small interval triples and an independent full-prefix
comparison. For fresh measurement follow the overlap procedure with
this directory's `repeat.py CHECKOUT STREAM OUTPUT` and
`collect_clock.py --archive OUTPUT NEW_FOLDER`. Use
`time_fit.py --folder NEW_FOLDER` for fresh timing observations.
