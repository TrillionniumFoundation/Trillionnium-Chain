# How piece size and the location of edits affect a 16 MiB model

**Moving 16 frequently edited weights to their own tensor cut a matching warm transfer to 128 payload bytes.** At a 1 MiB storage piece size the dense layout needed 16,777,216 bytes for the same logical edits. Moving every edit just 512 positions away restored the full 16,777,216-byte cost in both layouts. The smaller transfer still required a complete version scan, authorization and a typed read of 4,194,304 values.

This is a synthetic, single-host comparison of the native M09 BEP52 storage V2 path. The model is about 10.7 times the payload size of the earlier 1,573,202-byte multisource fixture. The experiment tests one publisher, one receiver, private temporary stores and IPv4 loopback. It measures neither multiple independent providers nor WAN performance. This fixture has no learned quality, adoption decision, production authorization or Hepta FinalUse.

## Matched design

Each run starts with positive F32 values 1 through 4,194,304. Two alternative children each negate sixteen words. The first set is at zero-based indices 128 + 262,144k for k from 0 through 15. The second set shifts every index by 512 words. Thus 64 bytes of F32 words are targeted, with 16 individual sign bytes changed.

* Dense uses one Base tensor. Split removes the first set of sixteen positions from Base and stores them in order in a separate Adapter tensor. An explicit rules file pins the layout. This mapping was chosen in advance to match the first pattern. A generic consumer would need to implement it. The split does not use a patch format.
* Every version includes the actual rules and a fixture runtime marker. Every weight file is a checked Safetensors container. Cold releases total 16,777,352 B dense and 16,777,444 B split. The marker is synthetic data. No executable runtime is fetched.
* Each of five piece widths has two layouts and two passes. The second pass reverses both the order of configurations and the order of children. Each of 20 fresh processes handles a new parent and both children, giving 60 releases. The children each name the same direct parent. Their cache retains the sibling if already present. Reversing order preserves every byte count. The checker reconstructs the evolving chunk set.
* One source SQLite store serves every required file through a bounded server thread, sequentially by member. The fixture owner knows which file changed. The receiver still calls `fetch_member` on every member, supplying no endpoint for wholly retained files. A single `CellBep52ReleaseSessionV2` at the receiver owns the complete reservation. It then calls `verify_complete`. No discovery or concurrency improvement is claimed.
* The local publisher constructs distinct TCV2 content, CBM2 mappings, CTS1 snapshot and plan pins, and signs a development CPV4 using an ephemeral in-memory key. The receiver imports each mapping under the local owner's pins, reconstitutes the exact CTS1, compares its bytes, verifies direct parentage, closes and reopens the received CAS read-only, and calls `verify_cached_at_with_pins` and `content_at` at fixture time 120. Each version has its own development issuer. No key material is retained.
* Native `admit_local_release_snapshot` and `with_local` expose the typed tensors. The consumer checks the rules, reads every F32, reconstructs logical order and checks every bit pattern. Python independently reconstructs all three logical digests, physical files, storage chunks, TCM1 identities, closures, TMR1 roots, metadata widths, cache inventories and peer transcripts.

## Results

All 60 releases passed, including 20 cold fills, 20 matching edits and 20 shifted edits. Each row below has two observations per layout and change type. Wire bytes sum actual application RX and TX, including the native peer handshake, metadata negotiation and frames. The two dense updates and the shifted split update always used the same wire count.

| Storage KiB | Dense warm payload B | Dense warm wire B | Split match wire B | Split match local objects B | Split shifted wire B |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 16 | 262,144 | 263,224 | 625 | 145,331 | 263,224 |
| 64 | 1,048,576 | 1,051,000 | 625 | 43,955 | 1,051,000 |
| 512 | 8,388,608 | 8,404,445 | 626 | 14,387 | 8,404,445 |
| 1,024 | 16,777,216 | 16,808,412 | 627 | 12,275 | 16,808,412 |
| 4,096 | 16,777,216 | 16,808,410 | 627 | 10,691 | 16,808,410 |

