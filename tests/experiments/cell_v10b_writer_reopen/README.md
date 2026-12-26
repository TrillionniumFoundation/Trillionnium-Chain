# Two local filesystems and a bounded native cache writer

This is a **V10b development measurement** of two machines managed by one operator. It uses one immutable [public synthetic export](../cell_v10b_passive_replica/README.md) already present on each machine. Both endpoints independently built the same public M09 source projection. Every measured read and write uses a local filesystem. No service port, live network request, control-plane mutation or account is involved.

## Main result

**Every main trial ultimately completed with its original storage caps.** One ordinary-disk import on the desktop required a separate request. Cold first-attempt success, eventual delivery and a warm CAS hit are reported separately. The full schedule includes three cold imports, all four fresh receiver reconstructions and the repeated all-six input check. Times sum the recorded child process durations and explicit post-exit fsyncs, in seconds.

| Host | Root | Filesystem | Trial 0 | Trial 1 | Full trials without retry |
|---|---|---|---:|---:|---:|
| AI395 | /dev/shm | tmpfs | 0.104543 | 0.101066 | 2/2 |
| AI395 | /var/tmp | ext4 | 0.602131 | 0.562774 | 2/2 |
| AI395 | /tmp | tmpfs | 0.098781 | 0.101841 | 2/2 |
| Desktop | /dev/shm | tmpfs | 0.720291 | 0.690538 | 2/2 |
| Desktop | /var/tmp | ext4 | 379.843010 | 66.867714 | 1/2 |
| Desktop | /tmp | ext4 | 250.613882 | 224.270323 | 2/2 |

Across 12 complete schedules, 35/36 original cold imports succeeded on their first attempt. The 206 native process invocations include the unsuccessful import and its inventory. All 48 full reconstructions were followed by a successful fresh-process readback. Each final all-six control checked 78 cached objects without issuing another shard write.

Desktop trial 0 under `/var/tmp` returned `CacheWriterBusy` at 110.449889 seconds on the first three-stream request. The 29th `cache_shard` began with 0.927240 seconds left on the command clock. It returned after 1.374758 seconds. This is consistent with depletion of the caller's remaining time. The public error cannot identify the internal exit point. The experiment used a single writer at a time and never pinned a competing read transaction.

A new read-only inventory verified 28 of 39 requested objects, 77,432 logical bytes, and no manifest-only rows. A separately budgeted 31.381589-second process verified the 28 hits and wrote the remaining 11. It received the same three streams from the local staging directory again. Cache reuse here avoids rewriting those 28 objects. It does not imply a reduction in file delivery. The two requests together took 141.831478 seconds excluding the independent inventories and flushes. The first three-stream request under `/tmp` on that same ext4 device subsequently completed in 74.817890 seconds. The exposure depends on the actual host and time, and cannot be estimated from a path name alone.

The 39 successful copy calls across the unsuccessful request and its continuation took 136.932043 seconds in total. At those fixed costs the import could not have met the original 110-second horizon even with zero setup. The longest successful public shard call took 6.834499 seconds. The five-second limit applies to each internal write separately, subject to cooperative checks. A shard call includes two such writes.

The complete six-stream CAS on both hosts had a 282,624-byte database and 20,632-byte WAL after the last cold import. After the all-hit control it had a 286,720-byte database and zero-length WAL. The logical count stayed 229,686 B. The materialized receiver showed a 110,592-byte database with a zero-length WAL. These are file lengths at specific boundaries. They exclude SHM, sparse allocation, filesystem metadata and old copies.

The old [cross-revision transfer receipt](../cell_v10b_passive_replica/observed.json) recorded an unsuccessful ordinary-disk import on the destination with M09 from `984ab6ad`. Its two successful tmpfs loads are separate evidence. The new trials use `7f00287d` on **both** machines. The earlier trial has no operation timing or inventory receipts and does not enter the table.

## One request per slot

