# Producer wait time and outstanding block bytes

The [two-process experiment](../two_process_pipeline/) completed more work
per local wall second in 15 of 16 paired comparisons with a four-block
window. That same window increased the median time taken to observe an
individual block reply in all 16 pairs. Attached are [the per-run
results](record.json) recalculated from all 512 original block records.
There are no new timing samples.

Run the following from the root of the project with Python 3.11+.

```sh
d=tests/experiments/pipeline_latency
python3 -B "$d/latency.py" | cmp - "$d/record.json"
python3 -B "$d/test_latency.py"
```

The analysis requires the prior observer's digest checks, all block
identities, packet lengths, confirmation counts and transmission credits
to match. For height h, p(h) is the producer time immediately after finishing
the frame write and a(h) is its time after reading the full reply. The
producer also spends time constructing later blocks before reading some
earlier replies. These producer timestamps cannot identify the TCP round trip
or when the receiver first made the result available.

- Reply observation delay is a(h) − p(h) for all 16 blocks.
- Confirmation observation delay is a(h + 6) − p(h) for each of ten populated
  blocks, with no duplicated counts for the transactions in one block.
- The first observed confirmation occurs at a(7), relative to the start of
  signing. Each run uses the same accelerated logical clock.
- The outstanding count is the number of half-open intervals [p(h), a(h))
  containing the observation time. Its time integral equals the sum of all
  reply delays. Dividing by a(16) gives the time average. Weighting each
  interval by four framing bytes plus encoded length yields the corresponding
  byte integral. The observer checks both identities with an independent
  sweep over event timestamps. Pending byte counts are logical application
  bytes, with no implication that they reside together in any physical buffer.

## Observations

Each value is the median of eight run-level statistics. The rightmost column
uses comparisons within paired rounds. Each round has one sample of each
window per batch size. Time figures are milliseconds.

| Populated batch | Statistic | Window 1 | Window 4 | Window 4 lower |
| ---: | --- | ---: | ---: | ---: |
| 64 | Median reply observation | 30.014 | 121.862 | 0/8 |
| 64 | First observed confirmation | 567.095 | 507.150 | 4/8 |
| 64 | Median confirmation observation | 626.046 | 403.631 | 5/8 |
| 64 | Mean outstanding blocks | 0.408 | 2.501 | 0/8 |
| 64 | Peak pending bytes | 62,376 | 249,504 | 0/8 |
| 256 | Median reply observation | 46.727 | 272.113 | 0/8 |
| 256 | First observed confirmation | 1,493.467 | 1,375.089 | 5/8 |
| 256 | Median confirmation observation | 1,061.635 | 865.942 | 6/8 |
| 256 | Mean outstanding blocks | 0.339 | 2.512 | 0/8 |
| 256 | Peak pending bytes | 100,968 | 403,872 | 0/8 |

The first confirmation improved in only 9 of 16 pairs. A larger window
trades additional pending work for overlap. A follow-up should keep both
an outstanding byte cap and a block cap, record receiver-side completion
separately, and include normal discovery and authenticated sessions in any
deployment test. The data cannot quantify WAN throughput, finality or a
safe production window size.
