# Which delays are visible across four job-driven devices?

In the last run the incremental child operation took **48.557 s**
from the first fetch request through return of the receiving job.
The consumer program could have finished much earlier. Under the common-rate
assumption below its own reported end lies between 27.170 and 29.763 s
from the expanded request boundary. The controller duration includes
job transport, software loading and return of diagnostics. These times
do not identify one-way network latency.

The [joint transfer](../cell_matrix_relay/README.md) issued six reads
for P and C after placing their respective lanes. The [separated
experiment](../cell_matrix_phased/README.md) began with the same three
stations already seeded and only requested C after P had succeeded.
Every receiver used the same fourth device. Only the original job
receipts and recorded controller timestamps are used here.

## Measured intervals and conditional bounds

Seconds rounded to milliseconds. The first two columns of times are
differences of controller readings. Start at the first request for that
version, excluding installation. Fetch ends on the last job response from
its three sites. Return ends when the consumer result reaches the controller.
In a joint run both versions share the same consumer job. They must not
be added together. The final three columns use the interval model.

| Run | Lane | Fetch | Return | Last source end | Consumer end | Between source and consumer |
|---|---|---:|---:|---:|---:|---:|
| Joint 1 | P | 14.624 | 18.161 | 10.645–14.573 | 15.570–18.163 | 0.415–6.936 |
| Joint 1 | C | 14.610 | 18.161 | 9.023–12.950 | 15.570–18.163 | 2.038–8.558 |
| Joint 2 | P | 7.670 | 16.417 | 2.381–6.309 | 12.732–15.325 | 5.845–12.365 |
| Joint 2 | C | 8.585 | 16.417 | 4.420–8.348 | 12.732–15.325 | 3.805–10.326 |
| Separate 1 | P | 5.774 | 12.545 | 2.803–5.776 | 7.029–9.621 | 0.950–6.516 |
| Separate 1 | C | 13.732 | 18.226 | 8.986–13.734 | 14.980–17.573 | 1.083–8.424 |
| Separate 2 | P | 11.811 | 20.904 | 8.019–10.992 | 14.182–16.775 | 2.819–8.385 |
| Separate 2 | C | 23.734 | 48.557 | 19.660–22.633 | 27.170–29.763 | 4.005–9.570 |

## Proof and limitations

Treat each host wall clock as the common controller time plus a
constant offset throughout all four campaigns. Let [A,B] be a controller
job bracket expanded on both sides by 1 ms for timestamp quantization.
The remote program interval [x,y] lies in the bracket after subtracting
the host offset t exactly when y−B ≤ t ≤ x−A. The intersection for a
host therefore runs from the largest lower endpoint to the smallest
upper endpoint. All 41 brackets admit this model. This assumes constant offsets.
Clock changes were not bounded. The controller uses wall readings
and supplies no guarantee against clock steps, larger rounding errors or
hidden drift. Keep each program's monotonic measurement separate.

Measure the two relative end bounds from the first expanded controller
boundary for that version. Each corrected source end decreases when
its own offset increases. Their maximum thus takes its extrema at the
all-high and all-low source offsets. The last column subtracts that
maximum from the corrected consumer **start**. The consumer is on a
separate device with an independent offset interval, so both endpoints
are attainable at opposite corners of the product of intervals.
The bounds are exact for the declared constraints. They include no
additional synchronization knowledge and yield no production guarantee.
A common operator, compressed public fixtures, two trials of each kind
and a job intermediary cannot establish independent operators or WAN
capacity.

Run `python3 -B test_clocks.py` and compare
`python3 -B clock_map.py` with `summary.json`.
Tests check all four-device corners, each limiting bracket and 729
small interval products. Qualification remains HOLD_NO_GO.
