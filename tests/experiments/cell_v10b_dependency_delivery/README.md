# Cold release delivery with concurrent dependencies and a known missing provider

**Candidate 7f00287d4b0a1a6af9bc55d33b002afc1de5556c.** A native V2 release owner can schedule multiple members on one event loop. The public V3 complete-content owner at this commit exposes a mutable one-member call and no equivalent batch API. We preserved both profiles independently. **V3 member concurrency remains open.** No V2 observation is used in place of V3 qualification.

On the delayed loopback path with separate workers for each small file, scheduling the three dependencies together after the Base reduced their V2 median time from 258.67 to 87.27 ms. Allowing all four members to start together shortened the complete V2 path from 846.08 to 592.42 ms. With two workers sharing the same assignments as the prior observation, the corresponding complete times were 840.48 and 726.26 ms. On direct TCP the benefit was smaller.

A separate V3 experiment withheld one explicitly named local provider **before** each request. Two copies of the Base alone delivered 0/4 complete versions. Two copies of each original piece, distributed so no provider held the whole Base, delivered 6/6. Removing just one 27-byte tokenizer replica reduced this to 4/6. These counts cover the designated omissions and two network conditions.

## Owner and API boundaries

Paths below refer to `trillionnium/crates/trnm-data-availability` in the fixed candidate.

- `src/cell/bep52_peer/release/members.rs` lines 64–124 expose `fetch_members_scheduled` on `CellBep52ReleaseSessionV2`. Its native scheduler shares one operation, transport ledger, cancellation state and absolute deadline. Member positions are canonical. Shared socket addresses or chunk digests serialize. Unfinished members own their own cursors. Cache work, complete verification and publication still use the calling thread.
- `src/cell/bep52_storage/peer/parallel/members.rs` lines 75–104, 165–202 and 276–382 implement admission, publication and aggregate staging. The V2 path passes no TCV2 content pin. `src/cell/bep52_peer/release.rs` lines 380–429 re-read every stored manifest and piece, checking original BEP52 and payload identities. Every V2 run calls that entry before local computation.
- `src/cell/bep52_peer/release/content_v3.rs` lines 123–193 and 228–344 keep the transport private, reserve two scans per member, check the TCV2 content binding during acquisition, and verify the complete union. Each V3 run retains that original owner for every call including the terminal scan. No wrapper splits the V3 session or substitutes V2 verification. A common local fixture gives both harnesses a V2 and V3 identifier for comparison. Only V3 uses the additional binding in its transport and complete check.
- `dependencies.rs` lines 52–133 assign finite source budgets. Lines 144–206 call the native schedulers. Lines 347–403 reopen the receiver, check the current operation and release, and invoke the original typed callback only after the successful readback. The V2 and V3 paths both admit the same separate local CTS1 snapshot and compute y = 2x + 1 on all 4,193,278 F32 inputs. This is a synthetic exact-value test. No exercise of CPV4, revocation, durable selection, production authorization, sealed handoff, Hepta FinalUse, training quality or consensus is claimed.

## Matched live trials

The public fixture, example helper fragments and independent Python oracle come from the adjacent [three-mode experiment](../cell_v10b_three_modes/README.md). Each row starts in a new process. Its 16 MiB Base has four equal storage pieces. Runtime, tokenizer and rules add 34, 27 and 59 bytes. Each source gets its own SQLite CAS. Presence and absence of assigned pieces are read back, then the original producer CAS and source files are removed. The receiver starts empty. Trusted descriptors, content pins and endpoint locations are pre-provisioned locally and excluded from the measured traffic.

The two layouts use the same five TCP connections to distinct listener addresses, all on IPv4 loopback. A listener serves one member at a time. In **paired**, provider 0 holds Base pieces 0 and 2, runtime and rules. Provider 1 holds pieces 1 and 3 and tokenizer. Each provider serially accepts its member listeners in canonical order under one metered source owner. In **independent**, two providers serve only those Base pieces and three other workers each serve one dependency. These workers are threads in one process on one host. They cannot establish independent infrastructure.

- **one** schedules one V2 batch with at most one active member.
- **tail** schedules the Base first and the three dependencies in a second concurrent V2 batch. Both calls retain the original owner.
- **all** schedules one V2 batch with up to four active members. All three V2 modes have five reserved peer slots at most and an 8 MiB global staging ceiling.
- **v3** fetches members sequentially under the V3 complete-content owner. Each Base still uses two simultaneous peer slots. Its time is a control for this separate profile.

