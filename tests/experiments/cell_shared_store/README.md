# One-writer and shared-cache Cell delivery with a retained-store retry

This external interoperability experiment runs unmodified M09 APIs from commit `984ab6ad177ad2cdf275f7890b427a0ae957b1a1`. The comparison concerns fixed-endpoint synthetic loopback traffic, signed local development releases and process restarts on a memory-backed filesystem. It does not test power loss, WAN discovery, production authorization, model quality or Hepta FinalUse.

## Design

Each cycle starts with a new generation 2 download from five separate one-file seed processes. The receiver validates and reads it and reopens it for another read. The harness deletes the generation 2 issuer files and checkpoints the SQLite database. Eight generation 3 candidates follow, each in an independent directory. Cold candidates start empty. Warm ones start with a separate byte-identical copy of that cycle's checkpoint. Only the pinned generation 2 parent and the current generation 3 expectations are supplied for the new release. Four methods run twice per cycle, once cold and once warm. Each method appears twice in each of four pair positions across eight cycles, with four cold-first and four warm-first pairs. The first decision remains in the record even if a later retry succeeds.

The five files are three F32 Safetensors matrices of shape [128,1024] at 524,376 bytes each, a 44-byte composition and a 30-byte runtime. A complete version is 1,573,202 bytes in 101 pieces. Each matrix has 32 full 16 KiB pieces and one 88-byte tail. In generation 3 the second and third matrix each change 16 pieces, and the runtime changes. Warm receivers have 68 matching pieces totalling 1,048,884 bytes, leaving 33 pieces totalling 524,318 bytes. Sources are started only for files with missing pieces. All five member requests still run.

| Method | Receiver assignment | Additional piece writes cold, in bytes | Additional piece writes warm, in bytes |
|---|---|---:|---:|
| direct | All five files serially into the final CAS | 0 | 0 |
| parallel | One temporary CAS per file, five workers, then serial merge | 1,573,202 | 1,048,884 + 524,318 |
| shared | Five independent handles to the same final SQLite path, five workers | 0 | 0 |
| hybrid | One worker writes members 0, 1, 3, 4 sequentially to the final CAS. Another writes member 2 to one temporary CAS | 524,376 | 262,232 + 262,144 |

The extra bytes count successful temporary prefill and merge calls using piece payload lengths. They exclude manifest, index, journal, filesystem, read and checkpoint costs. In the warm hybrid case, 17 pieces are copied before fetching and 16 after it. The hybrid removes 1,048,826 extra bytes per release compared with full staging. The choice of member 2 was fixed in advance for this workload. Its role is to allow both changed matrices to be fetched concurrently with a single writer per SQLite file. A barrier releases the workers together. The logs include per-member call windows, without assuming simultaneous socket I/O.

The direct and parallel arms reuse the previous probe's `work` function. All arms use the same binary, native seed and fetch functions, fixed owner expectations, local parent verification, content-pin checks, fresh development authorization and per-member limits. Each session allows one connection, 1 MiB in each direction and 256 messages, with a 3 s request timeout. The receiver uses a 20 s deadline. Seeds use 30 s deadlines. Source processes accept a single loopback connection or, when a cache operation stops the caller before dialing, an explicit nine-byte `finished\n` on local stdin. No extra TCP control connection is opened. The 296 initially offered endpoints comprise 40 sources for the 8 generation 2 primers, 160 cold sources and 96 warm generation 3 sources. Recovery uses new providers only for members with missing pieces.

The receiver uses native `fetch_cell_bep52_with_content` for each member. This entry point reads and publishes cache data inside the download path. It does not offer the caller a separate verified-piece queue for an independent writer. The shared arm opens all handles serially before passing one to each worker. No SQLite connection is shared across threads. The hybrid uses two distinct files and a serial merge through public store methods. No native cache timeout, checkpoint, retry, authorization or accounting rule changes.

## Withholding and recovery

All members must finish before the release is offered to CPV4 and the typed reader. An incomplete member leaves a recorded refusal and no release credit on that attempt. The first process exits. Each provider that handled a connection closes normally. An unused endpoint receives an explicit stop over stdin. All seed stores and staging stores are removed. A separate process opens the receiver CAS read-only and checks the presence of each manifest and all 101 target piece positions. The initial issuer's working files are discarded. The controller records this first pass in an append-only journal before making any recovery call. Each cycle retains the original first pass alongside any additional attempt. The checker reconstructs the candidate journal digest from all eight cycles.