For these exact positions the dense and shifted payloads equal the smaller of 16 times the storage width and 16 MiB. The header and short tail remain part of each complete file. With 4 MiB pieces the changes fall in four chunks, and the unaffected tail stays cached. The split match requires one 64-byte header including its length prefix plus 64 bytes of values.

Across the full sweep the peers exchanged 595,583,060 received and 634,090 sent application bytes in 110 connections, covering 595,071,800 new payload bytes and 36,400 block requests. No TCP/IP framing, retransmissions, IP-level traffic or disk I/O are counted. The receiver reserved 1,006,643,880 B for the aggregate of complete release readbacks. The separate CPV4 checks reserved another equal volume. The typed consumer compared 251,658,240 F32 words. Individual file fetches also recheck complete payloads.

| Layout and edit | Runs | Median fetch ms | Median through typed use ms | Logical MiB/s through typed use |
| --- | ---: | ---: | ---: | ---: |
| Dense cold | 10 | 161.52 | 310.82 | 49.25 |
| Split cold | 10 | 159.96 | 308.99 | 49.79 |
| Dense match | 10 | 119.80 | 276.93 | 56.11 |
| Split match | 10 | 62.61 | 218.04 | 73.14 |
| Dense shifted | 10 | 116.22 | 278.88 | 55.68 |
| Split shifted | 10 | 117.71 | 267.97 | 57.65 |

Medians pool all five widths equally. Logical rate divides 160 MiB of tensor values by the sum of the ten receiver durations in each row. Cold newly transferred file payload divided by fetch time was 93.50 and 93.71 MiB/s for dense and split. Fetch timing starts after opening the session and includes local server setup, native source preparation, member transport, CAS work and member checks. The final receiver timing begins before opening the destination and importing local metadata. It includes release verification, close and reopen, CPV4, typed admission and the entire value comparison. It excludes publishing. Two samples per configuration on shared hardware do not establish a timing optimum.

## Cost of local metadata and the choice of layout

The fixture keeps owner inputs local. The object column sums canonical binary lengths of TCV2, TMA1, the 34 composition field bytes, each CBM2, CPK2, CPV4 and the direct parent TMR1 where applicable. These sum to 2,679,548 B over the sweep. The adapter rebuilds CTS1 so an additional copy of the embedded TCV1 is unnecessary. No overhead is assigned to owner provisioning, prior trust pins, endpoint lists, container framing or transport of these local declarations. A remote deployment would need to account for those separately.

For m members and n storage chunks, CBM2 records occupy 52m + 32n bytes. TCV2 adds 10 + 100m + 64n bytes to TCV1. TCM1 inside TCV1 already includes 36 bytes per chunk. Holding the member and lineage structure fixed, one more chunk therefore adds 132 bytes across these three components. This explains why the smallest pieces can be expensive even if only the tiny adapter changes.

As a conditional byte model, charge each local object once alongside measured application traffic. Let p be the fraction of warm requests whose edits exactly match the declared positions. The alternative is the specific shifted pattern. With costs I for a cold fill, H for a match and M for a shifted edit, minimize pH + (1−p)M, optionally adding I if each request also requires a fresh parent. The checker intersects all pairwise linear inequalities with exact rational arithmetic and checks 1,001 points. The following thresholds are rounded. At a boundary either adjacent configuration is optimal.

| Best of the ten configurations | Warm request p | Initial fill plus one warm request p |
| --- | ---: | ---: |
| Dense 16 KiB | 0–0.345% | 0–0.866% |
| Split 16 KiB | 0.345–87.131% | 0.866–74.251% |
| Split 64 KiB | 87.131–99.598% | 74.251–99.195% |
| Split 512 KiB | 99.598–99.956% | 99.195–99.912% |
| Split 4 MiB | 99.956–100% | 99.912–100% |

These thresholds are specific to the two chosen patterns, fixed shapes and full local object charge. They do not price CPU or delay. A partial match, different lineage or trusted reusable metadata changes the objective.

## Limits on larger transfers

The following values come from **source bounds and arithmetic only**. The measured payload remains 16 MiB of weights.

