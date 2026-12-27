# Release on the elapsed clock in a native V10b service

At the 1.15 s cadence **65 of 80 blocks** miss their original six-second
deadline, although every block finishes within 2.588 s of its actual
release. Waiting for eligibility consumes time on the input calendar.
At 8.4 s the last block still misses. At 10 s all 80 meet their deadlines.
These results come from four measured services, with a plan retained in
[PLAN.md](PLAN.md) and all results in [summary.json](summary.json).

## Time and work

Use the original public development parameters and keep signed timestamps,
prepared prefix and transactions fixed. The start of the live clock maps
to the timestamp of the last prefix block. For each new block j, sample
the host wall clock against that anchor after the originally planned time
and before construction. Wait and sample again if necessary. Supply
prefix time plus the floor of elapsed wall seconds separately to native
admission and activation on producer and receiver. Preserve the historical
observation time for comparison of query responses. This isolates a single
change from the [two-clock measurement](../v10b_observer_clocks/README.md).

The recorded brackets cover 3,120 wall samples and 1,024 arguments to
native live calls. Within 52 heights at least one of the four arguments
differs from another at that height. The reader verifies each separately.
The prefix is prepared before the service anchor. No UTC synchronization
between hosts or agreement across operators was measured.

| Prefix + live | Period s | Heights with a wait | First late height | Late | Max delay from plan s | Max delay after actual start s | Wall for full job s |
|---|---:|---:|---:|---:|---:|---:|---:|
| 16 + 16 | 1.15 | 2 | 32 | 1 | 12.857 | 1.090 | 47.252 |
| 128 + 80 | 1.15 | 66 | 144 | 65 | 580.343 | 2.587 | 797.418 |
| 128 + 80 | 8.40 | 4 | 208 | 1 | 7.203 | 2.499 | 793.103 |
| 128 + 80 | 10 | 0 | none | 0 | 2.597 | 2.597 | 914.466 |

Each long service has 50 batches of 256 transfers and 30 additional
blocks, five copies with a change of active owner and 12,800 confirmed
items by the end. Each short or long service has startup below 6 s and
measured producer binding below 1 s. The measured elapsed service for the
10 s run ends its live block work at 800.814 s. Dividing 12,800 by that
interval gives 15.98 transfers/s including initial delay, versus about 14.0
per full process second. Neither figure counts unique model upgrades.
A six-second block deadline does not bound time to six successors.

## Timing-only horizon

For period p in seconds the planned start is Dⱼ = 10 + (j−1)p.
The fixed signed timestamp advances by 10j seconds from the prefix.
The development allowance is 120 integer seconds. With an ideal unit-rate
elapsed clock and zero work the first legal planned start is

    Eⱼ = max(Dⱼ, 10j − 120).

The threshold on the floored elapsed seconds gives the same answer because
10j − 120 is integral. Even with free execution the strict miss condition
Eⱼ > Dⱼ + 6 is equivalent to (j−1)(10−p) > 126. For p < 10 the last
prefix length without an unavoidable miss is 1 + floor(126/(10−p)).
Equality at six seconds is allowed. At 1.15 s this length is 15, at
8.4 s it is 79, and for p ≥ 10 this timing constraint gives no finite
cutoff. CPU service, queueing, clock differences or changes in timestamp
spacing are separate constraints.

The four observed counts match these lower bounds. At 1.15 s the last
long-run due time is 100.85 s and eligibility starts at 680 s. The block
finishes at 681.193 s. At 8.4 s the due time is 673.6 s, eligibility again
starts at 680 s and completion is at 680.803 s. Keeping both the original
plan and the actual start in every record prevents time before release
from disappearing. The program decomposes each total into delay before
the first sample, sampling and waiting, and work after release.

## Recheck

From this directory run `python3 -B test_rate.py` and compare
`python3 -B release_rate.py` with `summary.json`. To regenerate fresh
measurements on a matching Linux setup use
`python3 -B repeat.py CHECKOUT STREAM NEW_OUTPUT` with the pinned clean
V10b checkout and original Cargo JSON build stream plus its libraries.
Use `python3 -B collect_release.py --archive NEW_OUTPUT NEW_ARCHIVE`
then `python3 -B release_rate.py --folder NEW_ARCHIVE`. Durations can vary.

Quota was 25% of a CPU, 2 GiB and zero swap per service. The separate
1,100 s cap accommodates an 800 s input plan. No 500 s qualification is
claimed for the series. These are development results on one host with
a prepared archive. Production qualification remains HOLD_NO_GO.
