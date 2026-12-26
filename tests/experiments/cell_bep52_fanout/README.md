# Four simultaneous native M09 reads of two 16 MiB siblings

**A provider's SQLite opening policy affected complete delivery.** With fresh concurrent read-only opens per connection, 99 of 120 requested versions completed, and just 11 of 30 batches finished all four requests. Keeping one read-only handle open on each of the three source stores before concurrent service yielded 120 of 120 and 30 of 30. Serial service per source also yielded 120 of 120. These are observations on local temporary stores with the original Rust library. They give a concrete integration choice to retest on a real storage host.

The [earlier split fixture](../cell_piece_scale) used one origin and one receiver. The [block window experiment](../cell_bep52_window) varied outstanding requests within one connection. Here four consumers start at a common barrier, two per version. There are three independent supplying stores, actual concurrent native BEP52 sessions, different initial piece inventories and one isolated CAS per consumer. All traffic is IPv4 loopback. The client and server use the original M09 implementation, with no added delay or request window.

## Complete delivery and elapsed time

Each network mode below covers five cache arrangements, six independently staged four-client batches per arrangement. All 90 network batches had overlapping native service calls. The all-local control is counted separately.

| Source policy | Completed clients | All four complete | Client mean / p95 ms | Logical MiB/s after launch | Logical MiB/s with setup |
|---|---:|---:|---:|---:|---:|
| Unprimed concurrent | 99/120 | 11/30 | 455.86 / 573.18 | 108.15 | 57.28 |
| Serial per source | 120/120 | 30/30 | 508.45 / 654.71 | 109.67 | 62.77 |
| Primed concurrent | 120/120 | 30/30 | 527.29 / 621.43 | 112.46 | 63.54 |
| Warm control, no peer calls | 24/24 | 6/6 | 406.74 / 433.76 | 152.11 | 69.14 |

Client times cover successful requests only and use the common launch clock through the final typed comparison. The p95 is the nearest-rank empirical percentile. Both logical rates count 16 MiB per **completed** client and divide by the summed batch makespans or summed fresh process elapsed times. Every failed attempt remains in the denominator through its terminal time. Faster exits and less work after a failure can shorten both the batch and the successful subset. The result does not establish a latency advantage for unprimed service.

* Unprimed accepts a connection and opens that source CAS read-only in its worker. A worker closes the handle at the end of the call.
* Serial holds a per-source application mutex across opening, native service and close. Separate stores can still overlap. This mode accumulated 4.740 worker-seconds from socket acceptance to admission, including scheduling.
* Primed keeps one additional read-only handle per source alive from before the barrier through all client joins. Each service worker still opens its own read-only handle. The extra preparation averaged 5.15 ms per batch. No connection is retried. The authority, quotas, cryptographic checks and release readback stay the same.

All 21 failures were SQLite extended busy code 261 on the provider's read-only open after accepting a connection. There were 6 at Base A, 1 at Base B and 14 at the small-file provider. Each client had sent its 68-byte initial handshake. No service session started for the failed member. Native retrieval reported missing pinned chunks, and no complete readback, authorization or tensor callback was issued for that receiver. The incomplete clients had already received 67,109,834 verified payload bytes on earlier members. No interrupted transfer was silently retried or counted as a usable version. The checker permits the number of busy observations to vary on a fresh run.

The current open path configures zero SQLite busy timeout in `trillionnium/crates/trnm-data-availability/src/cell/store.rs` at `CellStoreV1::open_read_only`. The observations are consistent with contention during simultaneous opens. These data do not establish the internal SQLite cause or guarantee that keeping a handle open resolves every storage condition. There was no concurrent writer in these serving stores. There were no induced faults or protocol changes.

## Cache placement affects both bytes and work

Every client requests a full, locally pinned 16,777,444-byte release. Two clients request the Adapter child from the earlier fixture. Two request the shifted Base child. They have a verified common parent, distinct roots and different logical weight digests. Each consists of a 16 MiB plus 16-byte Base file, a 128-byte Adapter, a 63-byte rules file and a 21-byte runtime marker. There are 20 pieces in total. All files are retrieved in the version's native manifest order.

A, B and S are separate SQLite databases. A holds one child's Base and B the other's Base. Each Base has sixteen different 1 MiB pieces and the same final 16-byte piece. S holds both Adapters, the rules and the runtime. No serving store contains a complete version. The application checks positive and negative membership for both versions. The private assembly database is closed and removed before starting any consumers. Local metadata and a plan-derived source choice are provided to the application. This does not measure public peer discovery.

