# Deferred TCQ3 delivery and persistent partial-cache reuse

In this local two-window trial, every deferred request finished in the next window. All initially unsuccessful transfers also finished from their retained chunks. Reserving complete transfers improved the number published in the first window. After the second, both policies had delivered every file.

## Reproduce

Run from the repository root with Python 3.10 or later. The first two commands only read the recorded results and need the sibling [contention experiment](../cell_contention_profiles/). Keep the sibling [transport](../cell_transport_profiles/) and [coalescing](../cell_coalesced_profiles/) directories when building the probes. Use a new output directory, Git, a native C compiler, a Rust toolchain, loopback TCP and a writable temporary directory.

```sh
d=tests/experiments/cell_deferred_delivery
python3 -B "$d/verify.py"
python3 -B "$d/test_delivery.py"
CARGO_BUILD_JOBS=1 python3 -B "$d/run.py" --offline --out fresh-two-windows
python3 -B "$d/verify.py" fresh-two-windows
```

Omit `--offline` when locked Cargo dependencies still need downloading. Normal replay builds three isolated Cargo release examples. The recorded experiment used Rust 1.95.0 on Linux x86_64 with shared CPU and tmpfs, at base revision `660e56ddb933c9a30740599d86ea932d07dc6f5e`. To avoid rebuilding the large crate it linked the new harness with `rustc --edition 2021 -C opt-level=3` against the retained release libraries of the earlier capacity control, verified by digest. The optional `--cached-target` path is for that exact build cache only. Neither the cache nor any executable is distributed.

The [metadata](observations/metadata.json) binds the six data parts and identifies the probe, runner, patches, lockfile, libraries and binaries. Each JSONL part contains two rounds, six matched pairs and twelve case records, with both service windows and the subsequent offline checks. Timing and scheduling can vary. The regression tests check the saved reference counts. The standalone verifier computes results from newly recorded observations without requiring the original timing or success counts.

## Design

Each case has four clients with independent SQLite stores, one pinned manifest, 16 distinct 16 KiB chunks and a 256 KiB synthetic payload. The provider serves TCQ3 over loopback TCP with four workers. Each window has its own 789,357-byte server allowance, 64 accepted socket limit, 128 total read slots, 32 slots per connection, a 3 second request and connection lifetime limit and a 10 second overall service limit. Each client has parallelism 2, up to 64 connections, 64 frame attempts, 32 frames per connection, a 2 MiB receive limit and the same time limits.

The two policies use separate state. The all-at-once policy admits four requests. The reservation policy starts three and rotates the fourth by round. This implements the three-of-four result for identical sizes in the [earlier admission study](../cell_reservations/). It uses a fixed mask for this exact workload. Each round runs all three builds and both policies. The six build orders repeat twice over twelve rounds, and the first policy alternates by round. There are 36 matched pairs. These observations are a fresh sample.

Each case uses three consecutive native processes.

1. Create the provider and four empty receivers. Release admitted clients from one barrier. Compare each output and each retained chunk with the original bytes. A failed call must leave no published path. Close all handles and exit.
2. Reopen the same four databases and check equality of their complete chunk bitmaps, manifest flags and publication flags with the prior exit. Keep the same version. Start only the requests without publications. Check every output, successful native receipt and retained chunk again. The first service has exited. Unused time and allowance do not carry over.
3. Move the provider directory out of its expected location and launch a fresh client process with no server and an empty peer list. For every completed publication reopen its database twice, each time materializing a new output. Require the exact file, 16 cache hits, zero connections, zero requests and zero received bytes.

The Rust probe validates file and chunk bytes. The Python checker reads their recorded state and verifies the schedule, counters, receipt arithmetic, service limits and cross-process continuity. The four entries in each state vector correspond to clients 0 through 3. Bits 0–15 mark verified chunks, bit 16 marks the pinned manifest and bit 17 marks the exact published output. Offline read records contain client ID, pass, elapsed nanoseconds, cached chunks, dials, requests and received bytes. Failure receipts remain null. The service counts all bytes it sent, including partial responses. Local verification reads are separate from network traffic.