The canonical order is Base, runtime, tokenizer, rules. Each V2 batch returns a canonical report vector and a separate completion order. All observed independent-worker `all` runs completed 1, 2, 3, 0. All paired `all` runs finished Base first. At 20 ms the observed peak active peer counts for `all` were two and five for paired and independent, respectively. Every live case reached an 8 MiB staging high-water mark. This covers original chunk buffers. The largest measured whole-process RSS was 64.98 MiB.

| Layout | Mode | Direct fetch ms | Direct complete ms | 20 ms fetch ms | 20 ms complete ms | 20 ms complete MiB/s |
|---|---|---:|---:|---:|---:|---:|
| Paired | one | 122.12 | 349.46 | 609.43 | 840.48 | 19.04 |
| Paired | tail | 119.52 | 348.31 | 508.43 | 738.41 | 21.67 |
| Paired | all | 116.83 | 344.10 | 497.85 | 726.26 | 21.98 |
| Paired | v3 | 173.42 | 433.64 | 658.91 | 921.37 | 17.36 |
| Independent | one | 129.42 | 356.43 | 615.36 | 846.08 | 18.92 |
| Independent | tail | 121.35 | 350.37 | 442.44 | 672.73 | 23.85 |
| Independent | all | 115.17 | 344.48 | 360.34 | 592.42 | 26.98 |
| Independent | v3 | 176.55 | 439.42 | 656.94 | 920.88 | 17.36 |

All 64 live trials passed. Each table cell has four fresh observations. Round order balances mode positions and alternates network and placement order. Times are medians. Rates use four times 16,777,336 newly delivered payload bytes divided by summed complete seconds and 1,048,576. Speedups are medians of within-round baseline duration divided by treatment duration. Relative to V2 one, delayed V2 all reached 1.154× complete speedup in paired and 1.420× in independent, winning 4/4 pairs in each layout. Direct TCP reached 1.018× and 1.035× respectively. This small cohort provides descriptive comparisons without an SLA or population tail bound.

For one, the three small members' durations do not overlap and are summed. For tail we time the second batch. For all we avoid summing overlapping member durations. The corresponding delayed paired times were 256.67 and 161.70 ms. The V3 controls spent 258.86 and 257.97 ms on three sequential dependencies in paired and independent. Merely moving those files to dedicated workers leaves serialized client requests.

Fetch includes the native acquisition calls and local report collection. Complete starts before creating the empty receiver and listeners, includes all transfers, thread and proxy joins, same-process CAS close and read-only reopen, full readback and typed computation. The process wall clock additionally includes fixture generation, source staging and teardown. The delayed independent V2 one and all medians on this wider clock were 1,080.29 and 819.59 ms. Metadata preparation and the shared cache state of the host matter when interpreting any of these times.

## Explicit quotas and accounting

Each acquisition has a 60 s absolute deadline set immediately after fixture construction and 5 s request timeout. The original client limits are six connections, 64 MiB each direction, 10,000 messages and one full readback of 16,777,336 bytes in seven pieces. V3 separately admits four member attempts, 33,554,672 scan bytes and 14 scan piece references. Each member has a 64-request window per peer.

Each trial fixes total source maxima at six connections, 64 MiB each way, 10,000 messages, 24 loads, 192 MiB logical reads, 768 MiB hash credits and 10 s thread CPU time. Each provider uses the same native metered partial-source API even when holding all of one file. Provider shares are decided **before** any network calls. One or two live providers divide these limits evenly. With five workers the per-provider connection allowances are 2, 1, 1, 1, 1. Directional MiB are 20, 20, 8, 8, 8. CPU seconds are 3, 3, 2, 1, 1 with 1,000 message credits per second allocated. The load limits are 6, 6, 4, 4, 4 with 8 MiB read and 32 MiB hash allowances per permitted load. No in-flight reallocation, top-up or owner reset occurs.

Every live case used 16,792,344 client RX bytes, 18,129 TX bytes, 14 source loads, 117,440,512 read credits and 184,680,416 hash credits. These are application wire counters and conservative work reservations. The client and all providers reconcile exactly in bytes, with the proxy direction counters checked separately. TCP/IP headers are excluded. The delayed path uses the candidate queued proxy with each direction nominally delayed 10 ms per timestamped segment. Neither a fixed effective RTT nor real WAN bandwidth is inferred.

## One known absence and minimum replication

All 24 controls use V3. Each provider's CAS is created and inventoried before the experiment. For the designated provider we never open a listener or start a worker. For each small file the caller selects one eligible live source with the fewest already assigned calls, breaking ties by index. If none exists the record explicitly marks it unserved. For the Base it contacts every live holder. Availability is evaluated by the native complete readback, including when some members were absent or the Base was only partly received.

