# Four BEP52 seed processes opening one persistent Base store

**One of 24 fresh, concurrent reads failed on ext4 before payload delivery.** Two of 24 also failed on tmpfs. Every failure had SQLite extended busy code 261 while opening the shared source. An independent holder process or sequential pre-opening in the four serving processes yielded 24/24 first-pass deliveries per filesystem and policy. Each missed request then completed in a newly funded session using the retained receiver. After all provider processes exited and the source directory was removed, 144 of 144 new consumer processes performed a complete local read and typed comparison using still-valid local owner material.

These are single-host development observations with one specific store and application schedule. The data support further tests of managed reader lifetimes. They do not establish a universal fix or failure rate.

## What changed from the earlier study

The [multi-source comparison](../cell_bep52_fanout) used threads and three stores on tmpfs. This experiment isolates the hardest concurrent file in one store. It starts **four independent serving processes and four independent receiving processes** per initial batch. Each server accepts one ephemeral IPv4 loopback socket and serves the same complete Base file from the same read-only SQLite database. Each client has a private destination database. The application launches identical locked Rust code on an ext4 mount first and on tmpfs in a separate follow-up. No production files or operating system settings change.

* The pinned Adapter child of the [16 MiB split fixture](../cell_piece_scale) contains 4,194,304 logical F32 values. Its Base file contains sixteen 1 MiB storage pieces and a final 16-byte tail. The 128-byte Adapter, 63-byte rules and 21-byte runtime marker are retained locally at every client. The Base source holds just one manifest and 17 chunks. The complete release is 16,777,444 bytes in 20 chunks.
* In three rounds each local receiver starts with **zero Base pieces**. In three other rounds it starts with eight verified full Base pieces. The publisher populates the local cache with native `put_chunk` calls before closing. No manifests are prefilled at the client. This is a controlled local retained-content condition. The partial cache did not result from a failed network transfer. The parent, publisher staging database and its payload copies are gone before requests begin.
* Each batch gets fresh ephemeral development signing material and an immutable, local 25,360-byte JSON declaration. It includes TCV2 data, content, snapshot and BEP52 pins, CBM2 mappings, tensor metadata, parent root, CPK2 and CPV4. Each process independently reads the exact declaration under a digest supplied by the controller and rechecks commitments. No signing key is persisted. All 36 batches have one common content commitment and distinct public document hashes. The separate 36 local documents use 912,960 bytes in aggregate. Repeated logical declaration imports total 11,107,680 bytes. They never traverse the measured peer sockets.
* The ready consumers start together. Each receives its own endpoint. Only after all four sockets have been accepted does the supervisor release the server workers. This local barrier synchronizes opens. It consumes time inside the existing deadlines. In `fresh`, each worker opens after this barrier. In `anchor`, one separate process holds a read-only handle through the entire wave while each server still performs a fresh open. In `pool`, the supervisor waits for each worker to obtain an independent read-only handle in turn before starting the clients. All four workers remain concurrent during service. No worker handles multiple requests.
* Six independent rounds per filesystem rotate the order and reverse it halfway. Each policy occupies every position twice. There are 18 initial batches per filesystem, each with its own publisher and private directory. The run uses local ext4 and tmpfs at different times. Disk contention, host workload, CPU scheduling and operating system caches were uncontrolled. The mount type gives no physical device speed or power-loss evidence.
* All serving uses the unmodified M09 release session API. A receiving session has one full-version readback, a 30 s deadline, a 5 s request timeout, four connections, 18 MiB per direction and 2,200 messages. Each provider gets one session with the same ceilings and one actual connection. Each client uses every member through `fetch_member`, checks `verify_complete`, closes and reopens its CAS read-only, verifies CPV4 under the declared owner at fixture time 120 and rechecks the whole snapshot via typed residency. Every logical weight must match bit for bit.

## Delivery, overlap and costs

