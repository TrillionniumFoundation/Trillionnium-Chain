# Cold Cell retrieval from disjoint providers

Three empty receivers each assembled a complete 1,573,202-byte synthetic release from eight independent provider processes on one Linux host. Three separate trials omitted the only source of a 44-byte configuration file. All stopped with 100 of 101 pieces retained, even though all three weight matrices had arrived. Each later resumed with one new source, one new reservation and fresh development authorization. Each then completed full validation and reopened without live providers.

The main engineering tradeoff in this fixture was lower peak provider output at substantially higher latency. Relative to five full-file BEP52 sources, the split path reduced maximum per-source response bytes from 525,140 to 262,447, increased total application traffic by 3.08%, and raised median receiver time through authorization from 248.591 to 2,415.412 ms. Discovery alone took a median 69.728 ms. These paths differ in transport, metadata, validation work and storage layout. This comparison cannot isolate a cause for the timing gap.

## Evidence and reproduction

The frozen public build inputs come from `984ab6ad177ad2cdf275f7890b427a0ae957b1a1`. The experiment uses sibling public harnesses `cell_shared_store`, `cell_multisource_delivery` and `cell_dht_pinned_retrieval`. Keep them together. Run from the repository root with Python 3.11 or newer. The first command checks the project. The verifier needs only Python's standard library, Git, the pinned Git tree object and the checked-out files. It reads the included records without network access or compilation.

```sh
bash scripts/project-preflight.sh
d=tests/experiments/cell_piece_cold
python3 -B "$d/verify.py"
```

Fresh runs require Linux, Rust 1.95.0, the locked Cargo packages already present locally, loopback TCP and a filesystem suitable for the native SQLite stores. Start with normal niceness 0. Use a separate empty work area per run. The example is compiled outside the checkout. The launcher also runs preflight and requests one offline Cargo job.

```sh
bash scripts/project-preflight.sh
d=tests/experiments/cell_piece_cold
w=$(mktemp -d)
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_BUILD_JOBS=1 CARGO_NET_OFFLINE=true
nice -n 10 python3 -B "$d/run.py" --work "$w/run" --out "$w/records"
python3 -B "$d/verify.py" --records "$w/records" --work "$w/run"
```

The captured run used ext4, niceness 10, Rust 1.95.0 and the optional `--cached PATH` on both commands. PATH points to a separate, completed `cell_store_disk` build with `build/` and `target/release/deps/`. This variant compares copied source hashes, links the example into the fresh work area and checks the nine explicitly linked library hashes. It never writes to the earlier target. The default Cargo rebuild above is an alternative recipe. The captured executable came from the cached path. `--support PATH` on both commands accepts a separate frozen `cell_shared_store` directory with the two other public harnesses beside it. The verifier checks those inputs too.

`records/metadata.json` binds source, fixture, executable, direct libraries, script, original journal and cycle digests. `verify.py` rebuilds both generations, validates the preexisting direct control with its frozen checker, derives the partition and framing costs from the fixture, verifies per-peer and receiver counters, recalculates typed outputs, and reserializes all twelve events in their original order. Success gives 9 completions, 18 application authorization scans and 7,077,888 typed F32 values read. The total is 63 data connections plus 42 discovery and descriptor connections, 14,158,818 payload bytes and 14,553,672 bidirectional application bytes. The per-cycle files deliberately retain all three expected incomplete observations. The optional `--work` also compares executable and journal digests. Replaying the signed network operations requires a fresh run. No signing material, owner files, transient databases or model binaries are distributed with the evidence.

## Inputs and process boundaries

Each cycle rotates the order of direct, split and absent. Repair immediately follows absent, in a new process. There are three trials of each condition. All target generation 3 of the public synthetic fixture. A separately pinned generation 2 parent manifest anchors lineage, with no generation 2 payload in the receiver. Cold means an empty receiver CAS, independent source stores and fresh authorization files. The operating system page cache was left alone.

