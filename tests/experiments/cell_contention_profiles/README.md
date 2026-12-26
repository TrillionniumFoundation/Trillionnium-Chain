# Concurrent cold Cell transfers under one shared server budget

This experiment measures complete publications and partial cache progress for four simultaneously released clients. Each burst uses one fresh TCP server and one independent empty SQLite cache and output path per client. The two candidates are isolated patches. The public checkout, source inventory and normal tests remain untouched.

## Reproduce

Run these commands from the repository root. The first four commands require only Python 3.8+ and the contents of this directory.

```sh
D=tests/experiments/cell_contention_profiles
python3 -B "$D/verify.py"
python3 -B "$D/verify.py" --capacity
python3 -B "$D/bound.py"
python3 -B "$D/test_verify.py"
```

The checker reads the [first](bursts-01.jsonl), [second](bursts-02.jsonl) and [third](bursts-03.jsonl) main files in order. Each covers four full rounds. The [first](capacity-01.jsonl) and [second](capacity-02.jsonl) capacity files each cover six full rounds. Only the first file in each series has a build header. The checker verifies the reconstructed byte stream against the original SHA-256 after normalizing CRLF to LF. You can also reconstruct either stream using `cat "$D"/bursts-*.jsonl > main.jsonl` or `cat "$D"/capacity-*.jsonl > comparison.jsonl`.

To run the native probe, also keep the sibling `cell_transport_profiles` and `cell_coalesced_profiles` directories. Use Git, a native C toolchain, Cargo, writable temporary storage, loopback TCP and a fresh or dedicated Cargo target directory. Use the same environment for all three builds.

```sh
D=tests/experiments/cell_contention_profiles
export CARGO_BUILD_JOBS=1
python3 -B "$D/run.py" --offline > measured.jsonl
python3 -B "$D/verify.py" measured.jsonl
python3 -B "$D/run.py" --offline --capacity > capacity-measured.jsonl
python3 -B "$D/verify.py" --capacity capacity-measured.jsonl
```

Omit `--offline` if Cargo needs to download the locked dependencies. The reference used public commit `660e56ddb933c9a30740599d86ea932d07dc6f5e`, Linux x86_64, Rust 1.95.0, shared CPU and tmpfs. The reference main run used three Cargo release builds. To avoid another large build on the shared host, the capacity control linked the second entry point with `rustc --edition 2021 -C opt-level=3` against copies of those three Cargo release libraries and the original tempfile and serde_json libraries. Its header records the library digests. The replay commands use Cargo to rebuild from source. Executable hashes and timing will vary.

## Fixed workload and counters

The probe retains the previous synthetic 256 KiB payload, 16 distinct 16 KiB chunks, one peer, client parallelism 2, a 3 second request and connection limit, and a 10 second service and per-client overall deadline. Each client has 64 allowed connection attempts, 64 frame attempts and a 2 MiB receive limit. The service allows 64 accepted sockets, 32 read slots per connection and 128 total slots. This last limit was raised from 64 in the single-client study because four TCQ3 sessions alone need 72 complete replies. The same 128-slot setting applies to every comparison.

The native service starts before a four-party barrier releases the clients. Timestamps include the native fetch through publication or return of an error. The burst duration runs from the first client entering its fetch to the last client returning. Each row records actual start offsets, so delayed scheduling remains visible. A barrier cannot guarantee simultaneous arrival at the listener. Startup, final byte comparisons, shutdown and cache reopening are outside the timed interval.

Each 12-round series uses each order of original, [TCP_NODELAY](../cell_transport_profiles/nodelay.patch) and [coalesced](../cell_coalesced_profiles/coalesce.patch) builds twice. Each arm uses a separate process per round. Profiles alternate first position. In the main series each order of the three resource conditions occurs twice. The capacity series reverses the order of three and four workers every two rounds. These are shared-host observations with correlated clients in each burst.

| Series | Workers | Shared egress limit | Purpose |
| --- | ---: | ---: | --- |
| Main | 2 | 2,097,152 B | Observe bounded admission |
| Main | 4 | 2,097,152 B | Permit all four transfers |
| Main | 4 | 789,357 B | Observe contention for egress |
| Capacity | 3 and 4 | 789,357 B | Compare admission limits at identical egress |

The Rust probe checks the pinned manifest, original file bytes and native success receipt. On failure it checks that no output was published. Every receiving database is closed and reopened read-only and all retained chunks are compared to their original bytes. A failed native fetch has no client transfer report. Its receipt stays null. Retained cache contents give a lower bound on its wire cost. Server bytes include partial responses. Read slots include admitted reads of incomplete frames, including the read that observes a closed connection. Overload counts refer to accepted sockets dropped for lack of workers.

`verify.py` checks recorded identities, each position of both schedules, connection limits, read slots, service egress, successful transfers and cache lower bounds. For bursts with four publications it requires exact equality between server bytes and all four client receipts. The Rust checks require a native rerun to reconfirm file and cache bytes. Raw reports contain no model weights or socket addresses.

## A bound on useful completions

One manifest costs 820 response bytes, one complete chunk costs 16,393 and a successful TCQ3 inventory costs another 11. A complete cold transfer therefore uses 263,108 bytes on TCQ2 or 263,119 on TCQ3 for this payload. The limited budget is exactly three TCQ3 transfers. Once four manifests have been delivered, even ignoring all inventory and partial frames, the remaining allowance can cover only

\[
\left\lfloor\frac{789357-4\times820}{16393}\right\rfloor=47
\]

complete chunks. Each publication needs 16 chunks. At most two clients can finish under those conditions. Three active clients could fit 48 chunks and all three TCQ3 inventories. This bound applies only to the stated cold caches, distinct chunks and native frame sizes. No assumption of simultaneous admission appears in the arithmetic.

