# Reconstructing ordinary native packets from a transaction cache

**When all 256 transactions per populated block were already available,
1,307,408 bytes of post-production traffic fell to 874,768 bytes.** Charging
the transaction delivery and its acknowledgement brings the total to
1,389,340 bytes. This is 81,932 bytes more than a single full relay and
432,640 bytes less than sending full blocks to a peer that received all
the transactions anyway. All amounts include both directions across ten
populated blocks and six empty successors. No consistent local speedup
was observed.

## Question and implementation

[BIP 152](https://bips.dev/152/) motivates reusing transactions a peer
already has and requesting the missing ones. [Narwhal](https://arxiv.org/abs/2105.11827)
motivates accounting for the separate cost of disseminating data before
ordering. This experiment implements neither protocol. It uses full
32-byte native transaction IDs in block order, no short IDs, no new
consensus rule and no change to the work proof. It tests a data transport
choice without treating cache residence as approval to execute.

Each of 12 processes constructs one fixed history at the specified load
from the [public transfer constructor](../two_node_replay/replay.rs). The
six trials in a process use the same 16 packets, separate local receiver
stores and fresh loopback TCP connections. Every receiver obtains bytes
from the socket. The stored source bytes are used only for comparison.
A cache, where present, is populated from a separately measured frame
over that same connection. The cache contains the first h of n distinct
transactions from each populated block. This is a controlled best-case
prior distribution using the already determined history. No prediction
of the next block, wasted prefetch, eviction or live mempool is modeled.

The [caller](observer.rs) compares the reconstructed and original bytes
and uses unchanged Packet::decode, Node::admit, activation and confirmation
at depth six with 12 units of additional work. It checks individual IDs,
heights, tips, absence of finality and execution authority, and compares
the full reopened active state. All 72 receiver runs matched. The 1,152
received blocks cover two underlying histories, with 115,200 transaction
observations including repetitions. All 16 block identities at each load
also match [the earlier recordings](../history_prefetch/README.md).

## Recorded volumes and times

Columns give payload hits per populated block, application bytes after the
initial delivery, application bytes with that delivery, and the median
within-process percentage of the cold full control elapsed time. Lower is
faster. Wins count strictly shorter post-prefeed intervals out of six.
The [complete table](summary.json) includes CPU and absolute medians.

| n | Method | Hits | Relay B | Total B | Relay time % | Wins | Total time % |
|---:|---|---:|---:|---:|---:|---:|---:|
| 64 | Full | 0 | 921488 | 921488 | 100 | — | 100 |
| 64 | IDs | 0 | 943318 | 943318 | 101.09 | 1 | 101.11 |
| 64 | IDs | 32 | 878358 | 942690 | 101.55 | 1 | 101.75 |
| 64 | IDs | 60 | 821518 | 942130 | 99.93 | 3 | 100.25 |
| 64 | IDs | 64 | 813328 | 941980 | 99.69 | 3 | 100.09 |
| 64 | Full | 64 | 921488 | 1050140 | 99.54 | 4 | 99.83 |
| 256 | Full | 0 | 1307408 | 1307408 | 100 | — | 100 |
| 256 | IDs | 0 | 1394518 | 1394518 | 102.48 | 2 | 102.48 |
| 256 | IDs | 128 | 1134678 | 1391970 | 99.72 | 3 | 100.01 |
| 256 | IDs | 240 | 907318 | 1389730 | 102.34 | 2 | 103.06 |
| 256 | IDs | 256 | 874768 | 1389340 | 99.38 | 3 | 99.97 |
| 256 | Full | 256 | 1307408 | 1821980 | 98.38 | 4 | 98.91 |

## Exact accounting

The [original codec](../../../trillionnium/crates/trnm-pon-node/src/lib.rs)
contains 49,508 non-transaction bytes in this profile. A two-byte size
and 199-byte envelope add 201 per row. Both relays use four frame bytes
and a 41-byte receipt. The ID method replaces 201 bytes by 32. For m
missing transactions a single request costs 3 + 2m bytes and the repair
frame costs 4 + 201m bytes. Neither is sent for zero misses. Thus the
post-prefeed saving per populated block is

    169n − 203m − 7 × indicator(m > 0).

With m = n − h, the first positive saving is at h = 11 of 64 or 43 of
256. The tests check all 33,152 possible counts for n from 1 through
256. Transmitting the hits for this test costs 201h per populated block,
plus 12 bytes once when the cache is populated. Adding these costs turns
the per-block saving into an **excess** of 32n + 2m + 7 × indicator(m > 0)
before those 12 bytes. A design that sends prior transactions solely for
relay cannot save aggregate bytes under these assumptions.

For a serialized link of rate B bytes per second and round-trip time R,
one repair per nonempty block gives the ID method a transmission-time
advantage only when the saving per block exceeds B times R, ignoring CPU
and overlap. At n = 256 and h = 240 the saving is 40,009 bytes. At
10,000,000 bytes/s a repair round trip above 4.0009 ms exhausts that
budget. This is an illustrative link model. We measured no WAN.

## Scope and reproduction

Six balanced orders put each mode in each position once per size and use
each directed adjacent pair once. The counters start after opening the
socket and receiver. The timed path includes cache transfer where used,
formation and reconstruction of ID messages, repair, validation and all
acknowledgements. It excludes generating and storing the original history,
setup, teardown, final reopen and state comparison. Process CPU covers
both local threads. Byte counts exclude TCP/IP headers, discovery and
production session or transport authentication. There is no estimate of
production TPS. A cache populated for other reasons may make ID relay
useful on a bandwidth-limited link. For a cold sync, retain full packets.

Run with Python 3.11 or later in the project root.

```sh
set -eo pipefail
d=tests/experiments/packet_relay_cost
python3 -B "$d/test_relay.py"
python3 -B "$d/verify.py" | cmp - "$d/summary.json"
```

For new measurements use Linux, Rust 1.95.0, offline Cargo dependencies
and a short local temporary path. The pinned build helper links the
unmodified default Node library. The runner keeps stdout for each process.
A new build and timing will differ. The offline verifier checks saved
counts, expected IDs, input and output digests and all release schedules.
Repeating the in-process identity checks requires running the native caller.

```sh
w=$(mktemp -d)
python3 -B "$d/native.py" --out "$w/runs"
python3 -B "$d/verify.py" --observations "$w/runs" > "$w/measured.json"
```