| Filesystem | Policy | Initial complete | All four /6 | Initial wave mean ms | Initial client p95 ms | Initial logical MiB/s | Including setup and recovery MiB/s |
|---|---|---:|---:|---:|---:|---:|---:|
| ext4 | Fresh | 23/24 | 5 | 924.63 | 1458.51 | 66.33 | 27.49 |
| ext4 | Anchor | 24/24 | 6 | 891.92 | 1363.13 | 71.76 | 38.55 |
| ext4 | Pool | 24/24 | 6 | 793.76 | 1359.10 | 80.63 | 46.70 |
| tmpfs | Fresh | 22/24 | 4 | 599.65 | 680.93 | 97.83 | 66.22 |
| tmpfs | Anchor | 24/24 | 6 | 659.89 | 658.87 | 96.99 | 70.72 |
| tmpfs | Pool | 24/24 | 6 | 653.52 | 658.25 | 97.93 | 71.28 |

The first rate counts 16 logical MiB per complete client divided by the summed initial wave duration, including every failed attempt. A wave starts before process creation and ends after the last process exits. It includes declaration import, socket coordination, service, complete readback, authorization and typed comparison. The p95 uses the nearest rank of successful client durations from their release signal through the final comparison. It excludes prior process startup. The last rate counts four complete versions per batch and includes preliminary fixture generation, store writes and staging, worker startup and any explicit second requests through full availability. The later source-removal check has its own clock. Mean ext4 preparation varied from 576.32 ms for pool batches to 1,235.63 ms for fresh batches, before the respective policies began. These differences limit any causal speed comparison.

At least three native service calls overlapped in all 36 initial batches. Four overlapped in 33 batches, exactly the number where all four completed. These are measured overlaps of `serve_member`, which includes source preparation and I/O. Each process recorded real-time start and end offsets against a single controller reference for cross-process comparison. The checker verifies ordering, consistency with Rust monotonic durations and the enclosing supervisor interval. Billing durations use monotonic clocks. The system clock is untouched.

| Base retained per receiver | New application payload B | Received B | Sent B | Blocks | Full readback B | Separate CPV4 scan B |
|---|---:|---:|---:|---:|---:|---:|
| 0 MiB | 16,777,232 | 16,790,894 | 17,564 | 1,025 | 16,777,444 | 16,777,444 |
| 8 MiB | 8,388,624 | 8,395,630 | 8,860 | 513 | 16,777,444 | 16,777,444 |
| All files retained | 0 | 0 | 0 | 0 | 16,777,444 | 16,777,444 |

On ext4 the initial four-client wave averaged 948.97 ms with no Base retained and 791.23 ms with 8 MiB present. On tmpfs it averaged 661.95 and 613.43 ms. The eight warm pieces save exactly 512 block requests per receiver. The full source binding, final two complete checks and all typed reads still apply. The setup-inclusive times also include creating that cache from scratch. Each prefix group has nine initial batches per filesystem.

### Explicit second requests

The three failed requests reached the provider's `open_read_only` call before native serving began. Each receiver recorded one refused connection and a 68-byte initial handshake, zero peer response bytes and no successful member fetch or version callback. The Base manifest was retained alongside all previously staged chunks. The recovery controller starts a new pre-opened provider and a new client only for a missed slot. It grants a **new explicit reservation**, reloads the same owner declaration and uses fixture time 121. The original session's counters remain final.

| Filesystem and round | Cached Base | New payload B | Recovery RX + TX B | Second wave ms |
|---|---:|---:|---:|---:|
| ext4 3 | 8 MiB | 8,388,624 | 8,404,490 | 1005.97 |
| tmpfs 1 | 8 MiB | 8,388,624 | 8,404,490 | 323.66 |
| tmpfs 2 | 0 MiB | 16,777,232 | 16,808,458 | 305.65 |

Effective service reached 144/144 after those three additional requests. There was no redownload of staged pieces. Since every failure preceded the first payload, the result leaves mid-transfer recovery untested. The pre-opened recovery procedure has no automatic fallback if another unexpected error occurs.