The follow-up ran once per host under `/var/tmp`. Each of 0, 1, 4 and 5 was a separate import with 13 objects. All paths in this comparison end at the **first complete reopened 0145 read**. Later six-stream work is excluded. The no-retry baseline needs two imports, two read-only inventory processes, one three-stream hold, one reconstruction and one separate readback. The split always adds two imports, two inventories and two explicit flush phases relative to that baseline. Each still requires 52 successful shard calls through `cache_shard`, each with two writer calls, plus 20 receiver writes. The total is 124 successful writer API calls plus any unsuccessful or partial work.

| Host and strategy | Requests | Children | Flush phases | Setup ms | Hold ms | Rebuild ms | Reopen ms | Total ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| AI395 original 0 | 2 | 7 | 3 | 27.989 | 4.030 | 44.427 | 5.342 | 301.783 |
| AI395 original 1 | 2 | 7 | 3 | 26.873 | 4.190 | 44.521 | 5.014 | 297.574 |
| AI395 split | 4 | 11 | 5 | 124.273 | 3.873 | 40.975 | 5.130 | 652.858 |
| Desktop original 0 with retry | 3 | 9 | 4 | 8,405.252 | 30.584 | 24,639.487 | 44.885 | 208,704.672 |
| Desktop original 1 | 2 | 7 | 3 | 3,231.738 | 34.859 | 6,073.865 | 35.829 | 53,277.440 |
| Desktop split | 4 | 11 | 5 | 2,817.023 | 28.487 | 8,056.596 | 32.352 | 39,769.515 |

Setup is an observed residual. Subtract all shard-copy and warm-verification call durations, the hold, the reconstruction and the reopened read from the combined process and sync time. It includes actual cache opens, process envelopes, other input and validation work, inventory and separate flushes. Splitting changes the fixed **number** of such actions. Their durations vary. AI395 setup increased by 96.284–97.400 ms, while measured copy time rose from 216.976–219.995 ms to 478.607 ms. The desktop split setup was 414.715 ms lower than the successful no-retry baseline, despite two extra imports. The corresponding 52 copy calls took 28,835.057 ms versus 43,901.149 ms. Desktop import times for the split were 12.318306, 9.428332, 2.628155 and 6.161823 seconds. Across these four commands the native cache opens took 1.531755 seconds, the four inventory readers took 0.223366 seconds and all five sync phases took 0.892098 seconds.

One follow-up per host cannot isolate a causal speedup or establish a tail latency. Multiple grants cannot be counted as a single 110-second success. For a client service objective starting at the first scheduled request, preserve the complete original clock across any such split.

## What ran

The supplied 2,995-byte owner document pins the synthetic development view, including retained commitment, TCV3 lineage and generation-7 CRP1 commitment. It authenticates no operator. The nine data files contain two TCV2 envelopes (6,284 B), one CRP1 (148,795 B), and six CRS1 streams of 33,874 B each, for 358,323 B uncompressed. Each slot stream contains one shard for each of 13 original chunk bindings. The wrapper checks both the compressed and uncompressed bytes against the pinned owner document. The complete exported inputs stay available to the **controller** throughout. Only the designated raw slot files are present during each ingest or resume. They are removed from the trial directory before inspection and decoding. The process always reopens the plan with its expected commitment.

Each trial has an independent empty namespace. The scheduler uses `/dev/shm`, `/var/tmp`, `/tmp` and then the reverse order. `findmnt` records the filesystem and `st_dev` records which locations share the same device id on that host. AI395 has two separate tmpfs ids. The desktop has the **same ext4 id** for both ordinary paths. Multiple locations give repeated observations, not independent storage domains. The project's [development notes](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/docs/development/specs/pon/CELL_NATIVE_SHARD_RESEARCH_V2.md) discuss TMPDIR placement on ext4. The experiment chooses these Linux directories, without claiming an upstream requirement for specific path names.

| Trial action | Required observation |
|---|---|
| Import slots 0,1,4 | 39 manifests and 39 verified data rows, 114,843 logical bytes. Defer in the application with no reconstruction at three slots. |
| Add slot 5 | 52 of each, 153,124 B. Use 0,1,4,5 including both parity slots. |
| Add slots 2,3 | 78 of each, 229,686 B. Use 0,1,2,3 and then all six as two separate requests. |
| Repeat all six inputs on the existing CAS | Verify all 78 resident shards and issue no further shard writes. Construct the receiver again using all six. |