In `trillionnium/crates/trnm-data-availability/src/cell/`, `manifest.rs` permits storage widths from 16 KiB to 4 MiB in powers of two and at most 16,384 chunks per Cell. For this specific path `bep52_peer/release.rs` bounds the complete release at 16 GiB and 4,096 storage chunks. Sum the ceiling of each file length divided by its piece width. For the same dense layout with one common width, the base includes its aligned header, and two short files take one slot each. The table only checks the byte and chunk criteria. The test's smaller resource reservation cannot transfer these sizes.

| F32 data GiB | Smallest eligible KiB | Cold 16 KiB requests | Minimum seconds at 10 ms per reply |
| ---: | ---: | ---: | ---: |
| 1 | 512 | 65,539 | 655.39 |
| 4 | 2,048 | 262,147 | 2,621.47 |
| 8 | 4,096 | 524,291 | 5,242.91 |
| 15 | 4,096 | 983,043 | 9,830.43 |
| 16 | None | — | — |

`bep52_storage/peer.rs` sends one block request and waits for the correlated response before the next request. Storage pieces can grow while the wire block stays capped at 16 KiB. For this serial consumer, if every response takes at least R seconds from request, the B requested blocks take at least BR seconds, excluding all other costs. At 10 ms that bounds full-block throughput at 1.5625 MiB/s. At 100 ms the 15 GiB case alone needs at least 98,304.3 seconds, exceeding the native maximum session deadline of 86,400 seconds. These are conditional lower bounds on elapsed time. No delay was injected. Independent parallel sessions or a future separately budgeted request pipeline require their own measurements. Exactly 16 GiB of F32 data already leaves no room for the other required bytes in this release profile.

## Reproduce

From the repository root with Git and Python 3.11 or newer, retain the sibling `cell_v5_materialization` launcher and its public dependencies. The offline verifier uses the recorded source tree and original files. Live signature and transport checks require a fresh run.

```sh
bash scripts/project-preflight.sh
d=tests/experiments/cell_piece_scale
python3 -B "$d/verify.py"
```

For a fresh Linux run with Rust 1.95.0, starting niceness zero, private temporary directories, cached locked dependencies and the Git object `984ab6ad177ad2cdf275f7890b427a0ae957b1a1` available locally, run

```sh
bash scripts/project-preflight.sh
d=tests/experiments/cell_piece_scale
w=$(mktemp -d)
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_BUILD_JOBS=1 CARGO_NET_OFFLINE=true
nice -n 10 python3 -B "$d/probe.py" --work "$w/build" --out "$w/records"
python3 -B "$d/verify.py" --records "$w/records" --work "$w/build"
```

The capture used a finished build via `--cached PATH` on the last two commands. With `--work` the verifier checks the binary, Rust input and nine direct library digests. The launcher checks 1,781 public build inputs, runs sequentially, and places ephemeral data in `/dev/shm` by default. It requires 1 GiB free there and 2 GiB available memory before each run. The reference host used tmpfs, nice 10, a 130% CPU quota and a 1 GiB job memory cap. Peak native process RSS from wait4 was 51,120 KiB. Maximum final file lengths summed across the two stores were 100,917,248 B. These are distinct metrics. Neither bounds peak combined memory or WAL usage.

Each release has an independent receiver deadline of 30 seconds, a 5-second request timeout, at most four connections, 18 MiB per direction and 2,200 messages. Every member shares the same receiver accounting. Server sessions use the same ceilings per served file. Separate full release and CPV4 scan budgets each admit exactly one pass. Per-store caps are 96 MiB for the main database, 64 MiB logical, 4,096 chunks and 32 manifests. Two setup errors, an import order issue and a compilation lifetime error, were corrected before any captured transfer.

Record `sizes` lists complete bytes, chunks, TCV1, TCV2, TMA1, CTS1, combined CBM2, CPK2, CPV4 and parent root lengths. Each `tally.rows` entry records payload SHA-256, hits, new chunks, new bytes and provider counts. Endpoint counts are connections, RX bytes, TX bytes, received messages and sent messages. The native server counts an extra read for EOF. The `ns` entries are publisher elapsed, receiver ready, fetch interval, complete, authorized and through typed read. The last three are cumulative from receiver start. Verifier table rows are KiB, layout, phase, payload bytes, block count, wire bytes, local object bytes, their combined cost, median fetch ms and median receiver ms.