If the first pass is incomplete, the controller repeats the read-only inventory, checks it matches exactly, and then keeps the same receiver database in place. The retry has a new transient development issuer and matching owner-provided key pins. Content, version, model, environment, composition and parent expectations stay fixed. This simulates a fresh authorization provisioned by the test owner. It does not implement a production key transition. New one-file providers are started only where a piece is missing. The existing serial `work` path revisits all five members with fresh session limits. This is one additional attempt with its own budgets. The joint metric includes the cost of both attempts. Successful releases undergo complete native `verify_cached_at_with_pins` and `content_at` checks at fixture time 120 and again, with the same authorization, in a new read-only process at 121 after provider shutdown. Each read uses the native release snapshot selection and admission APIs, checks the model's runtime and composition, and reads each F32 with `read_f32`. The Python checker independently constructs the expected 393,216 values and matches the per-tensor digests.

## Observations on this host

The initial run on the filesystem serving `/tmp` stopped at generation 2 seed readiness before any candidates ran. The original Python poll has a ten-second limit, with setup and cleanup outside that poll. The same native binary and a single 524,376-byte matrix reached readiness in a separate `/dev/shm` trial and hit the poll limit on `/tmp`. See `startup.json` for the recorded setup failure and that manual control. A second, scripted control in `startup-replay.json` used the same binary and matrix on `/dev/shm`, `/tmp`, `/tmp`, `/dev/shm` in that order. Both middle trials hit the limit. The two outer trials reached readiness in 37.187 and 48.702 ms. The unused providers closed on command. The harness stops timed-out startup processes. This identifies sensitivity to the local storage path under the observed conditions. It cannot identify a particular filesystem, device, contention source or database operation as the cause.

The complete eight-cycle run used private directories under `/dev/shm`, a process CPU quota of 200% and nice adjustment +8, Rust 1.95.0 and a release build. The receiver SQLite files on tmpfs survive process exit during the experiment. They carry no reboot durability claim. Assembly, signature issuance and all network handling took place on this one host. No results from another machine or build are pooled here.

### First passes and combined recovery

Medians in milliseconds over eight candidate releases per row. The two combined rows revisit the same eight cases as shared. They charge both attempts where a retry occurred. The other rows charge the first attempt only. Typed times include completed releases only. The aggregate rate divides newly required payload for complete releases by 1,048,576 and by the sum of decision seconds across all eight releases in that row. Incomplete first passes contribute time and zero credit.

| Cache | Method | Complete | Fetch | Decision | Receiver CPU to decision | Through typed | Controller elapsed | Credited MiB/s |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Cold | direct | 8/8 | 178.595 | 218.415 | 179.028 | 295.374 | 541.163 | 6.6882 |
| Cold | parallel | 8/8 | 67.288 | 183.541 | 258.589 | 244.559 | 494.345 | 8.1329 |
| Cold | hybrid | 8/8 | 111.454 | 182.181 | 197.622 | 239.122 | 495.614 | 8.2624 |
| Cold | shared | 3/8 | 84.459 | 98.228 | 118.576 | 215.250 | 271.105 | 4.9344 |
| Cold | combined | 8/8 | 179.878 | 233.825 | 232.238 | 296.963 | 642.208 | 6.8609 |
| Warm | direct | 8/8 | 113.571 | 155.985 | 142.503 | 228.670 | 446.001 | 3.0818 |
| Warm | parallel | 8/8 | 48.858 | 180.370 | 246.769 | 254.607 | 471.464 | 2.7394 |
| Warm | hybrid | 8/8 | 61.678 | 135.395 | 169.615 | 203.941 | 428.993 | 3.6993 |
| Warm | shared | 3/8 | 45.843 | 76.258 | 111.151 | 176.549 | 226.575 | 2.2564 |
| Warm | combined | 8/8 | 127.093 | 189.525 | 221.832 | 247.566 | 542.166 | 2.9345 |

The receiver's cumulative wall and process CPU clocks begin after parsing the caller JSON. The five milestones cover setup and prefill, fetch completion, merge completion, decision and typed read. Fetch is milestone 2 minus milestone 1. A decision includes the complete CPV4 check for a complete release or withholding and cache usage inspection otherwise. The short shared first-pass times include early refusals. Receiver CPU sums work in all receiver threads. Controller elapsed additionally covers per-attempt local file preparation, issuer and provider creation, process launches, network handling, clean source shutdown, staging removal, read-only reopening and issuer cleanup. It excludes the initial build, cycle primer, result serialization, time between attempts and disposal of the receiver directory. The harness also records local setup input lengths and process CPU samples. The aggregate rate is a receiver metric.

The hybrid reached a completed decision earlier than direct in 8/8 cold and 7/8 warm pairs. It beat full staging in 4/8 cold and 8/8 warm pairs, and the combined shared strategy in 5/8 of each. Full staging had the lower cold controller median. Calls for members 1 and 2 overlapped in all 16 full-staging candidates, in 3/8 cold and 8/8 warm hybrid candidates, and in 7/8 cold and 8/8 warm shared candidates. Call windows include local processing and do not establish simultaneous packet transfer. The results support testing one auxiliary store for this update pattern. They do not establish a general optimum or a reliable success probability.

