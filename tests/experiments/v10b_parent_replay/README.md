# Recover the receiver's query history from its own tip

**Development evidence only. HOLD_NO_GO.** All eight full services meet the
six-second startup and scheduled delivery checks. One exceeds the one-second
binding allowance. Explicit membership changes still leave missing readers.

The [plan](PLAN.md) fixes the order and workload. The caller extends
[repeated switches](../v10b_repeated_switch/README.md) with two changes.
First, a reopened receiver starts from its active tip and follows each native
parent pointer to the live-start anchor. Each packet must match the requested
ID and expected height. The walk regenerates old completed queries, checks
uniqueness and order, and reconciles the ordered replies and completed-set
commitment with the latest seven saved groups. The test archive still exists
in the process and serves as a separate oracle. The recovery function no longer
receives it as a locator. This covers a known contiguous chain and five clean
handle replacements inside one process. It depends on the live anchor, intact
historical packets and checkpoint. It does not cover an interrupted write,
a pruned packet, a fork transition or a different machine losing the store.

Second, two calls to the producer on each of the five steps repeat the same
queries at the same view and time. The reuse arm substitutes the corresponding
two serialized replies from that step, after checking order and query identity.
All seven replies per handoff remain in the checkpoint. Both sides still
recheck their respective answers. No native production library changed.

## Matched services

Times in seconds. Wall and child CPU cover the complete run, including history.
Startup is measured after the retained prefix. Scheduled delay starts at the
original planned release. Binding uses the actual producer step. Gap spans
departure until the next qualification. Each row has 80 scheduled blocks
and 12,800 unique positive confirmations with 25% of a CPU, 2 GiB and zero
swap on a shared host, using tmpfs for state and output.

| Order | Mode | Wall | CPU | Startup | Max binding | Longest gap | Worst delivery |
|---:|---|---:|---:|---:|---:|---:|---:|
| 0 | repeat | 202.617 | 46.412 | 3.594 | 0.700 | 1.013 | 3.801 |
| 1 | reuse | 199.825 | 45.657 | 3.512 | 0.699 | 0.998 | 3.710 |
| 2 | reuse | 198.198 | 45.178 | 3.612 | 0.897 | 1.100 | 4.295 |
| 3 | repeat | 203.049 | 46.652 | 3.687 | 1.101 | 0.982 | 4.595 |
| 4 | reuse | 196.469 | 44.685 | 3.507 | 0.805 | 1.003 | 3.901 |
| 5 | repeat | 199.071 | 45.342 | 3.508 | 0.793 | 1.095 | 3.512 |
| 6 | repeat | 198.933 | 45.240 | 3.796 | 0.703 | 1.001 | 3.590 |
| 7 | reuse | 197.714 | 44.680 | 3.499 | 0.607 | 1.107 | 3.510 |

Reuse avoided ten extra calls per run. All four adjacent pairs used less CPU
(0.560–1.473 s difference) and less wall time (1.219–4.851 s), three had lower
worst delay and only two reduced the longest gap. This is a small descriptive
sample with no independent claim of speedup or sustainable TPS.

The five passes read 7, 23, 39, 55 and 71 packets, 16,600,620 encoded bytes in
all. Of that total, 13,066,880 bytes belong to earlier completed windows.
The checkpoint volume stayed at 20,189,005 bytes. For m such cuts with 16 more
packets each time the walk costs 7m + 16m(m−1)/2 = 8m²−m packet visits.
That quadratic cost excludes the database's own work. An incremental scheme
would need a durable anchor and its own equivalence evidence.

At both the six- and eight-second horizons, each of seven admissible traces
was projected with and without explicit changes of reader generation. The
original finite checkers agree in all 28 projections. A continuous owner is
present at 80/80 release deadlines. The declared six successive generations
cover 76 or 77. Counts at paced floors use a different clock. The omitted
trace exceeded the producer allowance by 101,007,542 ns. The projections rely
on declared windows, including any extension recorded in the summary.

## Reproduction

    python3 -B test_walk.py
    python3 -B observe.py observations
    python3 -B schedule.py --source "$V" | cmp - summary.json

The first two use the sibling experiments and archived receipts. The third
also replays the original V10b participation checkers. With the same pinned
development library stream and V10b source, on a host supporting the user
services and limits of the preceding experiment, record new clocks separately.

    python3 -B repeat.py "$V" "$STREAM" "$RUN"
    python3 -B observe.py --archive "$RUN" "$RECORDS"
    python3 -B schedule.py --folder "$RECORDS" --source "$V"