The table shows **one complete four-client batch** per row. Cache columns count fully retained MiB pieces of Base at the four clients. A vertical slash separates the two versions. All intermediate patterns also retain each small Base tail except for the indicated omission. Small files are missing in every network condition. The warm control retains all payload chunks. Every receiver starts without manifests and imports the current mapping.

| Pattern | Cached MiB pieces | Unprimed successes /24 | New payload B | TCP | Application RX + TX B | Source preparation B |
|---|---|---:|---:|---:|---:|---:|
| Cold | 0,0 / 0,0 and no tails | 16 | 67,109,776 | 16 | 67,240,660 | 67,109,776 |
| Even | 8,8 / 8,8 | 18 | 33,555,280 | 16 | 33,624,604 | 67,109,776 |
| Paired | 0,16 / 0,16 | 23 | 33,555,280 | 14 | 33,623,652 | 33,555,312 |
| Grouped | 0,0 / 16,16 | 20 | 33,555,280 | 14 | 33,623,652 | 33,555,312 |
| Tail | Paired, two 16-byte tails omitted at the fullest clients | 22 | 33,555,312 | 16 | 33,624,696 | 67,109,776 |
| Warm | 16,16 / 16,16 and small files | 24 | 0 | 0 | 0 | 0 |

The application's source preparation charge is the sum of whole file lengths passed to native `serve_member` for successful peer calls. The public release API in `cell/bep52_peer/release.rs` calls `CellBep52StorageSeedV2::prepare` on each connection, which reconstructs the binding from the pinned store in `cell/bep52_storage/peer.rs`. This is a semantic measure of input covered by preparation. It is not a disk I/O counter.

In particular, missing only two 16-byte tails adds **32 payload bytes**, two TCP connections and 1,044 application bytes compared with paired. It also requires two additional full Base preparations covering 33,554,464 bytes. With primed concurrent service, paired beat tail in all six matched release makespans and five of six process durations. Retaining full members and their short final pieces is worth trying when cache space permits. The data are too small to rank policies on arbitrary workloads.

| Profile | Serial mean batch ms | Primed mean batch ms | Primed through setup ms | Primed client p95 ms | Primed logical MiB/s after launch |
|---|---:|---:|---:|---:|---:|
| Cold | 663.69 | 632.62 | 1019.47 | 661.76 | 101.17 |
| Even | 579.52 | 570.97 | 1034.63 | 613.52 | 112.09 |
| Paired | 534.05 | 532.84 | 981.73 | 550.91 | 120.11 |
| Grouped | 579.55 | 528.58 | 965.61 | 541.36 | 121.08 |
| Tail | 561.07 | 580.41 | 1034.63 | 602.73 | 110.27 |

With equal retained bytes, paired and grouped have the same application traffic yet different work placement. In grouped, the two heavy transfers share one Base source. Primed beat serial in all six grouped batches and in only one of six paired batches. Even halves payload compared to cold, while repeated full-member verification, final readbacks, local work and four complete Base preparations remain. The measured post-launch rates therefore need separate reporting from traffic savings.

## Accounting and reproducibility

