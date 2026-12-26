# Two providers for one Cell member in a pinned warm update

A native M09 TCQ3 receiver assembled two changed matrices from pairs of processes with disjoint payload inventories. It reused previously verified generation 2 bytes and read generation 3 under fresh development authorization. The same release was verified and read in a new process after every provider stopped and its store was removed.

This is a local synthetic interoperability test on public snapshot `984ab6ad177ad2cdf275f7890b427a0ae957b1a1`. All addresses are explicit IPv4 loopback. The processes share one host. No WAN discovery, independent operators, persistent retention, uninterrupted service, deadline in abstract slots, production key management or model quality is inferred.

## Existing public interfaces

In `trillionnium/crates/trnm-data-availability/src/cell/` the two transports provide different services.

* In `bep52_peer.rs` around lines 496–564 and 646–685, the pinned downloader reads the CAS and visits configured peers for missing chunks. The existing local `CellBep52SeedV1::prepare` around line 697 requires a complete file. Its service advertises every piece around line 775. Two ordinary complete seeds do not, by themselves, demonstrate a split of the first successful download.
* In `network/availability.rs`, `serve_page` answers an inventory query from the actual CAS. The TCQ3 persistent service in `network/persistent.rs` can serve present pieces of a declared member. The scheduler in `network.rs` around lines 530–620 obtains inventory hints, downloads verified chunks with bounded parallelism and commits batches through a single writer.
* In `version/network.rs` around lines 175–321, `fetch_complete_version` validates the owner-declared TCV1 union and keeps one transport reservation across model and environment members. It requires a fresh complete readback. It grants no permission to use a version.

The runner uses those APIs unchanged. The external Rust code supplies only a temporary test harness, process control, owner-material handling and observations.

## Cases and authorization boundary

Four cycles each begin with a complete generation 2 download through the existing direct BEP52 probe. That generation is verified, read, reopened and checkpointed. Only a copy of the receiver SQLite file, the public parent link and expected commitments are used as the starting state for each generation 3 trial. The original issuer files and provider stores are removed.

The synthetic version has three F32 matrices of shape [128, 1024], a composition and a runtime, totalling 1,573,202 bytes in 101 pieces. The previous cache covers 68 pieces. Each changed matrix needs 16 new 16 KiB pieces at indices 8 through 23. The 30-byte runtime is new. The exact new payload is 524,318 bytes. The four cases occur once at each position in four balanced orders.

| Case | Matrix provision per changed member | Providers including runtime |
|---|---|---:|
| direct | Existing BEP52 direct path with a complete matrix per seed | 3 |
| intact | TCQ3 with a complete matrix per provider | 3 |
| sparse | TCQ3 with only the 16 missing pieces per provider | 3 |
| split | TCQ3 with 8 even indices on one process and 8 odd on another | 5 |

Every TCQ3 provider has payload from exactly one member. Each receives all three changed member declarations for normal inventory responses, including empty inventories for unrelated members. The three TCM1 encodings total 3,111 bytes per provider. The provider closes and reopens its own file, checks all three declarations and the exact presence of every position, and reports its role and mask before serving. No split provider receives another provider's missing data. The controller creates the synthetic inputs and the receiver eventually holds both complete payload sets.

The TCQ3 client validates all five supplied declarations against the pinned release and stages them in its own private cache before requesting payload. The native TCQ3 path checks the chunks and complete TCV1 version. Before loading, the test also invokes the original `fetch_cell_bep52_with_content` for each file with no peer endpoints. All five calls must recover every piece from cache and verify the stronger pinned TCV2 content without any connection. This validation is after TCQ3 cache insertion. BEP52 direct validates stronger content on its own download path. These differ in verification timing and storage behavior.

Every trial has a fresh transient development issuer and expected public pins. The same native CPV4 check, `content_at`, CTS1 selection, admission and typed tensor access are required after retrieval. The second process repeats CPV4 and all F32 reads with that trial's grant after provider removal. Fixture times are 120 and 121. The Python verifier independently checks all expected tensor values through their ordered digests and verifies the template, release, cache and ledger observations. The records contain lengths and digests of the issuer artifacts, with no signing material. Native execution is necessary to repeat signature verification.

## Budgets

The direct reference uses its original five member reservations, each allowing one connection, 1 MiB per direction, 256 messages and a 3 s request timeout. Its two completely cached members use no connections. The TCQ3 profiles use the same whole-version reservation across all three cases. The two protocol profiles have different quota units and validation paths.

| TCQ3 constraint | Limit |
|---|---:|
| Aggregate connections, requests, requests per connection | 5, 64, 32 |
| Aggregate application response bytes | 1,048,576 |
| Receiver workers and largest member bytes | 2 and 524,376 |
| Whole-version read allowance | 1,573,202 bytes and 101 pieces |
| Request and fixed connection lifetime | 3 s |
| Transport deadline and outer receiver deadline | 10 s and 20 s |
| Server workers, accepted sockets and read slots per source | 1, 1 and 32 |
| Service deadline and readiness poll | 30 s and 10 s |

Each intact or sparse matrix provider has a 300,000-byte response limit. Each split matrix provider has half of that. The runtime source has 256 bytes. The aggregate TCQ3 source ceiling stays at 600,256 bytes. No new reservation is created for a subsequent member of the same release. The cache-only content checks cannot phone another source. All validation is local and uses the original outer deadline with cooperative filesystem deadlines. The machine used ext4, Rust 1.95.0, one build job and nice +10.

## Observations

