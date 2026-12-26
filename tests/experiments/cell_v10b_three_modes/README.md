# V10b native BEP52 delivery and local typed use

At the fixed development candidate **7f00287d4b0a1a6af9bc55d33b002afc1de5556c**, two providers with disjoint pieces delivered the entire synthetic release to a cold reader. With the queued 20 ms delay, these two providers reduced median paired fetch time by a factor of 1.335 relative to one provider. Through full readback and typed computation the factor was 1.232. Fetching three small dependencies sequentially cost 259.61 ms for 120 bytes. That cost deserves its own measurement in a release scheduler.

This is a local observation with synthetic weights. No model selection, production grant or network-wide availability follows. All comparisons are **within the candidate**. The earlier public snapshot 660e56ddb933c9a30740599d86ea932d07dc6f5e lacks the candidate paths for parallel storage, partial sources and V3 content sessions listed below. No main-to-candidate speed ratio was measured.

## Design and scope

The candidate M09 code, its deadline checks and its accounting run unchanged. Each child creates the upstream 16 MiB dense F32 Base, divided into four distinct 4 MiB storage pieces with 256 BEP52 blocks each. A 4,104-byte header leaves 4,193,278 exact F32 values. Rules, tokenizer and runtime add 59, 27 and 34 bytes. Each child creates an independent temporary SQLite CAS per provider, reads back every declared Base piece's presence or absence and removes its temporary producer CAS and raw files before listening. Endpoint addresses come directly from local bind calls. Pinned release descriptors and loader contexts come from the local producer and are available before acquisition. The network byte totals exclude this provisioning.

Each row uses a new process with an in-process receiver and one or two provider threads. Connections use ephemeral IPv4 loopback ports. All provider pages may be warm. The two network conditions are direct TCP and a queued proxy per connection. The proxy timestamps each segment for a nominal 10 ms delay in each direction, with 16 KiB segments and a 64-segment queue. Actual RTT and bandwidth are uncontrolled. The delay adds thread, copying and scheduling costs on the same host.

Modes use 64 outstanding requests per peer. **window** uses the windowed API with one full Base provider. **parallel1** uses the parallel API with one full Base provider. **parallel2** uses it with two separate stores, each holding the entire Base. **stripe2** uses the same parallel API with two partial source owners holding pieces 0 and 2 or 1 and 3. Each two-provider trial here delivered two pieces per provider. This observation does not guarantee equal scheduling. One lost striped provider removes access to two unique pieces. Partial placement alone gives no spare copy.

Both experiments close and reopen the receiver read-only in the same process. An M09 V3 complete scan checks all 16,777,336 bytes in seven pieces against the original mapping and TCV2. The candidate partial-release example then loads both complete closures and uses local CTS1 residency. Its callback checks every typed input and every output of y = 2x + 1 against an exact integer reference. Python independently regenerates those bytes, digests and identities. Computation tests typed use and composition, with no training or Hepta quality inference.

## A. Three matched storage modes and a placement control

The receiver initially holds only the three small files and their manifests. Its Base is cold. This lets window and both parallel modes use the same storage-level owner limits, release inputs and full verification tail. A **separate** V3 session performs readback with zero acquisition calls. No V3 acquisition credit is attributed to this session. Eight rounds alternate delay order and balance each mode across positions. All 64 trials finished.

| Delay | Mode | Fetch ms | Complete ms | Fetch MiB/s | Complete MiB/s | Source CPU ms | Fetch process CPU ms |
|---|---|---:|---:|---:|---:|---:|---:|
| Direct | window | 174.91 | 496.71 | 87.06 | 31.04 | 77.79 | 185.07 |
| Direct | parallel1 | 208.35 | 564.26 | 76.58 | 27.90 | 79.56 | 194.55 |
| Direct | parallel2 | 164.94 | 479.95 | 95.71 | 31.19 | 117.52 | 245.48 |
| Direct | stripe2 | 144.43 | 470.96 | 110.16 | 33.13 | 73.30 | 200.57 |
| 20 ms | window | 622.96 | 939.93 | 25.87 | 16.95 | 81.93 | 240.14 |
| 20 ms | parallel1 | 617.38 | 925.72 | 25.52 | 16.41 | 82.80 | 224.20 |
| 20 ms | parallel2 | 396.99 | 751.85 | 39.30 | 20.56 | 118.72 | 280.39 |
| 20 ms | stripe2 | 377.61 | 757.30 | 42.25 | 21.38 | 75.34 | 230.25 |