### What the retry cost

Eight primers and 54 of 64 first-pass candidates completed immediately. Five member calls returned `CacheWriterBusy` before connecting. Eleven further member calls returned `Invalid("BEP52 pinned chunks unavailable")` with retained session reason `cell: CELL_CACHE_WRITER_BUSY` after a piece arrived. These are local publication outcomes. Multiple refusals can occur in one release. The checker compares both peer ledgers and reconstructs the committed prefix for every member against read-only inventory. There were 5,107 received and 5,096 committed pieces across all attempts. The 11 pieces that arrived without being committed account for 131,162 bytes. No peer fault or precise internal cause is inferred.

| Condition | Serial retries completed | Initially needed by these releases, B | Retained B | Additional pieces | Additional payload B | TCP | RX B | TX B |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Cold | 5/5 | 7,866,010 | 5,424,104 | 158 | 2,441,906 | 9 | 2,446,959 | 3,937 |
| Warm | 5/5 | 2,621,590 | 1,966,140 | 43 | 655,450 | 7 | 658,330 | 1,704 |
| Total | 10/10 | 10,487,600 | 7,390,244 | 201 | 3,097,356 | 16 | 3,105,289 | 5,641 |

The recovery traffic used 29.53% of the new piece payload those ten candidates needed before the first attempt. In each incomplete case the committed pieces and the serial retry sum to exactly the original required bytes. The combined 16 shared cases consumed 75 TCP connections, 16,950,310 RX and 28,781 TX application bytes. The 16 matched direct cases consumed 64 connections, 16,815,344 RX and 27,120 TX. Combined delivery therefore used 136,627 more bidirectional application bytes (0.811%). Credit in the separate repair summary denotes newly authorized release progress, including retained pieces. The repair-only rate uses only the newly added pieces, while the combined rate covers all time to completion.

The full run comprises 82 attempts for 72 releases, including primers. A total of 307 TCP connections closed normally. Five unused sources received local stop messages. All 72 releases passed both authorization and typed-reading stages, yielding 144 scans of 1,573,202 bytes each and 56,623,104 F32 reads. Each attempt used a fresh 2,047-byte CPK2 and 3,573-byte CPV4. Socket counters include peer framing and exclude transport headers, local pipes, startup seed material and issuer provisioning. The verifier separately accounts for the receiver JSON, local seed inputs, owner artifacts and unused-seed stop messages. This is not an estimate of public-network costs.

### Source references

In `trillionnium/crates/trnm-data-availability/src/cell/`, see `bep52_peer.rs` lines 398, 527 and 665 for the public fetch, manifest write and piece publication. See `store.rs` lines 129–154 and `cache_wal.rs` lines 150–163 for write and checkpoint handling. Several paths may report a busy writer. This probe captures return values and persisted state without instrumenting the specific internal branch.

## Reproduction

Keep the Git checkout with the pinned snapshot available, the two sibling directories `cell_multisource_delivery` and `cell_dht_pinned_retrieval` and all tracked build inputs. From the repository root, run the offline checks with Git and Python 3.10 or newer.

```sh
bash scripts/project-preflight.sh
python3 -B tests/experiments/cell_shared_store/verify.py
```

The checker verifies source and record digests, independently rebuilds the two releases, reconstructs socket ledgers and cache inventories, checks the balanced schedule and first-pass journal, and compares native authorization reports and typed outputs. The on-disk evidence retains digests of the transient issuer artifacts. Native execution is required to repeat signature checks. No deployment keys, private inputs or raw credentials are included. The capture-specific startup checks run for the packaged records only.

For a fresh native run use Linux, Rust 1.95.0, a populated offline Cargo cache, a private temporary parent for SQLite files and an available loopback interface. The script stages a separate copy of the Git-tracked build inputs verified against the commit. It appends the probe only to a temporary example, uses locked offline Cargo with two build jobs, and requires a new output directory. A separate target directory lets the startup control use the matching binary. The optional journal preserves first-pass evidence even if a later step cannot finish. Use fresh paths for every new run.

```sh
bash scripts/project-preflight.sh
work=$(mktemp -d)
probe=tests/experiments/cell_shared_store
python3 -B "$probe/run.py" --out "$work/records" --cas-parent /dev/shm \
  --target-dir "$work/target" --journal "$work/first-pass.jsonl"
python3 -B "$probe/verify.py" "$work/records"
python3 -B "$probe/startup.py" --records "$work/records" --target-dir "$work/target"
```

For the recorded run the process supervisor applied the CPU quota and nice setting described above. Timings, ports, issuer digests, startup outcomes and refusal patterns can vary. A fresh run can have any number of shared first-pass successes. The verifier requires complete, budgeted, fully checked recovery for each withheld release, and treats unexpected refusal types as unresolved evidence.