All four full loads start with a new empty **receiver**, retaining the original input CAS. They use native `repair_chunk_to_cache` with a real version pin for every binding. Each four-slot path consumes 135,496 bytes and reconstructs 26 missing shards in memory. A six-slot path consumes 203,244 B with zero missing shards. Each load uses the original caps of 13 attempts, 334,522 charged reconstruction bytes and 262,556 cache bytes. The recovered source total is 131,278 B across the 13 bindings. The receiver holds 84,661 logical bytes, eight content rows and seven manifests. The retained-set TCV3 read checks two scans, 14 chunks and 131,312 payload bytes at epoch 4, height 20, required through 100. These account for different things and must not be added as network traffic.

After each import attempt the owner waits for process exit, fsyncs the cache database, its WAL if present and the containing directory, and starts a new native read-only inventory process. For each complete reconstruction the owner fsyncs the receiver the same way and starts a fresh process to independently re-read the retained lineage. The materializer also verifies the receiver before exiting. The original cache namespace persists across these requests. Only the disposable, distinct receiver namespace is recycled after its reader exits. This is orderly restart evidence. No power loss, OS reboot, cold page-cache assumption, long-term storage warranty, external availability attestation, CPV4, FinalUse, TCA3 duty admission, or new native settlement follows.

## Writer contract and budget accounting

The candidate [writer contract](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/docs/protocol/pon-nakamoto-v1/details/CELL_P2P_V1.md) at lines 202–224 and the implementation distinguish several clocks. The following paths are under `trillionnium/crates/trnm-data-availability/src/cell` at `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`.

* `cache_wal.rs` lines 16, 81–101 and 150–167 define the five-second writer allowance and two classes of `CacheWriterBusy`. One class is observed budget exhaustion, including while waiting for the writer permit. The other is an unsuccessful zero-wait WAL TRUNCATE checkpoint or a remaining nonzero WAL. This error alone does not identify the specific check or imply a competing writer.
* `store.rs` lines 51–96, 125–179 cap a deadline-aware write by the earlier of its caller's deadline and a fresh five-second writer deadline. A writer shares its remaining time with SQLite. The filesystem and SQLite calls are cooperative. A call can return after that interval. The writer gate, same lock identity, FULL synchronization, zero automatic and close-time checkpoints, sidecar checks and bundled SQLite 3.54.1 are unchanged.
* `erasure/provider.rs` lines 166–187 verify the contract and wire and perform separate deadline-aware manifest and chunk writes. Hence an incomplete operation can legitimately leave a manifest or even a committed chunk. The next inventory enumerates both kinds of rows. The experiment only reuses a row after verifying its manifest and full cached content. `cache_shard_batch` at lines 188–197 is module-scoped. The public `stage_from_catalog` at `erasure/retained_plan.rs` lines 199–237 would require the actual TCA3 catalog and complete source bytes. These inputs are absent from the passive replica.
* `erasure/custody.rs` lines 284–312 verify, write, read back and verify a bound source chunk. With no errors, the full schedule makes 2 × 78 shard writes, plus 4 × (7 metadata + 13 chunk writes) in the receivers, for 236 writer API calls. This excludes open/close, inventory, the extra fsyncs, transport, failed calls and any internal SQLite I/O. The warm control removes only the repeated shard writes. A fresh receiver still requires 20 writes per full load.

