# Historical delivery at the six-successor observation

A separate delivery thread served all 200 scheduled historical requests
within 250 ms in the two 1.15 s runs. Their startup, block delivery and
binding limits also held. At a 1 s cadence neither worker run met all
the block conditions, even when **all 100** historical requests in the
first worker run finished within 250 ms.

## What was measured

The [plan](PLAN.md) fixes the order. The [caller](frozen.py) retains
the exact serialized confirmation after the native reader has checked all
256 transaction IDs at the sixth successor, verified the remainder of
the result and compared it with the producer. Associate the exact tip
and height with the bytes. A due request for this observation copies the
whole serialized value, compares every byte and recomputes its digest.
Count completion only after these local checks. The archived receipts
preserve the byte lengths, digests and response fields. Fresh runs are
needed to repeat all in-process byte comparisons.

Each 80-block stream contains 50 unique replies, serving two requests
per reply, totaling 25,811,700 delivered bytes. Both demand times are
anchored to actual producer readiness plus 6 or 8 seconds, even if the
receiver has no reply yet. These are historical queries. In particular
the observed tip, policy result, clock and work refer to the recorded
observation. They confer no authorization, finality or statement about
the current tip. For current views see [separate measurements](../v10b_timed_readers/README.md).

Each full run starts with 120 of 128 retained and a ten-second lead.
It schedules 12,800 distinct new confirmations across five changes of
authenticated receiver, including SQLite backups and full parent walks.
A 25% CPU cap, 2 GiB and zero swap apply to the entire local service.
Both arms share the same receiver path. The inline arm serves between
blocks and at drain. The worker arm uses a two-slot channel into another
thread that retains a pending set until due. Receipt capacity can exceed
two groups in either arm.

## Actual counts and nearest-rank percentiles

| Block period | Delivery | Reads | Within 250 ms | Within 1 s | p95 ms | Worst ms | Unavailable at demand | Late blocks / 160 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 s | Inline | 200 | 74 | 172 | 1,797.920 | 3,299.088 | 24 | 27 |
| 1 s | Worker | 200 | 190 | 191 | 211.128 | 2,210.939 | 15 | 23 |
| 1.15 s | Inline | 200 | 121 | 199 | 617.092 | 1,012.721 | 0 | 0 |
| 1.15 s | Worker | 200 | 200 | 200 | 0.688 | 79.891 | 0 | 0 |

All four 1.15 s trials met the one-second binding and six-second
startup and scheduled delivery checks. None of the four 1 s trials met
all three. Three trials exceeded the binding allowance. All five eligible
projections passed the finite development checker with both 6 and 8 s
maturities. Here the last reader was still open until after all requests
and deadlines. The finite checker does not require the separate
planned-start service conditions. See [per-trial values](summary.json).

For a demand D, original entry timestamp R, start A and completion C,
charge max(0,R−D) to receipt readiness, A−max(R,D) to dispatch and
C−A to copying and comparing. R precedes any wait to enter the channel.
It is an optimistic availability mark. If R is late, even an ideal
dispatcher cannot recover that time. In the 1 s worker runs this term
accounted for 18.301 of 18.980 aggregate seconds. In the 1.15 s inline
runs 43.083 of 43.112 seconds fell in dispatch.

Each issued payload is charged once over [R,last completion) across both
demands. Summing payload lengths over overlapping intervals gives the
peak under this retention rule. Maxima occur at interval starts. Process
equal-time ends first. The independent enumeration checks every start.
The 1 s trials peaked at 9 groups and 2,323,053 bytes. The 1.15 s trials
peaked at 8 groups and 2,064,936 bytes. These payload totals exclude
serialization buffers, queue metadata and the database. Measured full
service peaks ranged from 287,019,008 to 300,998,656 bytes.

Only two streams per cell were observed on one shared host. There is no
durable external queue, network transmission, public subscriber or
failure-domain experiment here. Do not extrapolate to indefinite load.
Qualification remains HOLD_NO_GO.

## Reproduction

Run `python3 -B test_retained.py` and compare
`python3 -B retained.py --source ROOT` with `summary.json` for full
checker replay. Follow the [receiver procedure](../v10b_reader_overlap/README.md)
using this directory's `repeat.py CHECKOUT STREAM OUTPUT` and
`read_frozen.py --archive OUTPUT NEW_FOLDER`. Grade fresh timings
with `retained.py --source ROOT --folder NEW_FOLDER`.
