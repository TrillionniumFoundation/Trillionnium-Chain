# Paired Cell transport experiment

The experiment asks whether TCP_NODELAY on accepted persistent service sockets changes cold retrieval latency for an identical synthetic file. It compares two optimized builds from one checkout. The optional [patch](nodelay.patch) is applied inside a temporary copy for the second build only. The checkout, its source inventories and the existing native tests remain unchanged.

## Reproduce

Use Python 3, Git, Cargo, a native C toolchain for bundled SQLite, a writable temporary directory and local TCP. The reference environment used Linux x86_64, Rust 1.95.0 and revision `660e56ddb933c9a30740599d86ea932d07dc6f5e`. Run from the repository root.

```sh
python3 tests/experiments/cell_transport_profiles/run.py --offline > paired.json
```

Omit `--offline` if the dependencies in Cargo.lock still need to be fetched. The runner checks the original and edited SHA-256 digests of `network/persistent.rs`. It refuses to apply this particular experiment to an unreviewed revision of that implementation. The probe is an ordinary Cargo example using public M09 calls.

## Design and interpretation

The benchmark uses a 256 KiB synthetic payload, one loopback provider, one empty receiving SQLite cache per observation, a server-ready signal, parallelism 2, 4 server workers and fixed request and overall timeouts of 3 and 10 seconds. Cache creation, server startup, post-fetch file comparison and shutdown are outside the timed interval. Each native fetch is timed through publication. The harness then checks the exact bytes and the connection, response and transfer accounting. Any failed retrieval invalidates the run.

Each of 12 rounds runs both builds in separate processes. Baseline runs first on even rounds, the candidate first on odd rounds. Within each round the same two chunk sizes and three transport profiles run in the same order in both arms. The first chunk size alternates and the six profile permutations each occur twice. This gives 12 paired samples per condition and 144 successful fetches for a complete report. The untouched TCQ1 path is a timing control. Compare the paired medians and all raw observations. Independent host load, operating-system caches, scheduler jitter and storage sync time remain uncontrolled.

The baseline writes its 9-byte response header and body separately in `src/cell/network.rs` lines 965–995. Persistent clients wait for the response before the next request. The candidate requests immediate transmission of small server writes after accepting a persistent connection. A timing change is evidence about this socket setting in this workload. It does not establish the precise kernel mechanism or predict WAN performance. TCQ3 inventory is a scheduling hint whose value for competing partial providers cannot be measured with one complete source.

The treatment exits the serving loop with an error if the socket option cannot be set. Review portability, packet counts, CPU use, congestion and p95/p99 latency across multiple hosts before considering production adoption. A release would need separate source-inventory and qualification updates. This experiment changes no permission, model, storage, consensus or economic policy.

## First paired observations

The [sampled report](paired.json) retains all 144 observations, per-build identities and the lockfile digest. Time values below are medians in milliseconds for the native fetch through publication. The count in the final column compares matched observations at the same round and chunk size. In the TCQ1 control both builds execute the unchanged single-request path.

| Chunk size | Profile | Original | Candidate | Lower candidate time |
| --- | --- | ---: | ---: | ---: |
| 16 KiB | TCQ1 | 15.355 | 19.145 | 4 of 12 |
| 16 KiB | TCQ2 | 789.643 | 19.679 | 12 of 12 |
| 16 KiB | TCQ3 | 990.940 | 19.389 | 12 of 12 |
| 64 KiB | TCQ1 | 7.362 | 7.581 | 8 of 12 |
| 64 KiB | TCQ2 | 11.292 | 11.952 | 4 of 12 |
| 64 KiB | TCQ3 | 60.814 | 8.881 | 12 of 12 |

The largest shift appeared for 16 KiB persistent transfers. The 64 KiB TCQ2 condition showed no latency improvement. All paired response counts, protocol response bytes and connection counts matched. Packet counts below the protocol layer were not measured. This is a local timing experiment under shared CPU load, with 12 paired observations per condition. It cannot establish production throughput.
