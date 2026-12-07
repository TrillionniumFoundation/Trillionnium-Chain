# Independent BEP52 client observations

This increment adds a narrow native endpoint example and the Python observation runner, starting from parallel-data candidate **dc4bbc311e9aaba73cd3b94fdc100d7fa9de3236**. Production protocol, storage, source-work accounting and default loader code are unchanged. The original 16 Rust source identities remain exact.

**Observed:** the unchanged native endpoint transfers one complete pinned tensor member in both directions with unmodified libtorrent **2.0.13**, and rejects a different torrent without publishing a cached chunk. **Retained incompatibility:** libtorrent **2.0.12** requests a 16 KiB block across the final 252-byte file tail, which the native source refuses under its original bounds. This is a local interoperability observation, not product activation, model efficacy, WAN performance or decentralized-availability qualification. All qualification fields remain HOLD.

## Immutable payload and protocol identity

The example reuses the existing complete, valid synthetic version fixture builder. The model/environment closure has four members; this observation exports and transfers its dense F32 tensor member only. The file is 8,388,860 bytes: two original 4 MiB chunks and a final 252-byte chunk. The safetensors length/header occupies 4,104 bytes; file-byte accounting is not a weights-only count.

| Identity | Value |
| --- | --- |
| Full payload SHA-256 | 0483914616fd2c768585ce33afebbda81bdf32f9c2d7db321a3dabd7669401b4 |
| Full 32-byte v2 info hash | 898adeba106be50f387fedf270b93bfe56761ec2ad1edb699b3db34d341e9006 |
| TCM1 manifest id | a324fbe99b7d537abbb2de70c08ff7a77aefff55f4603463a2cf50829b55575e |
| CBM2 binding id | 9aaf9c80c116e0938a35146bcbfb9c59eb788a8adb37d1952baed7b56619e19f |
| BEP52 pieces root | 8e6df1a8bfa5e2a38d2a4b3d01af633ef3d29e4921d784acb1703d7ea3677c9c |
| Native ELF SHA-256 used in every transfer attempt | 7bc4724f038d2634e37ab2ced96ffdfd498e10a80faa641e0c725ab87959ab27 |
| Native example Rust SHA-256 | e04f4d64f4056ca35ab2458d57fc9142d45fd46f59ddd87dd374b7f9aa006cf7 |

TCM1/CBM2 domain-bound ids are distinct from SHA-256 of their encoded files. Each export preserves the real metainfo, raw info dictionary, CBM2/TCM1 bytes, all original chunk hashes and the complete version/release context. Source and native client independently recreate the deterministic fixture and require equality with this export before a connection. Full payload equality is checked again outside each implementation.