| Layout | Initial stored payload bytes | Missing provider observations | Complete |
|---|---:|---|---:|
| stripe | 16,777,336 | Omit either paired provider at both delays | 0/4 |
| basecopies | 33,554,552 | Both hold all Base pieces, dependencies remain split | 0/4 |
| copies | 33,554,672 | Each of two holds every object | 4/4 |
| double | 33,554,672 | Each of three is omitted at both delays | 6/6 |
| short | 33,554,645 | Remove one tokenizer replica from double | 4/6 |

In double the ordered holder sets for Base pieces 0–3 are {0,1}, {0,1}, {0,2}, {1,2}. Runtime, tokenizer and rules are held by {0,1}, {1,2}, {0,2}. Thus each provider lacks a Base piece and each surviving pair covers all objects. In short, provider 2 lacks its tokenizer replica. Omitting provider 1 leaves 16,777,309 verified bytes, but the 27-byte gap prevents the full read and typed use. The two failures occurred under both clock conditions. Across all ten incomplete trials the receiver downloaded 134,218,394 payload bytes, charged 134,334,382 RX and 143,288 TX bytes, and reserved ten full terminal scans. Failure preserves work already spent. The checker reconstructs the retained CAS inventory after each refusal. No failed trial enters the computation callback.

For exact, uncoded copies and arbitrary removal of one of three positions, every positive-length object needs at least two holders. Otherwise removing its sole holder loses it. Two per object also suffice for **coverage** when all remaining holders and metadata are accessible. Consequently the minimum total payload is twice 16,777,336 bytes. The offline enumeration considers all 3⁷ placements at this minimum. Among 972 placements where no single provider holds the full Base, the smallest possible maximum payload per provider is 12,582,973 bytes, achieved by 72 placements. This follows also from the Base counts 3, 3, 2 and splitting at least one copy of each dependency between the two larger holders. The best split of 34, 27 and 59 yields 61 and 59 bytes. Double minimizes total copied payload. Its maximum is 12,583,005 bytes, 32 bytes above the separate peak optimum. These counts exclude manifests, indexing, physical storage overhead, active repair and erasure coding.

Coverage remains conditional on working endpoints and feasible service budgets. Here omission is known before the source grants are sized. A preassigned three-connection quota on a lone surviving full mirror would fall short of the four calls needed. No fixed per-provider failover commitment, unannounced outage detection or crash recovery is inferred. The deliberate omissions test ordinary absence only.

## Next engineering decision

The evidence supports testing a dedicated V3 scheduled acquisition entry in the candidate, with the existing single content session retaining its own member debits, per-chunk content checks, failure counters, and final scan. The existing V2 scheduler identifies an attainable direction for comparison. V3 code would need separate implementation and tests before claiming that speedup, including partial completion, shared-object serialization and unchanged deadlines. More local serving workers do not supply independent durability.

## Replay

Use this directory alongside the unchanged `cell_v10b_three_modes` directory. The reviewer uses Python 3.11+ and the prior independent oracle. It reconstructs the synthetic fixture, canonical hashes, holder sets, cumulative provider ledgers, linked caller results, credits, CAS inventories, completion conditions and output. Each batch text file is a base64-encoded zlib-compressed JSON array. Metadata stores input and output hashes, including both the support executable and the actual experiment executable. No private model or production credentials are needed.

```sh
python3 -B check.py
python3 -B check.py --candidate "$V"
```

For a new run use a disposable local checkout `V` at the pinned candidate, cached Rust 1.95.0 and locked dependencies, Linux loopback, and at least 256 MiB free under /dev/shm. Select new output paths. Optional `--cargo` reads a fresh Cargo build's JSON artifact list. The recorded run instead linked existing test-profile rlibs directly using the previous experiment's names. The standalone driver uses optimization level 2 with checked overflow. On Linux x86_64, Python 3.14.4 launched trials at nice 10 under a requested 180% CPU quota and 2 GiB memory cap. The application uses SQLite files in temporary memory-backed storage. A separate six-case smoke check preceded the formal cohort. All planned formal observations, including ten unavailable versions, are retained.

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
nice -n 10 python3 -B run.py --candidate "$V" --deps "$deps" --cargo "$W/libs.jsonl" \
  --work "$W/build" --out "$W/results"
python3 -B check.py --candidate "$V" --deps "$deps" --records "$W/results" \
  --binary "$W/build/dependencies"
```

The original candidate, Cargo target and previous experiment are read-only inputs. Source comparison covers 320 candidate M09 files and both workspace Cargo files. Receipt hashes are consistency checks and do not establish third-party attestation.