After the last provider exits, the controller checks the unchanged source main-file digest and removes the complete origin directory. It starts four new processes with no endpoints. Each reopens its own receiving CAS, rechecks all member content and repeats complete readback, CPV4 verification at fixture time 122 and the typed comparison. These 144 reads have zero peer bytes. Both local public pins and the unexpired grant remain available. This is clean restart under retained local authorization. It implies no independent offline authority, crash recovery, WAN throughput, production adoption or Hepta FinalUse.

### Totals

The 36 batches used 486 child processes including publishers, providers, consumers and holders. The 147 TCP attempts include 144 successful file deliveries and three failed opens. Completed peer payload was 1,811,941,632 bytes over 110,736 blocks. Client applications received 1,813,429,728 bytes and sent 1,902,732 bytes including 204 failed handshake bytes. The two sets of complete scans each covered 4,831,903,872 bytes. There were 1,207,959,552 typed comparisons. Peer accounting excludes TCP/IP, filesystem activity and local control traffic.

Summed controller time was 69.088 s including source removal and the final reads. Child CPU time summed to 87.000 s. The largest directory-size measurement at phase boundaries was 84,403,480 bytes. It excludes intermediate publishing space. Peak per-child RSS reported by Linux wait4 was 47,600 KiB and may include pre-exec pages. It is not an aggregate memory measure. The run used a 180% job CPU quota, 2 GiB job memory limit, one build job and niceness 10.

## Verify and replay

From the public review repository with all sibling fixtures and local Git object `984ab6ad177ad2cdf275f7890b427a0ae957b1a1`, use Python 3.11 or newer.

```bash
bash scripts/project-preflight.sh
d=tests/experiments/cell_bep52_processes
python3 -B "$d/audit.py" --brief
```

The offline verifier rebuilds native input hashes, tensor roots, manifests, payloads, cache states, block and peer counts. It reconciles every service interval and transition from initial request through source-free read. Each `ext4/round-N.txt` and `tmpfs/round-N.txt` is zlib-compressed JSON encoded with base64. Use `json.loads(zlib.decompress(base64.b64decode(raw)))` to inspect an individual round. Phase 0 denotes initial, 1 the optional newly requested work and 2 the post-removal read. Worker clocks are nanoseconds. Service clock fields are the read-only handle acquisition attempt, native service start or null, and terminal observation relative to the controller. Usage arrays give connections, RX, TX, received and sent messages. In the brief output each group prints batches, successful first requests, complete batches and four-way overlaps. Next are mean milliseconds for publishing, worker startup, initial wave, availability including recovery, offline wave and the full batch, followed by successful initial p95 and the three logical rates.

To replay use Linux, an initially normal-priority shell, Rust 1.95.0 with locked dependencies cached offline, a writable ext4 path and tmpfs. Set `EXT4_TEMP` to the parent of a fresh ext4 directory. Both temporary paths need 1 GiB free for the launcher's capacity check. The example does not set cgroup limits.

```bash
bash scripts/project-preflight.sh
d=tests/experiments/cell_bep52_processes
w=$(mktemp -d "${EXT4_TEMP:?}/cell-process.XXXXXXXX")
export CARGO_NET_OFFLINE=true RUSTUP_TOOLCHAIN=1.95.0 CARGO_BUILD_JOBS=1
nice -n 10 python3 -B "$d/launcher.py" --work "$w/build" --out "$w/ext4" --temp "$w"
nice -n 10 python3 -B "$d/ram.py" --work "$w/build" --initial "$w/ext4" --out "$w/tmpfs"
python3 -B "$d/audit.py" --ext "$w/ext4" --ram "$w/tmpfs" --work "$w/build" --brief
```

A compatible earlier locked library build can be supplied via `--cached` to the launcher and verifier. The two filesystems use the same native binary. The generated includes reuse pinned definitions from the previous experiments, leaving a harmless unused synchronization-import warning. No crate or previous fixture is patched. The worker also checked the archived receipts against the compiled binary and nine libraries. Offline verification without the build checks source and record consistency. Actual fresh signatures and live process measurements require a new replay. A fresh run can observe different contention and timings.
