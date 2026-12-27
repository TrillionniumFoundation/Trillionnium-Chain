# Current-view requests placed at actual reader changes

The retiring handle served **20 of 20** additional requests before
the successor qualified. All finished within one second. Waiting for
the copy and successor instead missed that budget 20 times out of 20.
Neither strategy served a change request within 250 ms.

The [plan](PLAN.md) adds one read after verification at each of heights
135, 151, 167, 183 and 199. The caller requests the batch from six
heights earlier against that current view. The arrival time is the same
verification boundary used by the receiver, even when it must first
process other work. This is separate from demanding the same batch
at producer release plus six and eight seconds. Those 100 ordinary
requests per service retain the [original schedule](../v10b_timed_readers/README.md).

## All eight full trials

| Period s | Mode | Change mean ms | Change worst ms | Ordinary within 250 ms | Ordinary within 1 s | Ordinary p95 ms | Passed block limits |
|---|---|---:|---:|---:|---:|---:|---:|
| 1.15 | Wait for copy | 1,728.302 | 2,095.280 | 130/200 | 200/200 | 700.245 | 2/2 |
| 1.15 | Serve retiring | 627.061 | 886.653 | 107/200 | 196/200 | 895.765 | 1/2 |
| 1.30 | Wait for copy | 1,841.686 | 2,313.856 | 108/200 | 198/200 | 807.063 | 2/2 |
| 1.30 | Serve retiring | 679.136 | 896.216 | 135/200 | 200/200 | 688.085 | 2/2 |

Each full run keeps 120 of 128, schedules 80 new blocks and performs
five actual SQLite backups totaling 79,654,912 bytes. All 20 matched
comparisons by adjacent trial pair and height favored the retiring
handle at the change itself. Elapsed savings were 713.446 to 1,498.582 ms.
In the first serve run at 1.15 s the maximum binding was 1.099 s,
seven blocks finished after the six-second deadline and the worst
planned delay was 6.688 s. One good reader response cannot erase that
cost. Counts use two streams per setting, in opposite order. These
are correlated observations on a shared host, insufficient for an
independent operator claim or an estimated population effect.

The service ran under 25% CPU, 2 GiB and zero swap. Both configurations
retain the original development clock and query the real reader.
Historical retained-byte delivery answers a different question.
The two shorter pilots remain in the archive and are excluded from
these totals. Neither the finite membership check nor the one-host
measurements support a general liveness claim. Qualification stays
HOLD_NO_GO.

## Reproduction

Run `python3 -B test_outcome.py`. With the same public checker source
as the original timed-reader study compare `python3 -B outcome.py
--source ROOT` with `summary.json`. For fresh measurements follow
that study's procedure with this directory's `repeat.py CHECKOUT STREAM
OUTPUT` and `read_change.py --archive OUTPUT NEW_FOLDER`. Use
`outcome.py --folder NEW_FOLDER --source ROOT` for fresh timing values.