The libtorrent file layout also has 4,194,052 virtual padding bytes. Its 12,582,912-byte piece address space is not the file size or downloaded payload. The final runner requires exactly one regular 8,388,860-byte file at offset zero and the correctly flagged virtual tail, with the expected 4 MiB piece geometry. It never materializes padding as model data. The libtorrent [torrent-info reference](https://www.libtorrent.org/reference-Torrent_Info.html) documents that total_size includes padding; the [storage reference](https://www.libtorrent.org/reference-Storage.html) describes the pad-file flag.

## Version matrix and retained failures

| Observation | Native source to libtorrent | libtorrent source to native | Different torrent, zero cached chunks |
| --- | --- | --- | --- |
| attempt02, Ubuntu libtorrent 2.0.12 / system Python 3.14 | NOT EXECUTED | NOT EXECUTED | NOT EXECUTED |
| attempt03, same 2.0.12 | FAIL: incompatible tail request | PASS: complete 3-chunk cold fetch | PASS |
| attempt04, PyPI libtorrent 2.0.13 / private CPython 3.13 | PASS: complete file, native source exit 0 | PASS: complete 3-chunk cold fetch | PASS |

Attempt02's exporter succeeded, but the observation harness incorrectly compared libtorrent total_size with logical file length. The original failed result is retained in [attempt02-receipt.json](attempt02-receipt.json). A first read-only diagnosis also failed because this Python binding does not expose the C++ pad_file_at method; its original output is retained. The corrected diagnosis uses the exposed file_flags API. Only the observer's padding interpretation changed before attempt03; native code, original bounds and payload bytes did not change.

[attempt03-receipt.json](attempt03-receipt.json) retains the actual old-client failure. Its source-side client log requests piece 2, begin 0, length **0x4000 = 16,384**, although the original file has only 252 bytes there. The native source refuses; libtorrent reports an invalid reject message, and the source subsequently observes BrokenPipe. No source work allowance was exhausted or replenished.

[attempt04-receipt.json](attempt04-receipt.json) retains the successful newer-client observation. Its source-side client log requests the same tail with length **0xfc = 252**. Both full-file transfers and the wrong-torrent control complete under the original finite limits. The official [2.0.13 release announcement](https://github.com/arvidn/libtorrent/discussions/8463) lists upstream [PR 8231](https://github.com/arvidn/libtorrent/pull/8231) and [PR 8236](https://github.com/arvidn/libtorrent/pull/8236), which correct requests into padding space for v2-only torrents. The observed request difference is consistent with that upstream fix. The interpreter and distribution packaging also differ, so this is not a single-variable causal performance experiment.

The [version comparison](tail-request-version-comparison.json) binds the selected tail-request events to the hashes of the complete retained event files. Old/new event files contain 2 and 3 alerts_dropped notifications respectively. Available events are preserved losslessly; they are not represented as a complete packet capture. Payload hashes and exact native accounting determine transfer success independently of the optional debug alerts.

## Original owners, budgets and verification

| Boundary | Fixed allowance |
| --- | --- |
| Suite | 260 seconds, with bounded child cleanup |
| Each native operation | One original 90-second deadline |
| Native request | 5 seconds; no renewal by later work |
| Native connections | 1 per owner |
| Native client | N=1, window=64; receive 16 MiB, send 2 MiB |
| Native source | receive 2 MiB, send 16 MiB |
| Native message counters | 4,096 per direction |
| Source chunk loads | 16 |
| Source logical read credits | 128 MiB |
| Source chunk-hash input credits | 513 MiB |
| Source CPU | 2 seconds of cooperative, actual source-thread CPU |

Readback limits come from the pinned complete release plan. The source retains one mutable release owner plus its work budget for the full accepted connection. Original full-member preparation, CAS/TCM1/BEP52 validation, read/hash reservation and CPU checks run in the existing production source API. CPU checks are cooperative; no hard preemption claim is added.

In attempt04 the source records 6 loads, 50,331,648 logical read-credit bytes, 92,374,572 chunk-hash-credit bytes and 851,701,867 ns of actual scoped thread CPU. These credits are not physical disk measurements. The source finishes normally without a refusal latch or clock fault. Native client output records exactly 3 downloaded chunks, 8,388,860 downloaded bytes, zero cached chunks at entry, 1 completed fetch and a 4,194,304-byte peak original staging buffer. The buffer figure is not RSS.

The negative control changes the torrent info name while keeping the underlying payload file. The native client keeps its original binding, fails the other swarm's identity handshake, and leaves zero cached objects and no materialized payload. It does not claim to cover every malicious peer behavior; the inherited adversarial window/source/parallel controls remain separate tests.

## Reusable entry points and reproduction

The [native example](../../trillionnium/crates/trnm-data-availability/examples/bep52_interop_observer.rs) has fixed export, serve and fetch modes. The [independent runner](../../trillionnium/crates/trnm-data-availability/examples/bep52_interop_observer/libtorrent_runner.py) accepts a native executable and a fresh output directory. It records each case independently, both streams and exits for every native subprocess, source/module identities, full-file digests and retained failures.

Build with the repository's normal preflight and locked Rust 1.95.0 graph:

~~~text
bash scripts/project-preflight.sh
CARGO_INCREMENTAL=0 cargo +1.95.0 build --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --example bep52_interop_observer
~~~

Use a matching Python ABI with a verified libtorrent installation, and run the Python runner with --native pointing to that exact executable and --output pointing to a new task directory. The checked-in attempt wrappers preserve the exact local commands and task-private package paths. This experiment does not add libtorrent to production dependencies or install packages globally.

The first third-party engine is the normal Ubuntu 2.0.12 package set extracted into a task prefix. The independent newer engine is the unmodified PyPI 2.0.13 cp313 wheel, SHA-256 9f94b00d2b8da2c32f719d2c4ac191403c6b8bb7af150e2d9506f68534c40477. Its required interpreter is the unmodified Astral python-build-standalone 20261201 CPython 3.13.18 archive, SHA-256 6b9a3ca15bd1a14613d89ad374d7bd2e020e7a5ac7df2ad0159fd10d8605a182. Publisher metadata, exact downloads, import identities and their logs are retained. SHA matching authenticates correspondence to the retrieved publisher metadata, not an independently reproduced build or an independently verified attestation.

The native transfer ELF is preserved at its exact hash before subsequent checks. [implementation-interop-v1.json](implementation-interop-v1.json) records the 17 Rust source identities, the byte-identical checked-in Python runner and the retained ELF location. Source and lock identities remain unchanged across the observations.

## Regression and source gates

The retained native component run is [attempt05-observation.json](attempt05-observation.json): **1,042 passed / 0 failed / 0 ignored** across DA all targets and features (973 library plus 69 other), **17 separate doctests**, strict Clippy, formatting and the locked 26-package metadata graph. The new example contributes compilation with zero Rust tests; the three external cases are separate observations. Do not add repeated runs, the inherited focused subsets or those three cases to the 1,042-test denominator.

The normal distributed-source inventory adds the one new Rust example. Current source correspondence adds the example and independent runner and refreshes the sole plan/inventory bytes; frozen PQ V1 inputs and all HOLD fields remain unchanged. Raw logs are gzip-compressed without editing bytes, and their original and compressed hashes are indexed. Large synthetic payload/cache files and tool binaries remain in task-owned storage with recorded identities; they are not added to Git.

## Remaining boundaries

Both endpoints share one physical host and administrator. Discovery is explicit loopback TCP; DHT, LSD, PEX, NAT mapping and uTP are disabled. No WAN, independent-administrator, encryption or public-swarm observation is claimed. The native parallel API is exercised with one peer in this third-party matrix; the earlier two-peer performance experiment remains a distinct native controlled observation.

The fixture is a valid complete synthetic release, but only one tensor member is transferred here. This does not yet demonstrate all members of a real model fetched from distributed Cells, partial-Cell source residency, erasure reconstruction, availability under independent node failure, production-default loader integration, durable global source admission, chain-level consensus correctness, PoN work hardness, model-quality improvement or post-quantum system qualification. Those gates remain open.