With direct TCP, parallel2 beat window through computation in 5/8 pairs. Under delay it won 8/8 with a paired median speedup of 1.535× in fetch and 1.252× through computation. Merely switching the single-provider API did not give a consistent gain. The two-provider staging high-water mark was 8 MiB and the one-provider parallel mark was 4 MiB. Window does not expose that counter. Peak whole-process RSS across these trials was 64.64 MiB. The two-provider mirrors raised work relative to stripes even with identical observed wire byte counts.

| Mode | RX bytes | TX bytes | Source loads | Read credits, bytes | Hash credits, bytes |
|---|---:|---:|---:|---:|---:|
| window | 16,790,863 | 17,547 | 8 | 67,108,864 | 151,126,208 |
| parallel1 | 16,790,863 | 17,542 | 8 | 67,108,864 | 151,126,208 |
| parallel2 | 16,791,198 | 17,676 | 12 | 100,663,296 | 235,078,272 |
| stripe2 | 16,791,198 | 17,676 | 8 | 67,108,864 | 134,348,288 |

## B. One V3 owner, empty CAS, all four members

A fresh V3 owner now checks content during each acquisition and performs the final complete readback under the same operation, deadline and counters. V3 exposes a parallel member API. This second comparison covers its one-provider and two-provider settings and partial placement, without a window-only V3 baseline. The caller fetches the Base, runtime, tokenizer and rules in canonical manifest order. In both two-provider modes, the first server alone has runtime and rules, and the second alone has tokenizer. Source sessions retain their counters across these connections. The stripes leave each source with half the Base and a subset of dependencies. Six rounds cover all six permutations of the three modes at both delays. All 36 trials finished.

| Delay | Mode | Base ms | Other members ms | Fetch ms | Complete ms | Fetch MiB/s | Complete MiB/s | Source CPU ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Direct | parallel1 | 246.06 | 15.45 | 261.56 | 577.57 | 60.47 | 28.04 | 71.64 |
| Direct | parallel2 | 202.14 | 16.75 | 217.80 | 526.66 | 70.97 | 28.32 | 107.21 |
| Direct | stripe2 | 176.49 | 16.93 | 194.44 | 485.41 | 77.92 | 31.25 | 66.80 |
| 20 ms | parallel1 | 648.23 | 259.30 | 907.89 | 1,218.28 | 17.69 | 13.05 | 77.31 |
| 20 ms | parallel2 | 432.10 | 260.82 | 692.38 | 991.82 | 23.02 | 15.59 | 110.49 |
| 20 ms | stripe2 | 413.65 | 259.61 | 673.83 | 962.43 | 23.37 | 15.85 | 69.20 |

In the delayed stripe2 trials the three small calls took a median 38.56% of the four-call fetch time, including fresh connections, metadata, local checks and publication. The corresponding direct share was 8.53%. Both two-provider modes beat parallel1 in 6/6 delayed pairs through computation. For direct TCP parallel2 won only 3/6 and stripe2 won 5/6. A candidate optimization to test is bounded overlap of independent small members with the Base under the same V3 owner, preserving exact bindings and per-member scan reservations. The four sequential calls measured here do not establish that such overlap works. Experiment B changes acquisition checks, cache, budgets and timing boundaries together. Subtracting A from B would confound those changes.