## Observations

The denominators below count the four original demands once per case. The 123 initial errors came back through the native I/O path as the service ran out of response capacity. No connection was dropped for worker overload. Each unsuccessful client retained verified chunks.

| Measure | All at once | Reserve first |
| --- | ---: | ---: |
| Original demands | 144 | 144 |
| First-window starts | 144 | 108 |
| First-window publications | 21 | 108 |
| Initially deferred | 0 | 36 |
| Initial unsuccessful calls | 123 | 0 |
| First-window response bytes | 28,416,852 | 28,416,852 |
| Second-window publications / starts | 123 / 123 | 36 / 36 |
| Verified chunks reused by second-window clients | 1,356 | 0 |
| Newly downloaded chunks in second window | 612 | 576 |
| Second-window response bytes | 10,033,869 | 9,472,284 |
| Both windows, response bytes | 38,450,721 | 37,889,136 |
| Both windows, accepted connections | 267 | 144 |
| Cumulative publications | 144 / 144 | 144 / 144 |
| Unfinished after two windows | 0 | 0 |
| Subsequent offline reads | 288 | 288 |

In each all-at-once case the initial caches together retained 47 of 64 chunks. The next window required 17 missing chunks plus an 11-byte inventory reply per returning client. Four clients retried in 20 cases, three in 11 and two in five. The observed second-window total is `36 × 17 × 16,393 + 123 × 11 = 10,033,869` response bytes. Compared with a hypothetical cold replacement of those same 123 requests at 263,119 bytes each, preserving the caches reduced the byte requirement by 22,329,768 bytes, about 69.00%. This is a cost calculation. No additional cold transfer group was timed.

With reservations exactly one deferred client started cold in the second window of each case. Each client position was deferred three times per build. The second-window total is `36 × 263,119 = 9,472,284`. The actual difference across both windows was 561,585 bytes, or 1.46% of the all-at-once total. The difference equals 36 × 15,562 bytes of first-window egress beyond complete frames, plus 123 × 11 bytes of repeated inventory replies. Neither group paid to fetch a previously published file again.

## Timing

Each burst runs from the first active client entering its native fetch until the last active call returns, including failures. The final column takes the median of paired sums of the two burst durations within each case. It excludes process startup, setup, reopening checks, shutdown, final offline reads and any intervening queue delay. It is not a continuous end-user latency measure.

| Build | Policy | First publications / 48 | Second publications | First median ms | Second median ms | Median sum ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Original | All | 0 | 48 | 626.092 | 268.635 | 903.852 |
| Original | Reserve | 36 | 12 | 852.135 | 802.950 | 1,685.416 |
| TCP_NODELAY | All | 12 | 36 | 21.644 | 14.800 | 45.189 |
| TCP_NODELAY | Reserve | 36 | 12 | 27.820 | 13.535 | 42.812 |
| Coalesced | All | 9 | 39 | 24.340 | 13.409 | 36.771 |
| Coalesced | Reserve | 36 | 12 | 27.820 | 14.724 | 40.905 |

The longest timed client call lasted 1,056.526 ms and the longest native service invocation 1,069.005 ms. All fit the configured overall windows. A preliminary setup check held the listener in the coordinating thread after the service exited. A failed client then waited roughly three seconds. The recorded series started after the harness was corrected to give the service sole ownership of the listener, as in the earlier probe. The setup check is excluded from the measured counts.

The result depends on a fixed version, stable local storage and a second service window with no new arrivals. The client scheduler immediately starts the next process. This exercise covers clean process exit and reopening on one machine. It does not establish power-loss durability, a queueing guarantee under continuing arrivals, independent-provider availability, wide-area performance, a model upgrade decision or consensus throughput.
