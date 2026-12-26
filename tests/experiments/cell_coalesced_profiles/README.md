# Persistent Cell response assembly experiment

Can small TCQ2 and TCQ3 replies avoid a long local delivery delay without setting a socket option? This comparison reuses the [same probe](../cell_transport_profiles/profiles.rs) for three independent optimized builds on revision `660e56ddb933c9a30740599d86ea932d07dc6f5e`. Both candidate patches remain isolated. The underlying checkout and release inventories stay unchanged.

## Reproduce

Use Python 3.8+, Git, Cargo, a native C toolchain for bundled SQLite, a writable temporary directory and loopback TCP. Keep the sibling [transport experiment](../cell_transport_profiles/) in place. Use a fresh or dedicated Cargo target directory. Run from the repository root.

```sh
python3 -B tests/experiments/cell_coalesced_profiles/verify.py
python3 -B tests/experiments/cell_coalesced_profiles/check_budget.py --offline
python3 -B tests/experiments/cell_coalesced_profiles/run.py --offline > three.json
python3 -B tests/experiments/cell_coalesced_profiles/verify.py three.json
```

The first command verifies the [recorded observations](three.json) using Python alone. The other commands exercise the budget boundaries, rerun the timed comparison in a temporary tree and check the new observations. Omit `--offline` if Cargo needs to fetch dependencies. The runners verify the digests of both relevant source files before each build. The verifier checks the probe and lockfile digests, three distinct reported executable identities, schedule, workload, observed counts and summaries.

## Measurement

Each matched round runs the original, [TCP_NODELAY](../cell_transport_profiles/nodelay.patch) and [coalesced](coalesce.patch) binaries in separate processes. The six orders of these builds occur twice over 12 rounds. All three builds in each round follow the same six-condition schedule, alternating the first chunk size by round and cycling through the six profile orders twice. Each observation fetches the same synthetic 256 KiB through one loopback provider into an empty SQLite cache. Client parallelism is 2, server workers 4, request timeout 3 seconds and overall timeout 10 seconds. Only the native fetch through publication is timed. Server setup, cache creation, final output comparison and shutdown are outside that interval.

The reference environment used Rust 1.95.0, Linux x86_64, shared CPU and temporary storage on tmpfs. All 216 transfers passed the byte comparison and accounting checks. The table shows median elapsed milliseconds and counts of rounds with lower time for coalescing than the indicated comparator. Each count has denominator 12. TCQ1 follows the same single-request path in all builds.

| Chunk size | Profile | Original | TCP_NODELAY | Coalesced | Faster than original | Faster than TCP_NODELAY |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 16 KiB | TCQ1 | 9.554 | 11.720 | 15.554 | 3 | 5 |
| 16 KiB | TCQ2 | 736.854 | 8.877 | 11.046 | 12 | 4 |
| 16 KiB | TCQ3 | 789.641 | 11.506 | 13.715 | 12 | 5 |
| 64 KiB | TCQ1 | 8.258 | 7.186 | 7.037 | 7 | 6 |
| 64 KiB | TCQ2 | 11.207 | 9.117 | 6.076 | 10 | 9 |
| 64 KiB | TCQ3 | 50.610 | 7.279 | 7.825 | 12 | 6 |

For 16 KiB chunks, coalescing reduced time against the original in every persistent pair. Median paired savings were 724.030 ms for TCQ2 and 775.051 ms for TCQ3. TCP_NODELAY was faster in most of those pairs. One coalesced TCQ2 observation took 211.846 ms. The unchanged TCQ1 control also varied, and smaller differences need replication under controlled host load. A 64 KiB chunk body is too large to coalesce, although the manifest and inventory can still qualify. This experiment did not measure syscall or packet counts, CPU time, fairness, wide-area behavior or model execution.

## Semantics and tradeoffs

The original `src/cell/network.rs` writes a 9-byte header and the response body separately. For TCS2 and TCS3 with a present body of at most 16 KiB the candidate copies both into a single temporary buffer and passes it to the existing write loop. A short socket write can still require additional writes. Larger bodies and absent bodies retain the original behavior.

The original absolute deadline, remaining-time check and response budget operations remain in place. Let A be the available allowance, R the total outstanding reservations and C the bytes sent. Reserving r moves r from A to R. Completing a write of n bytes removes r from R, adds n to C and returns r − n to A. Thus A + R + C stays constant for 0 ≤ n ≤ r ≤ A at reservation time. Failure completes with zero bytes. Coalescing can reserve up to 16,393 bytes at once in place of first reserving 9 bytes. This changes the interleaving possible between workers and adds an allocation and copy per eligible reply. The accounting argument alone cannot establish fairness or latency for concurrent users.

The public [budget test](reply_budget.rs) exercised a 16 KiB chunk with allowances of 1, 8, 9, 10, 16,392 and 16,393 bytes. All 36 combinations across three builds and two protocols delivered the exact expected prefix with one connection and one request attempt. Only the full 16,393 bytes counted as a complete response. These are quota-imposed truncations. The test does not force the kernel to produce short writes. On a separate temporary copy with only `coalesce.patch` applied, the following existing tests also passed, 80 library and 5 CLI cases.

```sh
cd trillionnium
cargo test --offline --locked -p trnm-data-availability --lib 'cell::network::' -- --test-threads=1
cargo test --offline --locked -p trnm-data-availability --test cell_persistent_cli -- --test-threads=1
```

The TCP_NODELAY candidate sets the option after counting the connection, taking the read-only store and fixing the connection deadline. A setting failure drops that connection and store without reserving a request or response byte for it. The loop stops accepting, joins admitted workers, then returns an error without an aggregate report. This is a source-level observation. The reference host did not exercise that failure. Coalescing avoids that dependency. Evaluation on additional operating systems, storage types and networks with competing workers is still needed before choosing a default.