* Three 128 by 1,024 F32 matrices occupy 524,376 B each, including 88 B of file metadata. Each file has 32 full pieces of 16,384 B plus an 88 B last piece. The two small files are 44 B of rules and 30 B of runtime configuration.
* Direct reuses the unchanged `cell_shared_store` control. Five processes serve one complete file each through `CellBep52SeedV1`. The owner supplies their addresses directly. The receiver writes to one CAS. Upstream `bep52_peer.rs` at line 697 requires complete file verification during seed preparation.
* Split takes the even and odd piece indices of each matrix into two disjoint stores. Two more stores hold the two small files, one each. Each process receives all five declarations plus only its assigned payload. At startup it checks the complete presence mask by reopening its own store read-only. The three pairs cover indices 0 through 32 exactly once. The fixture generator itself has the complete data.
* Absent starts seven sources. It omits the rules provider and its location record from the outset. The manifest still requires that file. There is no simulated crash, cancellation or noncompliant provider. The receiver reports `cell: no configured peer supplied the pinned bytes`. The harness stops before CPV4 or typed access and credits no release. This observation demonstrates the acquisition prerequisite. It does not test CPV4 rejecting an incomplete input.
* Repair starts after provider and discovery stores have been removed. Two process-level inventory reads agree on the retained state of 1,581,319 logical bytes, 100 chunks and five manifests. Fresh issuer material and a new descriptor identify only the rules source. The same receiver CAS grows by 76 logical bytes to 1,581,395, including a 32-byte key. All 100 prior chunks are cache hits. Each successful case removes the sources and descriptor first, then reopens the CAS for another full authorization and typed scan with its still-current owner files.

## Where discovery ends and the adapter begins

All native source paths in this section are relative to `trillionnium/crates/trnm-data-availability/src/cell`. At the pinned revision, `discovery/pq/auth.rs` lines 267–352 expose an authenticated single-Cell transfer. The internal peer discovery function is private. The public call retrieves that Cell through the native V1 transfer path. The harness therefore uses an application-defined descriptor between the two existing protocols.

1. In `location.rs` the local provisioner signs one standard `CellProviderRecordV3` per assigned manifest and loopback endpoint, with separate ephemeral development keys. It packs their ordered concatenation as a new pinned Cell. The controller knows all ports for provisioning and allowlisting.
2. Separate threads in the receiver process run the native authenticated rendezvous server and a bounded V1 descriptor server. A separate descriptor publisher announces its signed record to the pinned bootstrap. The client uses `fetch_authenticated_discovered_cell_to_file_pq_observed`, checks the returned manifest against the descriptor pin and decodes the retrieved bytes. The signed discovery directory advertises just this descriptor. Address records inside it are an application convention.
3. The adapter calls `verify_at` on each decoded record against the expected public roster, run namespace, manifest and Cell context, epoch, clock and allowed local ports. It requires active unique endpoints and clamps the release deadline to the earliest verified expiry. The separate TCQ3 call takes the resulting flat list. Its inventory requests can query a peer about other members. It receives no per-member source policy or proof of storage from the adapter. The verifier reconciles decoded identities and endpoints with the provisioned sources.
4. `cold.rs` uses the unmodified `serve_cells_persistent_rarest_first_with_ready` and `fetch_complete_version` implementations in `network/persistent.rs` line 601 and `version/network.rs` line 175. The receiver admits the independent owner declarations, checks parent, version, snapshot, content and magnet bindings and installs the five manifests locally. One TCQ3 session checks the complete TCV1 release in canonical manifest order. On success, five cache-only `fetch_cell_bep52_with_content` calls recheck the stronger TCV2 expectations with zero connections. The direct control performs content checking during its BEP52 acquisition.
5. Independent development owner material drives `verify_cached_at_with_pins` and `content_at` at fixture times 120 and 121. The CTS1 selection and `read_f32` calls cover 393,216 values per pass. The checker reproduces the three typed digests and selected snapshot. Discovery uses actual wall time. The launcher may wait before starting a trial near a 300-second epoch boundary. This wait is outside the measured attempt.

The discovery setup shares a process and a synthetic trust domain. The descriptor format, source provisioning, bridge and retry decision belong to this experiment. Independent multi-operator enrollment, an open DHT, public swarms, provider identity at the data socket, cross-host service guarantees, congestion, failure-domain independence, unattended repair and Hepta FinalUse are outside this result.

## Measured costs and reconciliation

Counts below are per attempt, identical across the three cycles. Payload excludes protocol framing. RX and TX are client-side application bytes in the data protocol. Discovery includes announcement, authenticated lookup and the separate descriptor transfer. The last row sums two reservations. It adds no extra trials.

| Path | Payload B | Data TCP | TCQ3 requests | Data RX B | Data TX B | Discovery TCP | Discovery RX B | Discovery TX B | All wire B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Direct | 1,573,202 | 5 | — | 1,576,174 | 2,412 | 0 | 0 | 0 | 1,578,586 |
| Split | 1,573,202 | 8 | 141 | 1,574,607 | 5,457 | 5 | 39,440 | 7,658 | 1,627,162 |
| Absent | 1,573,158 | 7 | 142 | 1,574,555 | 5,464 | 5 | 35,840 | 7,658 | 1,623,517 |
| Repair | 44 | 1 | 2 | 63 | 80 | 4 | 14,195 | 7,621 | 21,959 |
| Absent plus repair | 1,573,202 | 8 | 144 | 1,574,618 | 5,544 | 9 | 50,035 | 15,279 | 1,645,476 |

