# Loading a child Cell release from a retained parent and four additional pieces

**All 360 orders of four distinct slots completed the child and preserved the parent.** The parent occupied 67,216 logical bytes. The same cache grew to 84,661 bytes for both releases. A matched five-process comparison reduced application input from 68,408 to 16,848 bytes by rechecking available parent chunks against the child pins. Separate process exits after each piece preserved the result but increased elapsed time.

This is a local file experiment with the unchanged M09 implementation from public V10b `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. It uses the [same public files](../cell_v10b_passive_replica/) as the [striped copy experiment](../cell_v10b_striped_copy/). The earlier experiment selected whole slot streams on several devices. This test uses byte ranges within the original streams, one machine, a stopped parent cache and an empty incoming slot store per case. No network connection or remote discovery was exercised.

## What can be reused

Both versions contain seven chunks and 65,656 payload bytes. CRP1 lists 13 distinct manifest and chunk-index bindings across seven manifests. Binding numbers below are zero-based positions in this single pinned plan.

| Parent binding | Child binding | Raw bytes per binding | Observation |
| --- | --- | ---: | --- |
| 3 | 3 | 34 | Same binding |
| 1 | 0 | 59 | Different manifest, identical bytes |
| 8 | 2 | 27 | Different manifest, identical bytes |
| 5, 6, 7 | 10, 11, 12 | 16,384 | Different Base manifest, unchanged chunks |
| 4 | 9 | 16,384 | New bytes required |

The original files have 78 physical CRS1 pieces. A binding carries manifest identity even when its content survives a change of manifest. The observer never relabels an old CRS1 piece as a new one. It first verifies the entire cached parent with its own TCV2 pin. For every child chunk it checks the child manifest, looks up the exact raw content key, then applies the child's pinned `verify_chunk` using the child manifest and position. These six hits cover 49,272 bytes. The single miss is binding 9. The planner requires exactly one miss in this fixture.

The caller obtains four original pieces of binding 9 by seeking within four immutable local files. The M09 receiver checks each original operation through `CellRs46ShardProviderV1::cache_shard` and verifies the corresponding manifest. The fragment store is reopened before reconstruction. `repair_chunk_to_cache` verifies the original codeword, the child content and the exact cache readback. Every successful update ends with a separate process running `verify_content_lineage_cached` under the pinned two-version roster and child root, then another process independently scanning the parent. The lineage scan observes epoch 4, height 20 and retention through the declared height-100 boundary. It covers 14 chunks and 131,312 bytes including model and environment. Parent fallback here means the original parent can be read again. The test performs no chain rollback or change of authority.

## Cost and completion

Every incoming laboratory record includes a 32-byte plan commitment, two-byte big-endian CRP1 binding index, one-byte slot and one unmodified CRS1 object. These 35 bytes are an experiment-specific local selector counted once per object. The controller passes the selector and payload together on the receiver's stdin. The numbers exclude any hypothetical network framing. Each row covers a distinct path starting from the stated cache condition.

| Path | Cases | Processes per case | Pieces | CRS1 bytes | Total stdin B | Median wall ms | Median CPU ms | Wall p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Build the parent from slots 0, 2, 4, 5 | 1 | 3 | 28 | 67,928 | 68,908 | 79.899 | 79.268 | — |
| Cold full pair | 15 | 4 | 52 | 135,496 | 137,316 | 120.903 | 119.801 | 124.493 |
| Parent cached, six new bindings | 15 | 5 | 24 | 67,568 | 68,408 | 105.240 | 104.631 | 112.297 |
| Parent cached, one miss grouped | 15 | 5 | 4 | 16,708 | 16,848 | 85.822 | 84.980 | 93.249 |
| Parent cached, one miss in four arrivals | 360 | 9 | 4 | 16,708 | 16,848 | 158.877 | 157.041 | 166.721 |

The two five-process paths used the same 15 four-slot choices. Their order alternated by choice. Both include an initial parent scan, ingest, repair, joint read and final parent scan. The one-miss path also checks the child's cached contents. It used 75.37% fewer input bytes and elapsed time fell on 15 of 15 pairs, with a median paired difference of 20.654 ms. The nine-process path adds a planned pause and more rechecks. This additional work outweighs the local elapsed-time saving. Wall time sums the receiver subprocesses including startup and pipes. CPU is their combined user and system time. The p95 is the nearest rank across cases. Each order was run once. File preparation, controller range reads, copying, Python orchestration and compilation are excluded.

The parent seed was built once, closed and copied with its SQLite companions. The measured copy comprised 139,368 file bytes, with no physical shard cache inherited. Both version descriptors, CRP1 and the 2,995-byte development owner roster were present from the start. They total **158,074 decoded bytes** per provisioned control set. Counting those once, cold acquisition of the pair costs 295,390 bytes. Building the parent and then requesting only the missing content costs 243,830 bytes, a 17.45% saving. The marginal 16,848-byte figure assumes those controls and the full parent are already available. If a receiver needs another copy of the control set it must add that cost. Provider staging reads and indexes all six files totaling 203,244 decoded bytes once. The measured benefit applies to the subsequent requested ranges at the receiver.

### Precise limits

For this single missing binding a slot contains 81 header bytes and 4,096 payload bytes. The local envelope therefore costs 4,212 bytes per distinct slot. With no starting slot cache, the four-slot decoder can proceed exactly when there are at least four distinct accessible valid slots and the cumulative input allowance reaches 16,848 bytes. This statement assumes the pinned controls, an unchanged valid parent, adequate cache, read and repair reservations and timely completion. It describes this transport and native decoder. A holder of an uncoded copy would face a different cost.

In all 360 orders the controller first allocated 16,847 bytes of its fixed 16,848-byte total. After three items it had used 12,636 bytes and could not request the fourth yet. A fresh native process observed the same three physical slots, all six parent-content hits and a readable parent. The application deferred without invoking repair. The last scheduled byte of allowance then became available. It admitted the entire fourth record for 4,212 bytes. No partial fourth record was sent and no earlier object was fetched again. This is a caller-side budget decision. No M12 credit, new authority or protocol error was involved. Only a full subsequent lineage scan counted as successful delivery.

| Path | Repair attempts | Input B | Reconstruction B | Cache charge B | Slot cache logical B |
| --- | ---: | ---: | ---: | ---: | ---: |
| Parent seed | 7 | 67,928 | 167,548 | 131,312 | 77,420 |
| Cold pair | 13 | 135,496 | 334,522 | 262,556 | 153,124 |
| Six additional bindings | 6 | 67,568 | 166,974 | 131,244 | 75,704 |
| One additional binding | 1 | 16,708 | 41,446 | 32,768 | 18,064 |

The native repair budget in each row matches the observed charges exactly. Each binding reserves its original raw length plus six complete CRS1 pieces for reconstruction, then twice the raw length for cache write and readback. The caller's 35-byte selector is separate. Each parent-only verification reserves one seven-chunk read, each joint verification reserves two. Across the run, 2,596 parent-only scans and 405 joint scans reserved 223,624,336 payload bytes. Additional successful raw-hit checks account for 125,643,600 bytes over 2,550 passes. These are logical quantities. The accounting excludes other internal reads and filesystem overhead. Limits are per native process or scan session, with a 110-second process deadline. The experiment makes no persistent-disk, power-loss, production availability, activation, FinalUse, financial settlement or independent-operator claim.

## Reproduce

The public checker needs Python 3.11 or later. It verifies the fixed owner inventory, reconstructs the systematic payloads, checks per-file and per-chunk TCV2 content, recalculates every input envelope and compares all native records. With the full sibling tree, `--rebuild` also recreates all 78 original pieces from the earlier synthetic source. Two record parts concatenate into one base64-encoded zlib JSON document. Repeated stdout bodies are stored once with their digests. Each result references its body, wall and CPU microseconds, input length and input digest. The scheduled credit row records the controller decision separately.

```sh
python3 -B verify.py
python3 -B verify.py --rebuild
```

All 3,453 measured native calls succeeded on Linux tmpfs. The recorded wall and CPU sums are 62.047 and 61.382 seconds respectively. Before the trials, a runtime submission and its initial status check had indeterminate launch results. A subsequent directory check found no generated files there. A fresh isolated build succeeded. Small pilot runs preceded the full run and are excluded from the results.

For an independent replay set V to a clean checkout of the pinned candidate. Use Linux, an executable temporary filesystem and Rust 1.95.0 with the locked dependencies already cached. Start in this experiment directory. A new Cargo build needs additional storage. The original run reused the existing ordinary libraries and their recorded digests.

```sh
set -eu
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=1
W="$(mktemp -d)"
(
  cd "$V"
  bash scripts/project-preflight.sh --audit
  cd trillionnium
  cargo build --locked --offline -j1 --lib -p trnm-pon-node \
    --target-dir "$W/target" --message-format=json-render-diagnostics > "$W/libs.jsonl"
)
deps="$W/target/debug/deps"
python3 -B warm.py build --candidate "$V" --deps "$deps" --cargo "$W/libs.jsonl" --work "$W/build"
nice -n 10 python3 -B warm.py run --work "$W/build" --temp /dev/shm --output "$W/results"
python3 -B verify.py --records "$W/results" --candidate "$V" --deps "$deps" --work "$W/build" --rebuild
```

The observer imports the public store setup and complete lineage scan from [receiver.rs](../cell_v10b_passive_replica/receiver.rs). The original slot contracts, codeword checks, release pins and owner contexts remain in force. The range selector, request schedule and staging controller are new application code confined to this experiment.
