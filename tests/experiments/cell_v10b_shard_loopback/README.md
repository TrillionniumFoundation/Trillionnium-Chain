# Retained RS shards over native configured-peer TCP

**Two disjoint pairs of providers were enough when verified shard bytes survived the change of peers.** In each of 16 split trials, the first two providers served every job and then exited. Neither complete version could be read yet. The next two providers had no overlap with the first pair. All 16 consumers then rebuilt the exact parent and child and passed the native retained-history check. No split phase had four sources active together.

This is a single Linux host running the V10b candidate `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. All sockets use ephemeral IPv4 loopback. The [historical two-host attempt](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/examples/cell_two_host_snapshot_v1/README.md) retained a manifest and zero chunks on the receiving host. That failure stands. Its BEP52 path, interfaces, access conditions and deadline differ from this configured-peer experiment. No cross-host connection was attempted.

## How the components connect

The [offline retained-shards experiment](../cell_v10b_retained_shards/README.md) measured live subsets against native provider stores. Here a new application bridges public [RS provider APIs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/src/cell/erasure/provider.rs) and the existing [configured-peer persistent protocol](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/src/cell/network/persistent.rs). The experiment reuses the original unmodified candidate libraries. It adds no wire format, peer discovery, authority or native scheduling feature.

1. The publisher creates the previous synthetic generation 2 parent and generation 3 child. Each release has a 65,536-byte Base plus three other files for a total of 65,656 bytes. The same six native RS(6,4) placement stores and 48 independently checked slot operations retain seven child jobs plus one old-only job. The first four parent slots come from a separate parent seed. Slots 4 and 5 are generated from the earlier four-slot recoveries. The publication record includes the native ACK and reopen results.
2. Every serving process reads exactly eight original CRS1 objects from one provider using the pinned physical contracts. It stages them with `cache_shard` in its own temporary SQLite database. The original CSP1 descriptors are provisioned separately to the client. After the bounded native service signals Ready, the controller passes its assigned loopback port directly to the client. No endpoint probing or address search occurs.
3. Each original physical TCM1 has exactly one chunk containing one CRS1 object. For each selected job and slot the client calls `fetch_cell_persistent` (TCQ2) or `fetch_cell_persistent_rarest_first` (TCQ3). It checks the contract with `decode_pinned`, verifies the physical manifest and payload, reopens the cache, and compares the decoded shard against its independently supplied ID. A single source is configured per physical object. Servers can coexist but this driver makes object requests serially.
4. All servers exit and the controller removes their staging databases. A fresh process reconstructs the original bytes from the wire cache only, using the original pinned codeword, `repair_chunk_to_cache`, strong TCV2 check and storage mapping. The two publisher operations that add parity use the previous local provider reader. The receiver path replaces that input with the received CRS1 bytes. The receiver's working directory has no provider stores. All sender and receiver processes belong to the same local test account. The separation is by application inputs and directories.
5. Another process opens the newly created raw CAS read-only. It checks both complete V3 owners, retained archive, TCV3 graph and exact typed data. Each successful version applies the same local `y = 2x + 1` operator to 15,358 F32 inputs and validates every output. The test then discards the raw CAS. Each final replay repeats fetch, reconstruction and verification with **zero peers and zero response bytes allowed**. Only the verified physical cache and prepositioned metadata persist on the client.

## Results

Four rounds rotated the profile order and alternated which schedule ran first. Each row below includes four fresh one-phase trials and four independent split trials. The one-phase case requests slots 0, 2, 4 and 5 together. Split trials request 0 and 4, then 2 and 5, or the reverse order. Each batch includes systematic and parity data. Both schedules fetch 32 physical objects with 84,636 CRS1 payload bytes across eight jobs. Each new object uses one connection. The split schedule rechecks the first 16 cached objects in its second phase with no available peers for those objects.

| Observation | Trials | Child complete | Parent complete | TCV3 complete |
|---|---:|---:|---:|---:|
| Four providers in one phase | 16 | 16 | 16 | 16 |
| Only the first two providers | 16 | 0 | 0 | 0 |
| Other pair plus retained wire cache | 16 | 16 | 16 | 16 |
| New raw CAS, offline wire-cache replay | 32 | 32 | 32 | 32 |

All 80 phase receipts are retained, including the 16 unavailable pairs. The 64 complete pairs contributed 1,965,824 checked tensor elements. Across all cases there were 128 service processes, 1,024 actual connections, 2,048 completed frames, 1,280 cache-only object fetches and no overloaded connections or rejected responses. Actual downloaded payload totaled 2,708,352 bytes. Both sides agreed on 2,868,096 response bytes. The request lengths computed from the completed frames totaled 78,848 bytes.

For any one job the application needs at least four distinct slots **present together in its local verified cache**. With immutable pins, no eviction and sufficient provisioned metadata, the usable set after each phase is the union of the accumulated slot sets. Two disjoint pairs yield four. Repeated delivery of the same pair would leave two. The latter is a consequence of the selection rule and was not measured. A format change, expired eligibility, different owner pins, partial loss of the wire cache or a delivery deadline would require fresh decisions. The study has no evidence that such continuity holds for public peers.

## Metadata and transport cost

Each CSP1 descriptor already includes a 275-byte TCM1. The preload path verifies CSP1 under the same binding and operation pin and installs that exact manifest in the receiver before calling the unmodified peer API. The baseline verifies the same descriptor but leaves manifest retrieval to the peer call. Every CRS1 payload still crosses TCP once in either path. On a cache miss the response cost for each object of size *w* is *w* plus 9 bytes per frame, plus 275 bytes if the manifest is fetched and one inventory byte in TCQ3. Every request uses 37 bytes plus six for an inventory page. The service and client independently enforce response allowances. Successful request lengths follow from the protocol and frame counts. TCP/IP headers and retransmissions are outside this ledger.

| Profile | Preload TCM1 | Frames | Measured responses B | Derived requests B | Combined B |
|---|---|---:|---:|---:|---:|
| TCQ2 | No | 64 | 94,012 | 2,368 | 96,380 |
| TCQ2 | Yes | 32 | 84,924 | 1,184 | 86,108 |
| TCQ3 | No | 96 | 94,332 | 3,744 | 98,076 |
| TCQ3 | Yes | 64 | 85,244 | 2,560 | 87,804 |

Installing already supplied manifests saves 32 frames and 10,272 application bytes per pair in both profiles. Each one-object inventory query adds 53 bytes in this fixed mapping. Dynamic discovery and selection between multiple mirrors of the same object are outside this control.

The client also received **87,704 bytes of provisioned files** per trial. These comprise 13,310 bytes for both declaration sets, 8,113 for synthetic owner inputs, 7,657 for the slot catalog and 58,624 for the 32 CSP1 files. These were ordinary local copies, separate from native TCP responses. They contain no original model payload. The catalog covers all six slot IDs per job and the client receives descriptors for the four participating slots. The metadata includes redundant development declarations and excludes process-control arguments and port coordination. A dissemination system must budget for this metadata or establish an equally checked alternative. For TCQ3 with preload, combining these two logical quantities gives 175,508 bytes to materialize 82,040 distinct underlying payload bytes across the two versions.

The final wire CAS fits exactly 32 physical manifest rows under the unchanged example quota. Its logical size is 95,484 bytes including keys and manifest bodies. Each provider stage holds eight rows and 21,159 bytes of physical shard payload. Full reconstruction reserves 84,636 input, 208,994 reconstruction and 164,080 CAS bytes. The 64 successful pairs together reserve 5,416,704, 13,375,616 and 10,501,120 bytes respectively. The incomplete phases skip jobs with fewer than four slots but still attempt the complete-version and retained readbacks. The checker validates full debits and missing inventory for those phases. No storage beyond 32 simultaneous physical manifests is demonstrated.

## Timings and bounds

| Profile | Preload | One phase ms | Two phases summed ms | One phase CPU ms | Two phases CPU ms |
|---|---|---:|---:|---:|---:|
| TCQ2 | No | 140.063 | 171.517 | 150.415 | 184.335 |
| TCQ2 | Yes | 138.580 | 163.346 | 150.743 | 176.470 |
| TCQ3 | No | 142.228 | 166.410 | 156.890 | 181.105 |
| TCQ3 | Yes | 143.479 | 178.093 | 159.365 | 190.523 |

These are medians over four runs per cell. Wall time begins before server startup and covers physical provider reads, staging, Ready, descriptor copies, fetch, service completion, reconstruction and read-only validation including typed computation. The two-phase sum includes the first unavailable readback and excludes any gap between cohorts. Child CPU is the difference in summed user and system times from `RUSAGE_CHILDREN`, excluding the controller. Publication, initial fixture setup, the common metadata copy, final raw directory cleanup and final replay are separate. The 32 offline replays had a median wall time of 71.083 ms. Fewer wire bytes gave no consistent wall-time advantage on this host. These are local observations with a small sample, serial object calls and cold service startup on Linux tmpfs.

Each server has two bounded workers, eight connections, five seconds per connection and a 60-second overall budget including provider reads and staging. Each phase has a separate client fetch process with a 60-second shared absolute bound, one connection per object, parallelism one and no retry loop. Clients cap object size at 4,177 bytes. Frame and response limits depend on the selected profile and preloaded metadata. Server limits are eight times the per-object frame allowance with the exact sum of eight response allowances. Rebuild and readback retain their separate prior application bounds. There is no single end-to-end production deadline or uninterrupted storage guarantee.

## Check and replay

Keep this directory next to the [previous retained-shards experiment](../cell_v10b_retained_shards/README.md) and its listed dependencies. Alternatively set `CELL_EXPERIMENTS` to the absolute path containing those experiment directories. The first command checks all stored records with Python 3.11 or newer. The second also verifies the matching candidate sources and generated helper fragments at an absolute path V.

```sh
python3 -B check_loop.py
python3 -B check_loop.py --candidate "$V"
```

[The independent verifier](check_loop.py) reconstructs the 48 operation IDs and all 32 transmitted physical manifest IDs from the synthetic bytes. It checks schedules, service and client ledgers, cache rows, logical reservations, completed versions, parent links and typed results. `records/publication.txt` and four `records/round-*.txt` files are base64-encoded zlib-compressed JSON arrays. Metadata binds their digests, the driver, six libraries and the source tree. Each fetch vector contains job, slot, prior manifest presence, frame attempts, connections, cached chunks, downloaded chunks, downloaded bytes, response bytes, refusals and elapsed nanoseconds. The server vector contains admitted reads, accepted connections, overloads, completed responses, peak workers and sent bytes. Ephemeral ports are used only in memory.

For an independent Linux replay set V to the pinned candidate, make Rust 1.95.0 and locked dependencies available offline, and allow 64 MiB or more free on /dev/shm. Use a separate build target.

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
nice -n 10 python3 -B run_loop.py --candidate "$V" --deps "$deps" \
  --cargo "$W/libs.jsonl" --work "$W/driver" --out "$W/observed"
python3 -B check_loop.py --candidate "$V" --deps "$deps" \
  --work "$W/driver" --records "$W/observed"
```

The supplied run reused the previously checked native test-profile rlibs without `--cargo`. The standalone application was compiled at opt-level 2 and run at nice 10 with requested limits of 110% CPU and 2 GiB memory. An initial harness attempt lacked the per-fill output directory and stopped before networking. The corrected harness creates a new raw directory for every fill. A smaller rehearsal preceded the four final rounds. No CPV4 authority, Hepta FinalUse, operator independence, paid custody, discovery, crash durability or live network readiness is established.