| Mode | Connections | RX bytes | TX bytes | Loads | Read credits, bytes | Hash credits, bytes |
|---|---:|---:|---:|---:|---:|---:|
| parallel1 | 4 | 16,792,009 | 17,995 | 14 | 117,440,512 | 201,458,456 |
| parallel2 | 5 | 16,792,344 | 18,129 | 18 | 150,994,944 | 285,410,520 |
| stripe2 | 5 | 16,792,344 | 18,129 | 14 | 117,440,512 | 184,680,416 |

The two experiments used 96 and 168 logical client connections, respectively. Both count BEP52 application bytes in the client direction once, excluding TCP/IP headers and duplicated proxy legs. Total newly acquired payload was 1,677,725,920 bytes across 100 runs of one fixed version. The largest individual release was 16 MiB plus 120 bytes.

## Denominators, budgets and evidence

- All ms columns are medians. Rates use sum of newly acquired payload divided by sum of elapsed times for the row, in MiB/s. Paired speedups use the median of baseline duration divided by treatment duration within round and delay. The medians of separate stages need not add up. Small descriptive cohorts give no production tail bound.
- Fetch times the requested native storage call in A or all four V3 calls in B. Complete starts before listener creation and includes transfer, server and proxy joins, CAS close and reopen, V3 readback, CTS1 admission and every local typed calculation. B includes receiver opening and V3 owner construction. A prepares the receiver and its three small files before this interval. The child process wall time includes generation, provider staging and teardown. For delayed stripe2 the process medians were 1,029.81 ms in A and 1,216.82 ms in B.
- All source sessions enforce metered preparation and serving. Within each experiment the aggregate network and work limits are divided evenly across providers. Total source limits in A are two connections, 16 loads, 128 MiB logical read, 514 MiB hash. In B they are six connections, 24 loads, 192 MiB logical read, 768 MiB hash. Both have 10 s total thread CPU allowance, 64 MiB per direction and 10,000 messages. The client has the same network ceilings and connection count. Request timeout is 5 s. The shared deadline is 60 s after fixture construction. B admits four member scans with a total of 33,554,672 bytes and 14 piece references. Both complete scans admit one whole version. Source CPU sums metered thread CPU time per trial. Process CPU includes concurrently running workers and proxy activity.
- Credits are conservative admission counters. Each source load reserves 8 MiB logical reads even for a one-leaf dependency. A full provider prepares all four Base pieces before it serves assigned requests. Two full providers therefore perform eight preparation loads and four serving loads. Partial sources prepare only their holdings, saving four preparation loads. Neither read nor hash credits measure physical I/O. CAS usage includes 32 bytes per piece or manifest row plus contents.
- Wire arrays hold connections, RX, TX, RX message admissions, TX message admissions, refusals and completed fetches. Work arrays hold loads, read and hash credits, CPU ns, scopes, clock fault and refusal latch. CAS arrays hold logical bytes, piece rows and manifest rows. The receiver may admit an extra incomplete read while the last peer finishes. The server admits one terminal read per connection. Byte accounting remains exact. The offline check rebuilds frame lengths, reconciles both owners and checks every delayed proxy's directional counters.
- Both sets use Linux x86_64, Python 3.14.4, nice 10, a requested 180% CPU quota and 2 GiB memory cap, local temporary SQLite files on /dev/shm and the same cached Cargo test-profile dependencies. The standalone driver uses rustc 1.95.0 at opt-level 2 with checked overflow. Candidate tree 61d589a3f3803d3a5d2cf4dde7c6987d912e8c51. Metadata records compiler, inputs, six linked rlibs, binaries and per-round hashes. The read-only source check compares all 320 M09 files plus workspace Cargo.toml and Cargo.lock to Git blobs. This checks provenance consistency, with no independent build attestation.
- Records are one zlib-compressed, base64-encoded JSON array per round. The formal cohorts include all planned fresh cases. An eight-case smoke run preceded the cohort and was excluded. Initial formatting required skipping module discovery because the fixture is generated into the temporary build directory. The supplemental driver emits an unused helper warning for the storage-level limits function. No native trial failures occurred in the formal cohorts.