All four cases completed 4/4. The four cold primers also completed. In total 20 releases completed over 76 connections, with 14,681,896 newly acquired payload bytes, 14,704,724 application RX bytes and 33,888 application TX bytes. The 40 authorized reads covered 15,728,640 F32 elements. All TCQ3 candidate observations reported 68 cache hits, 33 downloads and zero rejected responses. The native supplier sets matched every assigned process. All providers exited normally. The local journal preserves completed receiver observations before the admission assertion, including a native transport failure report should that path return one. Unexpected harness failures stop a run. No first-pass trial was replaced or retried in this capture.

### Per candidate transfer

| Case | TCP | TCQ3 requests | RX bytes | TX bytes | Largest source RX contribution | Provider payload | Provider CAS logical bytes |
|---|---:|---:|---:|---:|---:|---:|---:|
| direct | 3 | n/a | 525,744 | 978 | 262,687 | 1,048,782 | 1,054,133 |
| intact | 3 | 42 | 524,729 | 1,608 | 262,326 | 1,048,782 | 1,060,547 |
| sparse | 3 | 42 | 524,729 | 1,608 | 262,326 | 524,318 | 534,995 |
| split | 5 | 48 | 524,805 | 1,866 | 131,182 | 524,318 | 541,409 |

For TCQ3, the receiver reports actual response bytes. The service records actual sent bytes, completed responses and charged read slots. The verifier independently derives request bytes from the exact complete frame counts. Each process receives three inventory requests at 43 bytes each. Their responses are 9-byte headers with 5, 5 and 1 bytes respectively. A piece uses a 37-byte request and 9-byte response header plus the payload. The server charges one final read slot at EOF without an extra request frame. Compared with sparse, split adds 76 received and 258 sent application bytes while reducing maximum egress from 262,326 to 131,182 bytes. The two extra providers each carry all three declarations.

Local setup traffic is separate. Seed input JSON totals 2,103,873, 2,116,877, 1,067,693 and 1,080,225 bytes respectively. Receiver request JSON sizes here are 54,046, 54,066, 54,066 and 54,077 bytes. Each new issuer and each reopening receives a 41,526-byte owner JSON input. CPK2 and CPV4 files total 5,620 bytes per trial. These local counts include synthetic fixture serialization and are not a distribution protocol. Peer totals exclude transport headers, host IPC, filesystem writes, issuer provisioning and process output.

### Per candidate time

Time columns are medians in milliseconds over four candidates. The rate divides the four new payloads by 1,048,576 and by the sum of decision seconds. It is not the median of per-run rates.

| Case | Transfer phase | Receiver decision | Decision range | CPU to decision | Through typed read | Controller elapsed | New MiB/s |
|---|---:|---:|---|---:|---:|---:|---:|
| direct | 108.176 | 125.165 | 115.145–433.525 | 56.716 | 143.622 | 383.629 | 2.5033 |
| intact | 1,435.701 | 1,486.485 | 1,477.814–1,512.541 | 78.270 | 1,505.015 | 1,768.027 | 0.3354 |
| sparse | 1,423.718 | 1,472.134 | 1,457.423–1,479.858 | 69.187 | 1,498.454 | 1,670.818 | 0.3401 |
| split | 770.181 | 822.306 | 794.163–1,030.782 | 68.631 | 836.320 | 1,040.915 | 0.5765 |

Decision includes receiver setup, the release fetch, required content checks and CPV4 admission through final cache inspection. The transfer phase excludes receiver setup and TCQ3's additional cache-only TCV2 verification. Controller elapsed additionally covers setup of the trial directory and providers, issuance, typed reading, provider removal and the new process reopening. It excludes primer preparation, build and test bookkeeping. The verifier reports ranges for all timing metrics and separate CPU sums for the provider and receiver processes from provider startup through shutdown.

Split reached a decision sooner than either single-provider TCQ3 profile in 4/4 pairs. Direct was faster than split in 4/4 pairs. The experiment identifies a distribution option for payload that is available only in parts. It gives no basis for attributing the cross-protocol difference to any single cause. More providers, extra inventories, multiple checks and different persistence and connection behavior all matter. The test does not realize the analytical 45-slot joint-version schedule. It handles one warm target, and a complete cold receiver could not assemble this version from the sparse or split providers alone.

## Reproduce

Keep the pinned Git snapshot and sibling `cell_shared_store`, `cell_multisource_delivery` and `cell_dht_pinned_retrieval` directories. Offline verification uses standard Python 3.11 or newer and Git. Run from the repository root.

```sh
bash scripts/project-preflight.sh
python3 -B tests/experiments/cell_piece_sources/verify.py
```

For a new run use a Linux account with initial nice value zero and a locally installed Rust 1.95.0 toolchain. The default path needs a populated offline Cargo cache. The work and output directories must be fresh. No active service or external peer is required.

```sh
bash scripts/project-preflight.sh
probe=tests/experiments/cell_piece_sources
work=$(mktemp -d "$PWD/.git/piece-sources.XXXXXXXX")
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_BUILD_JOBS=1 CARGO_NET_OFFLINE=true
nice -n 10 python3 -B "$probe/run.py" --work "$work" --out "$work/records"
python3 -B "$probe/verify.py" --records "$work/records" --work "$work"
```

This capture used `--cached` on both commands with an existing dedicated `cell_store_disk` work directory containing the pinned build tree and its locked release libraries. The runner checked that source tree, linked the external probe with rustc at optimization level 3 and one codegen unit, and recorded the direct library digests. The checker also compared the executable, journal and library digests on the capture host. The fresh Cargo path is provided for portability and was not exercised for this capture. To use a separately staged copy of the frozen public support scripts, pass `--support /path/to/cell_shared_store` to both commands with the two fixture siblings beside it.