The observer preserves the preceding [receiver's](../cell_v10b_passive_replica/receiver.rs) 110-second request horizon, 64 MiB database, 48 MiB logical and 128-row caps per type. A separate 120-second process guard is a lab supervisor. The driver does not infer a hard 110-second cutoff for every SQLite call. On a failed cold import the original error and inventory remain in the trace. The controller can make **one new, separate** resume request for that group. It never extends a running deadline. Failure to complete the second request or a reconstruction ends that arm. A recovered arm counts as an eventual completion only. Successful operations alone do not prove a single-request service bound.

## Reading the records

`records/*.txt` contain zlib-compressed JSON in base64. `records/meta.json` identifies the paired main schedules, one follow-up per host and the separate AI395 matrix. The independent standard-library checker opens the nine previous public artifacts and derives each CRS1 wire length, its slot and the 13 source bindings. It rebuilds cache usage from manifest-only and complete rows, validates operation prefixes, tracks failure and resume sequences, confirms all receiver budgets and compares the retained lineage with the owner. The names `ram`, `disk`, `tmp` denote the three directories in the order above. Each event is `[stage, index, elapsed_us, command_us_left_at_start, result]`. A cache index is 13 × slot + binding index. Remaining time refers to the observer's command clock, never the private SQLite writer clock. An action's `us` wraps process launch through output capture. The separate `sync` gives database and optional WAL byte lengths and elapsed microseconds. A nonempty WAL after process exit is consistent with the disabled close checkpoint. The next mutation is responsible for clearing it.

`cost.py` adds the child elapsed times and post-exit fsyncs. This excludes controller input staging, text decoding, directory allocation, process gaps, bookkeeping and cleanup. Its optional slot grouping is a **conditional lower bound**. Hold each successful public shard-copy time fixed. For each ordered import, sum the 13 calls of each slot to obtain costs c₁…cₙ. With zero setup and strict 110-second cap B, let D(0) = 0. For each prefix j, take D(j) = 1 + min D(i) over 0 ≤ i < j with sum(cᵢ₊₁…cⱼ) < B, or infeasible for an empty set. Every admissible contiguous split ends in one such suffix. Appending that suffix to its optimal prefix attains the minimum in this simplified replay. Extra costs, different cache state and changes in I/O latency can alter the result in a live run. The model skips groups lacking a successful copy time for any requested object. A separate release request or split policy would need its own application admission.

For the separate fifteen-choice native validation, deployment worksheet and discussion of independent WAN acceptance, see [WAN.md](WAN.md).

## Reproduction

Offline review from this directory requires Python 3.11+ and the adjacent immutable `cell_v10b_passive_replica` package.

```sh
python3 -B audit.py
python3 -B cost.py
```

For a fresh native run use Linux, `findmnt`, local Rust 1.95.0 and the complete locked dependency cache. Let `V` be an absolute path to a public checkout at the V10b commit above. Keep the experiment scripts and the candidate separate.

```sh
set -eu
A="$(mktemp -d)"
mkdir "$A/inbox"
cp ../cell_v10b_passive_replica/owner.json ../cell_v10b_passive_replica/objects/*.txt "$A/inbox/"
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_BUILD_JOBS=1 CARGO_NET_OFFLINE=true
nice -n 10 python3 -B build.py --candidate "$V" --work "$A/work"
nice -n 10 python3 -B disk.py --work "$A/work" --inbox "$A/inbox" --out "$A/local.json"
python3 -B audit.py "$A/local.json"
python3 -B cost.py "$A/local.json"
nice -n 10 python3 -B cohort.py --work "$A/work" --inbox "$A/inbox" --out "$A/split.json"
python3 -B audit.py "$A/split.json"
python3 -B cost.py "$A/split.json"
```

The runner uses a separate Cargo target with locked offline release M09. Its projection includes all required public workspace manifests, entry points, local M09 closure sources, work profile, lock and one Cargo-declared example required for metadata. Both machines verified the SHA-256 digest of the sorted compact mapping of 382 relative paths to file hashes before use. The desktop combined locally identical public inputs with 109 changed public source or Cargo files from the pinned candidate checkout. No executable, production directory or credential crossed the boundary. A setup pilot was corrected for the required example and the top-level release rlib path before measuring. Each endpoint built the observer locally. Both runs used nice +10, one Cargo build worker, a 110% CPU ceiling and 2 GiB memory ceiling. The candidate revision, input digest, lock hash, driver, controller and compiler identifier agree. The independently built binary and rlib hashes differ. This establishes a common source projection and toolchain version without demonstrating bit reproducibility. Binary and compiler identifiers are included in the raw records.
