# Historical storage matrix: independent raw-data readback

2026-12-22. The pinned historical archive was retrieved and independently recomputed. No native benchmark or archived program was executed. All twelve groups match the archived readout and the 22221 development-plan summary; no numerical discrepancy was found. Source-thread CPU and wall-goodput are both lower in every candidate group. This closes a raw-data provenance gap, not a performance or production qualification gate.

## Recomputed results

Each group has n=3 per run. CPU is the sum across participating source threads for each observation, followed by the median across its three observations.

| Payload MiB | Work | Mode | Baseline MiB/s | Candidate MiB/s | Goodput change | Baseline CPU ms | Candidate CPU ms | CPU change |
|---|---|---|---:|---:|---:|---:|---:|---:|
| 8 | off | window_w64 | 25.284875 | 17.213907 | -31.920144% | 32.787242 | 25.572647 | -22.004275% |
| 8 | off | parallel_1_w64 | 24.617438 | 19.598717 | -20.386854% | 31.703523 | 25.916397 | -18.253889% |
| 8 | off | parallel_2_w64 | 37.930745 | 19.720159 | -48.010094% | 48.964633 | 38.133564 | -22.120188% |
| 8 | on | window_w64 | 25.064882 | 6.373091 | -74.573623% | 32.916222 | 28.918519 | -12.145085% |
| 8 | on | parallel_1_w64 | 24.840271 | 17.293483 | -30.381263% | 32.029763 | 25.568919 | -20.171376% |
| 8 | on | parallel_2_w64 | 37.695618 | 23.218792 | -38.404532% | 47.919763 | 40.878436 | -14.693994% |
| 32 | off | window_w64 | 27.483631 | 16.062526 | -41.556025% | 130.081818 | 107.762254 | -17.158097% |
| 32 | off | parallel_1_w64 | 27.204696 | 19.543685 | -28.160618% | 126.381822 | 103.583274 | -18.039420% |
| 32 | off | parallel_2_w64 | 47.251229 | 20.998268 | -55.560376% | 188.704508 | 156.149186 | -17.252011% |
| 32 | on | window_w64 | 28.168366 | 17.668941 | -37.273814% | 132.677237 | 108.516749 | -18.209972% |
| 32 | on | parallel_1_w64 | 27.359815 | 17.509620 | -36.002418% | 130.733488 | 108.089515 | -17.320714% |
| 32 | on | parallel_2_w64 | 47.173412 | 19.979102 | -57.647536% | 193.426296 | 163.467008 | -15.488736% |

Goodput changes range from -74.57362277945145% to -20.386854020696198%; source CPU changes range from -22.120188259146147% to -12.145084572585517%. All observations and ranges are retained in independent_readback.json.

## Denominator and provenance

Baseline commit: 120028cc1ec2212e714c9db599973da88e0c73ef. Candidate commit: 50ac96cddeb58521d411517573a1e55423b12999. Neither this readback nor the archive establishes integration into the HIA branch.

Each run retains 42 records: two registrations, 36 observations, and four source-final records. The fixed matrix is 8/32 MiB × off/on × three modes × three repeats. Four final records cover eight cumulative network owners and four work owners per run. The reader checks sample uniqueness, original time bounds, owner before/after continuity, operation identities, budgets and final states.

Per run: 754974720 verified logical payload bytes (720 MiB of repeated workloads, not a unique model size); 755589816 client-received protocol bytes; 789852 client-sent protocol bytes. Every corresponding observation has equal protocol byte and staging values across runs. Reserved read/hash credits are accounting values, not physical I/O measurements.

The summed measured wall intervals are 25246620019 ns and 52711564464 ns; their post-fetch tails sum to 466064 ns and 511119 ns. Whole-program receipt elapsed values are 26852058957 ns and 63473438296 ns. These heterogeneous interval sums are descriptive totals, not a new throughput metric; their differences do not identify a bottleneck.

## Observable boundaries

Client/source protocol bytes are independently recomputable from raw snapshots. Raw directional proxy counters were not emitted: their equality is a historical native assertion, not an independently reconstructed endpoint in this readback. Protocol bytes exclude some TCP/IP overhead; per-row physical I/O and RSS were not measured.

The observer uses the same start clock for client_fetch_wall_ns at L328 and complete_transfer_wall_ns at L345–346. It joins proxy/source completion between those samples. An additional observer destination.verify_complete at L381 occurs after the complete timer was sampled; native fetch readback remains inside its own interval. Source-thread CPU includes accept/serve, whereas budget CPU excludes caller accept/wait. These CPU scopes are not interchangeable or mutually exclusive stages.

The experiment uses one physical host, loopback plus a 20 ms RTT proxy, bounded queues, no configured loss/bandwidth, warm/unspecified source OS pages and a fresh destination SQLite per row. Only one synthetic tensor member is transferred. N=2 doubles total window and staging capacity. Sequential shared-host samples do not establish a causal slowdown, WAN performance, full-model loading, independent failure domains, long-term availability, TPS or effective learning.

## Integrity and validation

Archive: 182460 bytes; 197 members; SHA256 02f7d1e40ae5f52e408b55f0eda61da3c0920444f708cb59dcb2605d9c2da92a. Three bounded chunks used one pinned source version and independent chunk checks. All member paths, duplicate names, links/special files and size limits were reviewed before selected reads. The reader performs bounded decompression, reads only 18 named JSON/JSONL members and checks their archived manifest sizes/digests. It does not use extractall or execute any archived program.

The original archive and retrieval paths/accounts/endpoints remain in the private delivery bundle. Public files contain only derived nonprivate records, source bindings and a sanitized validation receipt. The original source/binary before/after identity receipts agree; this turn did not rerun the old binary or revalidate the operator entire approximately 4 GB worktree. Source_binding.json separately records actual Git reads of observer/fixture/sources at each pinned commit; their SHA256 values match the raw registration.

Baseline raw SHA256: 97a55742a75678d42a9ca5ce1f63a6bd23569963e797ef91c4fbd3f4d306175e. Candidate raw SHA256: 1a413ac32fe870e70f17b3a7374c20f4a84b76609e58632bf4ab666935491be1. Shared observer-source SHA256: 5f88ea52fe523b43f9b102f75595036e336799f93c9fc30c8843fbdfe67ed151.

Actual arithmetic exit code 0; eight real-data/refusal controls passed, including missing/duplicate samples, counter reset, inconsistent endpoint bytes, invented rates, negative post-fetch intervals and a false existing readout. Controls mutate only in-memory copies. Native benchmark count remains zero and all production/whole-chain qualifications remain disabled.

Reproduction requires the private archive:

```sh
python3 read_matched_archive.py /path/to/private-archive.tar.xz
```

Fixed sources: [development plan](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/22221d7b09148d8a1a145f853d28135c086acbc7/docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md#L18338); [observer timing](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/50ac96cddeb58521d411517573a1e55423b12999/trillionnium/crates/trnm-data-availability/examples/parallel_throughput_observer.rs#L328).