Direct uses both peer counters. TCQ3 RX is reconciled against each server's ledger. On failure, delivered payload is derived from the reopened store and the ledgers. TCQ3 and discovery TX are derived from native framing and observed counts. They are application-level estimates, excluding TCP/IP headers, connection setup and retransmissions.

* `network/persistent.rs` line 300 and `network.rs` lines 1388–1390 give 43 B per page query, 37 B per piece query and a 9 B response header. The five inventory pages return 62 B per peer including headers. Split has 40 pages and 101 payload requests. Absent has 35 pages, 100 payload requests and counters consistent with one ordinary 9 B miss per peer. Repair needs just a one-bit inventory page and one payload. Each source records an additional read attempt for connection close.
* With n sources the descriptor is 3,600n B, k pieces of up to 16,384 B and a manifest of 234 + 36k B. Announcement TX is 319 + 3,600 + 3,309 B and lookup TX is 319 B. Their responses are 3,369 and 6,938 B. Add 37 B TX and 9 B response framing per V1 descriptor manifest or piece. The fetch RX counter already includes the lookup response. See `discovery/pq/auth.rs` lines 35–39 and 810–837 and `network.rs` line 1316.
* Even though 99.9972% of release bytes had arrived, availability of the absent version was zero in these trials. The one-file recovery needed 21,959 B of application traffic for 44 B of new content. Both passes together spent 18,314 B more than split. A policy that counts only the missing file's bytes would understate the cost.
* Local setup is separate. Every attempt has 2,047 B of CPK2 and 3,573 B of CPV4, a 41,526 B owner JSON input per owner-only invocation, and the receiver inputs recorded separately by the verifier. Split adds 20,414 B of encoded local discovery rosters. The local provider input packets total 3,224,396 B for split versus 3,156,151 B for direct, including hexadecimal data. Logical source CAS totals are 1,616,122 and 1,581,395 B, respectively. These figures omit physical SQLite pages, WAL, allocator and OS overhead. They cannot estimate the cost of remote provisioning.

| Path | Discovery median ms | Data phase median ms | Decision min / median / max ms | Receiver CPU through decision median ms | Attempt median ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Direct | 0 | 230.954 | 248.522 / 248.591 / 323.180 | 75.756 | 561.741 |
| Split | 69.728 | 2,312.054 | 2,409.933 / 2,415.412 / 2,426.329 | 102.832 | 2,834.879 |
| Absent | 70.611 | 2,255.385 | 2,332.750 / 2,341.832 / 2,349.129 | 76.100 | 2,687.655 |
| Repair | 54.166 | 55.503 | 138.468 / 139.914 / 150.684 | 70.604 | 220.469 |
| Absent plus repair | 124.777 | 2,311.239 | 2,480.300 / 2,483.433 / 2,489.043 | 146.704 | 2,906.306 |

Decision spans receiver entry through CPV4 and cache accounting, or the fetch failure. It includes descriptor construction, discovery, data transfer and required rechecks. Attempt time also includes issuer setup, provider preparation, process management, the first typed read when applicable, inventory or reopening, and cleanup. Paired totals sum the two active intervals before taking medians. No waiting time for a source to return is modeled. Dividing three complete payloads by summed decision times gives 5.4870 MiB/s direct, 0.6207 MiB/s split and 0.6039 MiB/s for the paired path. These are small local measurements with different workloads and reservations. No tail or production throughput claim follows.

## Bounded resources

* TCQ3 allows 8 attempted connections, 160 requests, 32 requests per connection, 2 MiB of responses and parallelism 2 per attempt. Limits are 3 s per request with the original connection deadline retained, 10 s for acquisition and 20 s for the receiver, also constrained by live location expiries. Each source has one worker and connection, 32 attempts and a 30 s service window. Response caps are 270,000 B for a matrix share and 1,024 B for a tiny file. Split consumed all eight data connections. It has no spare dial in this profile.
* Descriptor operations have their own reservations of up to eight connections and 131,072 response bytes per client operation, 65,536 B per Cell, 3 s requests and 10 s overall under the outer receiver deadline. The two local services allow four connections each. The descriptor server has two workers and 65,536 response bytes. The original direct path has one connection, 1 MiB each way and 256 messages per BEP52 session, with the same 20 s receiver window.
* The receiver CAS uses 16 MiB database, 4 MiB logical, 134 chunk and 10 manifest limits. Loaded residency allows 1,573,202 B, two closures and 101 references. The second-process read has a separate 15 s budget. Retry obtains its own reservation and fresh development issuer. Its success does not extend the failed attempt or establish continuous availability.