* Six rounds rotate cache order. Each network policy occupies each position within a profile twice. Slot assignment reverses on alternate rounds. Each of 96 processes constructs new fixtures, databases and development grants. Four Rust threads use one launch barrier and independent destination stores. A new loopback listener and worker handle each needed member using the assigned source database. A client processes members sequentially under one release session. This topology tests shared stores with multiple sockets inside one process. It does not test a public single-port dispatcher, multi-host bandwidth, shared trust, independent failure domains, durable custody or cross-process SQLite locking.
* Measured high water was four overlapping receiver intervals, four simultaneous native `serve_member` calls and three overlapping calls on the same source. All three distinct sources overlapped in 48 batches, including 12 primed batches. Twenty-seven of 30 primed batches had overlapping calls on one store. The checker reconstructs half-open native intervals using one monotonic Rust clock per batch. They include native preparation and peer I/O. Socket acceptance, mutex wait and database open are recorded separately. These are overlapping calls, without a claim of simultaneous wire progress.
* The 96 processes took 94.009 s of summed elapsed time and 138.371 CPU seconds. Peak reported process RSS was 109,796 KiB. The largest endpoint file-size observation after staging or service was 101,327,576 B across the three sources, four receivers and sidecars. Intermediate publisher space, temporary allocations and tmpfs page charges are separate. Process time includes publishing, local copying of seed chunks, cache prefill, network work, checks and reporting. It excludes compilation and temporary-directory deletion. The native launch clock begins immediately after the barrier and ends at each typed result or terminal failure. Per-batch makespan is the maximum of those offsets.
* Across 384 clients, 363 completed and 77 of 96 batches delivered all four releases, including the all-local controls. The original peer counters record 1,321 connection attempts, 210,023 completed block requests, 3,422,626,486 bytes of new payload, 3,425,787,023 received application bytes and 3,752,519 sent bytes. The latter includes 1,428 bytes on 21 failed handshakes. The checker reconciles all completed member ledgers in both directions. These figures exclude TCP/IP, retransmits and local IPC. Each successful client consumes one complete readback and a separate CPV4 scan. Each category reserves 6,090,212,172 bytes across the run. There were 1,522,532,352 exact F32 bit comparisons.
* Each sibling has its own transient development issuer, owner objects and parent reference. All clients import TCV2, CBM2 and the tensor metadata, reconstitute CTS1, validate the lineage and call the native member interface even on fully cached files. A successful client verifies the whole release, closes and reopens its CAS read-only, verifies the current CPV4 at fixture time 120 with its CPK2 pins and rechecks the exact typed tensors through the local residency API. Two local declaration bundles cost 24,550 canonical bytes per batch under the earlier study's object convention, or 49,100 bytes if copied once to each of four clients. Real endpoints and local pins are supplied in-process. No remote metadata transport, production authority, learned quality, adoption or Hepta FinalUse is claimed.
* Each receiving release has a 30-second deadline, 5-second request timeout, four connections, 18 MiB each direction, 2,200 messages and a single complete readback. Per accepted member, the server has a separately budgeted native session using the same ceilings and one actual connection. At most 16 server calls are possible in a batch. The local SQLite limits per database are 96 MiB main file, 64 MiB logical, 4,096 chunks and 32 manifests. The retained run used Linux tmpfs, one build job, an aggregate 180% CPU quota, niceness 10 and a 2 GiB job memory limit. This CPU-constrained sample does not establish a maximum.
* Before the recorded comparison, one setup rehearsal stopped because deleting fixed SQLite filenames left a sidecar. The runner now removes only its dedicated publisher directory. The next rehearsal completed a serialized batch and then stopped during concurrent opens with code 261. This motivated recording every busy termination and comparing opening policies. Neither rehearsal enters the 96-process sample. The measured run completed the prespecified order without dropping or rerunning a batch. No 100% result here implies a guarantee.

## Check and replay

From the review repository with the sibling experiments and source Git object `984ab6ad177ad2cdf275f7890b427a0ae957b1a1` available locally, use Python 3.11+.

```bash
bash scripts/project-preflight.sh
d=tests/experiments/cell_bep52_fanout
python3 -B "$d/audit.py" --brief
```

The checker validates 1,781 source entries, support pins, record hashes, exact roots, manifests, chunk sets, bytes, partial caches, service intervals, windows and terminal state. Its independent file and transcript reconstruction comes from the earlier scale verifier. The six `records/round-N.txt` files are base64-encoded zlib-compressed JSON. A reader can use `json.loads(zlib.decompress(base64.b64decode(raw)))`. Each member records digest, cached chunks, downloaded chunks and bytes, server counters, call start, service trace and call end. The service trace is source, accept time, admission, native begin and end. A failed open has no native begin and appends the SQLite code. Times are nanoseconds. A busy observation has no typed result.

Brief rows give label, completed requests, complete batches, actual new payload and peer bytes across six batches, peak receiver/native/same-source overlap, successful mean/p95/max latency, both logical rates and mean phase times. The phases are publish, distribute, prefill including assembly cleanup, optional priming, launch-to-terminal and entire process. Omit `--brief` for detailed group JSON. The checker accepts different timings and amounts of observed busy contention. A failure outside that explicit case aborts the run. Recording new signatures, native checks and timestamps requires a fresh replay.

Use an initially normal-priority Linux shell, Rust 1.95.0 with a locked offline Cargo cache, and fresh temporary paths. The launcher uses read-only library inputs when given `--cached` for a compatible earlier build. Otherwise it compiles the locked libraries. The example does not set cgroup limits.

```bash
bash scripts/project-preflight.sh
d=tests/experiments/cell_bep52_fanout
w=$(mktemp -d)
export CARGO_NET_OFFLINE=true RUSTUP_TOOLCHAIN=1.95.0 CARGO_BUILD_JOBS=1
nice -n 10 python3 -B "$d/runner.py" --work "$w/build" --out "$w/records" --temp /dev/shm
python3 -B "$d/audit.py" --records "$w/records" --work "$w/build" --brief
```

The compiler includes pinned fixture definitions in the private work directory. No crate is patched. The archived receipts were checked on the execution worker against the binary, generated helper and nine linked libraries. Offline checking without the build verifies source and record consistency. Standalone documents and signing keys are not exported.
