# A missing transaction adds a round trip

**In this controlled relay, 240 hits out of 256 saved time with a
1 ms round trip in four of six pairs. With an 8 ms round trip they
saved time in none of six.** Both peers in each comparison received
the same prior transactions. Including their delivery as an additional
cost against a full relay without any prefeed changes the 1 ms result
to just one win in six.

This is a local experiment using the [same source history](../history_prefetch/trace-256.json)
and native receiver as the [byte accounting](../packet_relay_cost).
It measures the effects of specified **additional application delays**
on loopback. It does not emulate a WAN or alter a system network device.

## Prediction before measuring elapsed time

Let n be the block's transaction count, m the number missing and B the
specified service rate in bytes per second. With 32-byte identifiers
and 201-byte transaction entries, substituting IDs saves 169n bytes.
At least one miss requires a 3 + 2m byte request and a 4 + 201m byte
reply. For one populated block the reduction in modeled service time
is

    (169n − 203m − 7 × I[m > 0]) / B − RTT × I[m > 0].

This follows by summing frame lengths and charging one half RTT per
one-way frame. The same offer and acknowledgement turns cancel. For
256 transactions with 16 missing, the savings cover exactly 40,009
bytes. At 10,000,000 B/s an extra RTT of 4.0009 ms cancels that
saving. This model predicts the **requested delay only**. It gives
no measured break-even for a network or even for local end-to-end
elapsed time. It assumes a single batch of missing indices and no
overlap between the offer, request, reply and acknowledgement.

## Paired results

Each process ran all six policies, in a balanced rotation, on ten
populated blocks and six empty successors. The table compares the ID
path against the full packet for a fixed prefeed. All times are
differences in milliseconds over the complete 16-block history.
Negative means the ID path took less time. Each observed column is
the median of six paired differences, so columns need not sum exactly.

| RTT ms | Hits | Scheduled delay | Observed hold | Other elapsed | Elapsed after prefeed | Faster pairs |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0 | +18.711 | +19.821 | +11.442 | +31.263 | 1/6 |
| 1 | 240 | −30.009 | −28.991 | +16.883 | −12.003 | 4/6 |
| 1 | 256 | −43.264 | −43.173 | +3.264 | −39.260 | 5/6 |
| 8 | 0 | +88.711 | +90.235 | +20.276 | +110.848 | 0/6 |
| 8 | 240 | +39.991 | +41.547 | +23.723 | +64.979 | 0/6 |
| 8 | 256 | −43.264 | −42.944 | +11.450 | −31.697 | 4/6 |

Other elapsed is each receiver run's elapsed time minus all its
observed frame holds after prefeed. This includes serialization,
scheduling, the real loopback stack, native checks, storage and other
work. It cannot isolate a single verification cost. The partial cache
produces 52 frames and 907,318 bytes after prefeed. Full packets need
32 frames and 1,307,408 bytes. A fully warm cache avoids the extra
turns and sends 874,768 bytes. Neither the amount of stored data nor
the visible number of bytes predicts the wall time by itself.

When prefeed is charged only to the ID path, 240 hits require 82,322
extra bytes relative to full relay. Median total time rises by 46.080
and 127.003 ms at the two RTT settings. At 256 hits, 81,932 extra
bytes accompany increases of 28.739 and 21.024 ms. A relay should
track cache availability and the time to repair, count the original
distribution once and preserve a complete native fallback. A useful
next comparison is between independent machines under the actual
authenticated transport and the same full validation requirements.

## Checks and raw clocks

The [caller](observer.rs) sleeps immediately before each logical
frame write on either peer. For L bytes the required hold is
100L ns plus half the RTT. Every observed hold must reach the floor.
At most one frame is in flight. The caller records both directions
separately as byte length, requested ns and observed ns. Clock
overshoot, extra CPU, write calls, delivery and the real socket
remain charged. These are application frames and exclude IP and TCP
overheads. A process can be descheduled on the shared Linux machine.
The run counts are small and the fixture is reused.

Each of 72 receiver stores reconstructs each complete block, checks
exact bytes and the native packet, admits and activates through the
ordinary development Node, and observes 2,560 ordered distinct transfer
confirmations at depth 6 and work delta 12. Finality and execution
authority remain false. The active state is compared after reopening.
This is one repeated history. It supplies neither a transaction rate
for a network nor independent business observations.

[The reader](verify.py) checks the matching original library digests,
all requested lengths and floors, receipt progression and the clock
nesting. [Results](summary.json) retain medians by mode as well as
pair differences. Mode numbers 0, 2 and 4 denote full packets with
0, 240 and 256 hits. The adjacent odd numbers denote the matching ID
policies. Each key such as 3-2 is the first mode minus the second.

~~~sh
python3 -B test_timing.py
python3 -B verify.py | cmp - summary.json
~~~

For a new Linux run use Rust 1.95.0 with the locked offline dependencies
and a new output path. Run the standard repository preflight first.
The driver uses the original Cargo test profile with optimizations and
debug assertions. Keep the original experiment inputs unchanged.

~~~sh
python3 -B native.py --out "$OUTPUT"
python3 -B verify.py --observations "$OUTPUT"
~~~