## Source anchors and remaining limits

Paths below refer to the pinned candidate under `trillionnium/crates/trnm-data-availability`.

- `examples/parallel_throughput_observer/fixture.rs` line 41 creates the original dense release. `examples/parallel_throughput_observer.rs` lines 241 and 286 define the queued proxy and client caps. `examples/partial_release_observer.rs` lines 83 and 104 supply the snapshot and computation. The builder extracts the original bodies and exposes the two local functions to its driver.
- `src/cell/bep52_storage/peer.rs` line 117 and `src/cell/bep52_storage/peer/parallel.rs` line 281 expose the matched storage calls. `src/cell/bep52_peer/release/source.rs` and `source/partial.rs` implement the metered full and partial providers. `src/cell/bep52_storage/peer/source.rs` lines 164–236 define load and preparation reservations.
- `src/cell/bep52_peer/release/content_v3.rs` lines 228–294 define cumulative V3 member credit, parallel acquisition and whole-content verification. The independent oracle rebuilds the synthetic files, TCM1, BEP52 trees and mappings, model/environment closures, TCV1, TCV2, V2/V3 plans, tensor contract and CTS1.
- The local four-gate contract `docs/development/specs/pon/CELL_STORAGE_FOUR_GATE_CONTINUATION_V1.md` distinguishes local use from durable selection, independent repair and production qualification. This experiment uses explicit endpoints and a separately pinned local resident callback. It does not exercise network discovery, durable storage duties, power-loss recovery, CPV4, revocation, sealed handoff, Hepta FinalUse, production execution, independent providers or consensus. The V3 verification receipt and the CTS1 callback are consecutive local operations with the same fixture inputs. No production authorization is transferred between them. Larger releases, WAN effects, asymmetric providers, cold disks and failures remain unmeasured.

## Recheck

From this directory with Python 3.11 or newer, run both offline arithmetic and receipt checks. Set `V` to an existing local checkout of the exact candidate for the optional Git and helper check.

```sh
python3 -B audit.py
python3 -B check_whole.py
python3 -B audit.py --candidate "$V"
python3 -B check_whole.py --candidate "$V"
```

For fresh local trials, use a disposable authorized checkout at the pinned commit with the locked dependencies already cached. The following commands keep build output outside the checkout. A full development checkout can run the default preflight. The explicit audit preflight checks a detached read-only candidate. Use Linux with at least 256 MiB free under /dev/shm, Rust 1.95.0 and available loopback TCP. Keep the same resource limits when comparing timings.

```sh
set -eu
W="$(mktemp -d)"
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=1
(
  cd "$V"
  bash scripts/project-preflight.sh --audit
  cd trillionnium
  cargo test --locked --offline -j1 -p trnm-data-availability \
    --example parallel_throughput_observer --no-run --target-dir "$W/target" \
    --message-format=json-render-diagnostics > "$W/libs.jsonl"
)
deps="$W/target/debug/deps"
nice -n 10 python3 -B study.py --candidate "$V" --deps "$deps" --cargo "$W/libs.jsonl" \
  --work "$W/build" --out "$W/base"
nice -n 10 python3 -B whole.py --candidate "$V" --deps "$deps" --cargo "$W/libs.jsonl" \
  --work "$W/build-all" --out "$W/full"
python3 -B audit.py --candidate "$V" --records "$W/base" --deps "$deps" --binary "$W/build/observe"
python3 -B check_whole.py --candidate "$V" --records "$W/full" --deps "$deps" --binary "$W/build-all/whole"
```

The recorded run linked the six existing rlibs in each metadata file directly, omitting `--cargo`. The optional Cargo JSON selector supports fresh dependency filenames. Fresh builds can differ in binary hashes and timings. Keep the original receipts and use new, absent work and output directories.