`bound.py` enumerates the possible distributions of the maximum block count. At 47 blocks, spreading them as 11, 12, 12 and 12 maximizes Jain's progress index and finishes zero files. Giving out 0, 15, 16 and 16 can finish two. The measured progress index for a burst uses committed chunk counts, J = (Σx)² / (4Σx²). A burst with zero total progress is excluded from this statistic. The success count is always reported separately. Client slots label newly spawned local threads. They cannot establish fairness over repeated requests from stable identities.

## Recorded deliveries

The main series covers 216 bursts and 864 client attempts. The second series covers another 144 bursts and 576 client attempts. Each per-build table entry uses 12 bursts and 48 client attempts. The latency columns cover successful publications only, with the nearest-rank p95. A short refusal time cannot improve those percentiles. The rate divides all successfully published MiB by the sum of the timed burst durations, excluding setup and teardown. It describes this probe only.

### Main series with 2 MiB shared egress

| Profile | Workers | Build | Published | Overloaded sockets | Median ms | p95 ms | Published MiB/s |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| TCQ2 | 2 | baseline | 24/48 | 24 | 728.501 | 960.941 | 0.64 |
| TCQ2 | 2 | nodelay | 24/48 | 24 | 11.676 | 61.989 | 14.50 |
| TCQ2 | 2 | coalesced | 24/48 | 24 | 15.180 | 41.146 | 23.66 |
| TCQ2 | 4 | baseline | 48/48 | 0 | 732.091 | 787.363 | 1.33 |
| TCQ2 | 4 | nodelay | 48/48 | 0 | 19.254 | 71.990 | 27.92 |
| TCQ2 | 4 | coalesced | 48/48 | 0 | 15.602 | 141.381 | 22.19 |
| TCQ3 | 2 | baseline | 24/48 | 24 | 794.800 | 883.898 | 0.61 |
| TCQ3 | 2 | nodelay | 24/48 | 24 | 19.349 | 42.491 | 20.04 |
| TCQ3 | 2 | coalesced | 24/48 | 24 | 12.124 | 35.835 | 22.65 |
| TCQ3 | 4 | baseline | 48/48 | 0 | 777.859 | 968.530 | 1.22 |
| TCQ3 | 4 | nodelay | 48/48 | 0 | 25.871 | 77.354 | 23.47 |
| TCQ3 | 4 | coalesced | 48/48 | 0 | 17.180 | 86.085 | 27.89 |

### Same 789,357 byte limit with varying worker counts

The four-worker main and capacity columns come from separate runs on the same host. The three-worker and four-worker capacity columns share the same round schedule. The final two columns give median per-burst progress indices for the capacity comparison.

| Profile | Build | Main 4 | Capacity 3 | Capacity 4 | Progress J at 3 | Progress J at 4 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| TCQ2 | baseline | 0/48 | 36/48 | 0/48 | 0.7500 | 0.9986 |
| TCQ2 | nodelay | 12/48 | 36/48 | 10/48 | 0.7500 | 0.9025 |
| TCQ2 | coalesced | 6/48 | 36/48 | 10/48 | 0.7500 | 0.8965 |
| TCQ3 | baseline | 0/48 | 36/48 | 0/48 | 0.7500 | 0.9986 |
| TCQ3 | nodelay | 9/48 | 36/48 | 12/48 | 0.7500 | 0.8865 |
| TCQ3 | coalesced | 14/48 | 36/48 | 9/48 | 0.7500 | 0.9266 |

### Sender ledger totals across profiles and builds

| Series | Workers | Budget B | Accepted | Overloaded | Read slots | Completed responses | Sent B | Published files |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Main | 2 | 2,097,152 | 288 | 144 | 2,664 | 2,520 | 37,888,344 | 144/288 |
| Main | 4 | 789,357 | 288 | 0 | 4,102 | 3,816 | 56,833,704 | 41/288 |
| Main | 4 | 2,097,152 | 288 | 0 | 5,328 | 5,040 | 75,776,688 | 288/288 |
| Capacity | 3 | 789,357 | 288 | 72 | 3,960 | 3,780 | 56,832,516 | 216/288 |
| Capacity | 4 | 789,357 | 288 | 0 | 4,099 | 3,816 | 56,833,704 | 41/288 |

## Interpretation

With ample egress the two-worker service rejected half the accepted sockets. With four workers all 288 calls in that condition published the exact file. Both small-response treatments reduced the observed median and p95 against the original under these conditions. The coalesced build had lower medians than TCP_NODELAY with four workers but higher p95 values for both protocols. The local measurements do not establish a production default.

Under the tight quota the four-worker service spent every byte in each burst in both series. Each burst recorded four manifests and exactly 47 retained chunks. The original build produced no publication in these bursts, even as the median progress index approached 1. In the capacity comparison, three workers yielded more complete files than four in all 72 matched cases. Three workers refused one connection in each burst. The other three clients finished in full. With four configured workers one capacity burst reached a measured peak of only three active workers. All four clients still obtained a manifest.

The maximum observed difference between client start times was 6.961 ms in the main series and 26.711 ms in the capacity series. The same total of 41 completions with four workers under the tight cap appeared in each series, with differing results by build. Partial chunks can help future resumes. The current score only credits files published by the end of this burst.

A next test could admit work according to the remaining cost of complete transfers and retain a bounded queue across service windows. Measure age and completion for repeatedly deferred clients alongside the byte ledger. A fixed three-worker cap would be inappropriate when all four clients fit. These runs exercised one host and one preselected source. They do not measure cross-host throughput, repeat-user starvation, competing providers with partial copies, model quality, chain throughput or data availability guarantees.
