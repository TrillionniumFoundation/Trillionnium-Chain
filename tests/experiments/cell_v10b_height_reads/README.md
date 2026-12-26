# Complete-height receiver checks and one requested shard across two machines

The ordinary public fixture loaded both pinned versions from a fresh receiver at **all 80 sampled heights from 20 through 99**. A second fixture had an unfilled first provider slot at 20 and 21. After a separately funded repair at 22, a new receiver succeeded at **all 78 remaining heights**. Its provider also supplied the missing 96-byte shard to a second machine. The second machine's independent cache moved from 51 to 52 verified inputs. Full parent and child verification succeeded and passed again after a process restart.

All runs used synthetic public candidate `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. The two machines share one operator. The cross-machine request and response used the operator's existing job channel. No external endpoint, TCP listener, independent custodian or production identity participated.

## One complete cold read at each sampled height

| New local development history | Direct | After repair |
|---|---:|---:|
| Source processes | 5 | 18 |
| Scheduled heights | 80 | 80 |
| Heights with a known missing slot before full loading | 0 | 2 |
| Distinct heights with cold success / attempted | 80 / 80 | 78 / 78 |
| Coverage of the scheduled heights | 100% | 97.5% |
| Extra prefix reads at 22 excluded from timed sample | 0 | 2 |
| Mean per sampled load, ms | 127.437 | 198.529 |
| Nearest-rank p95, ms | 137.343 | 365.887 |
| Maximum, ms | 149.668 | 568.378 |
| M12 claims during regular height samples | 87 | 88 |
| M12 sequence during regular height samples | 348 | 352 |

These are 158 branch-height samples. At 20 and 21 in the second history, the unfilled first target and absence of the full admission preceded the attempted-reads series. The 78-slot criterion was therefore unmet at those boundaries. No failed decode is counted there. The other two reads at 22 came from the [earlier repair procedure](../cell_v10b_pre_copy/README.md) freshly repeated inside this new history.

The nominal interval is [20, 100). The source ran a separate process for each batch ending at 39, 59, 79 and 99. At each sampled height it freshly materialized a SQLite receiver, read and checked all six CRS1 inputs for each of 13 bindings, reconstructed the same parent and child, closed and reopened the receiver read-only, verified the lineage and discarded that disposable receiver. Every sample consumed 203,244 CRS1 bytes. The receiver held 84,661 logical bytes in eight distinct chunks and seven manifests. Two TCV3 scans covered 14 chunks and a 131,312-byte payload reservation. The [existing public reader](../cell_v10b_catalog_handoff/catalog.rs) bound each read to the active block and the selected generation. Stored catalog and provider state, session pins, development chain and M12 journal remained on the local disk.

Durations use the Rust monotonic clock around one complete `Session::serve` including receiver cleanup, excluding block construction, driver startup and provider open. The requests are serial. No cache eviction at the OS level was attempted. Times from the two histories are descriptive. The source ran the direct history first and host load changed. Within the repaired history the first batch averaged 312.868 ms per read and the last averaged 132.528 ms. This design cannot isolate an effect of repair on latency.

Sampling every height tests discrete availability at the observed instant. It cannot demonstrate continuous readiness between samples, simultaneous requests, bounded WAN latency or availability when a different custodian is offline. In particular, earlier clock time within height 22 already included repair work. The two branches share blocks through 21 and differ from the repair funding block at 22. Both use the same generation-7 CRP1 plan, parent and child commitments, version set, slot operation and provider identity. These are distinct development chains. The exercise did not switch to a new model release during this interval.

## Actual request and returned input

1. The source created the ordinary direct control with a single full `Session::prepare`. It then initialized another chain and followed the [pre-copy sequence](../cell_v10b_pre_copy/README.md) from scratch. One planned early return on a separate candidate build occurred after original intent and before publication. With empty or fully staged source at 20, and again after an ordinary empty block at 21, the pending recheck did not copy. At 22 a new 400-unit development Task funded a distinct native repair. The original 615-unit Task reconciled the repaired slot. The source held this state at 22 awaiting an application request.
2. The desktop used its previous [public copy](../cell_v10b_passive_replica/README.md) only as fixture setup. The preparation utility opened that complete copy and wrote a **new incomplete input set** to an isolated directory. All originals were preserved. The live reader received slot streams 1, 4 and 5, and stream 0 without its first 96-byte unit. It imported only those 51 objects and exited. The fixture models one missing cache input by omission. It neither destroys an actual file nor demonstrates recovery after physical disk loss.
3. With the immutable plan and version metadata already resident, an independent inventory reopened the CAS, checked all 51 objects and found zero manifest-only rows. Twelve bindings had four selected inputs. The first binding had only three. The application deferred the whole release. It did not submit an underfilled codeword for decoding. The desktop then produced [request.json](records/request.json), with the expected plan, generation, binding index, slot and size.
4. That exact 121-byte request reached the first machine through the existing runtime. A new native process at height 22 reopened the original development state, loaded the descriptor and read the acknowledged first shard from its provider. It returned [answer.json](records/answer.json), a 492-byte application envelope including operation and store identifiers, the exact 96-byte CRS1 payload as hex and the source observation height. The response bytes also matched the first object of the earlier public stream. No chain database, payment record, binary, account material or deployment data followed the shard.
5. The desktop received the answer through the same operator channel. A fresh process confirmed the existing 51 inputs. A single `cache_shard` call admitted the newly returned unit. Another inventory confirmed all 52 selected inputs. A new native receiver verified the four selected slots for each binding and recovered the other 26 slots in memory. The codec charged 135,496 input, 334,522 reconstruction and 262,556 cache bytes. The receiver reopened read-only within that process and a new process independently repeated the TCV3 read. Both returned the same retained-set and lineage commitments as the six-input source.

The desktop CAS was on tmpfs. The job kept all original datasets and previously compiled artifacts. The desktop reader used its own locally built 382-file V10b source projection with the [same native M09 code](../cell_v10b_writer_reopen/README.md). Its standalone adapter changes only application input selection and the retained-view observation height. It uses the original cache, plan, verification and release APIs. The source was a full Node test build and the receiver an M09 release build. The two machines do not share a clock. The receiver uses **22 as an explicit pinned fixture height**. It did not independently follow the source chain, receive a fresh height proof or check a new access grant. The source could advance after responding. This is static version consistency under an existing owner pin. It grants no CPV4 or FinalUse authority.

### Byte and time accounting

| Desktop observation | Value |
|---|---:|
| Previously held owner, CRP1, parent and child metadata | 158,074 B |
| Initial CRS1 input | 135,400 B |
| Initial logical shard CAS | 152,689 B |
| Single additional CRS1 payload | 96 B |
| Additional logical CAS, including manifest | 435 B |
| Final logical shard CAS | 153,124 B |
| Request and response together | 613 B |
| Receiver process time plus explicit flushes for all eight steps | 292.129 ms |
| Receiver process time plus flushes from post-request inventory onward | 179.325 ms |
| Source process to reopen and read the one slot | 400.246 ms |

Exactly 613 application bytes encode the request and response. The measurement excludes operator wrappers, process-launch messages, transport overhead and all previous seeding costs. A comparison with one **uncompressed** whole-stream resend has 33,874 payload bytes on the latter side. This trial did not send another whole stream. The 96-byte marginal payload required the other 51 cached inputs and pinned metadata. At a fresh site the raw metadata and four streams alone sum to 293,570 bytes. The prior static copy also included two additional streams. This result supplies no end-to-end network speed measurement.

The desktop ran eight separate processes. Local times include a post-process fsync of the relevant database, WAL if present and parent directory on writable steps. The deferred read synchronized only the directory. These flushes on tmpfs do not establish power-loss durability. Neither the 87 ordinary Tasks nor the separate repair Task were paid in this sampling run. The [separate settlement experiment](../cell_v10b_repair_close/README.md) tested later monetary choices on other histories.

## Verification and reproduction

Keep the published sibling experiments together, including `cell_v10b_repair_close`, `cell_v10b_pre_copy`, `cell_v10b_writer_reopen`, `cell_v10b_passive_replica` and their dependencies. Use Python 3.11+ from this directory.

```sh
python3 -B verify.py
```

The verifier labels the historical control separately. The two `.txt` files contain compact sorted JSON compressed with zlib and Base64 encoded. The fresh repair prefix uses the earlier pinned records only to omit equal fields, with full per-process hashes checked after reconstruction. The verifier checks all sampled heights, chain tips, money and journal continuity, complete release identities, the exact two envelopes, every receiver operation, inventories and the verified lineage. The default check trusts the recorded host observations. Local optional paths recheck binaries, libraries and generated driver sources.

To repeat the logic on **one** local Linux machine, set `V` to the absolute public checkout at the exact candidate revision. Use Rust 1.95.0, cached locked dependencies, GNU patch and space for local builds. The command sequence creates isolated source and receiver paths. It does not open any network service.

```sh
set -eu
W="$(mktemp -d)"
RAM="$(mktemp -d /dev/shm/cell-receive.XXXXXXXX)"
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=1
(
  cd "$V"
  bash scripts/project-preflight.sh --audit
  cd trillionnium
  nice -n 10 cargo build --locked --offline -j1 -p trnm-pon-node --lib \
    --target-dir "$W/target" --message-format=json-render-diagnostics > "$W/libs.jsonl"
)
nice -n 10 python3 -B ../cell_v10b_pre_copy/prepare.py --candidate "$V" --work "$W/cut"
nice -n 10 python3 -B sample.py start --candidate "$V" --cut "$W/cut" --common "$W/common" \
  --deps "$W/target/debug/deps" --cargo "$W/libs.jsonl" --work "$W/source" --out "$W/out"
nice -n 10 python3 -B ../cell_v10b_writer_reopen/build.py --candidate "$V" --work "$W/base"
mkdir "$W/inbox"
cp ../cell_v10b_passive_replica/owner.json ../cell_v10b_passive_replica/objects/*.txt "$W/inbox/"
nice -n 10 python3 -B desktop.py issue --base "$W/base" --inbox "$W/inbox" \
  --work "$W/client" --cache "$RAM/cas"
cp "$W/client/request.json" "$W/out/request.json"
nice -n 10 python3 -B sample.py finish --work "$W/source" --out "$W/out" \
  --request "$W/out/request.json"
nice -n 10 python3 -B desktop.py complete --work "$W/client" --cache "$RAM/cas" \
  --answer "$W/out/answer.json" --out "$W/out/desktop.json"
python3 -B verify.py --candidate "$V" --cut "$W/cut" --common "$W/common" \
  --deps "$W/target/debug/deps" --cargo "$W/libs.jsonl" --work "$W/source" \
  --receiver "$W/client" --release "$W/base" --records "$W/out"
```

For the original two-machine arrangement the source ran `sample.py` and the desktop ran `desktop.py` on separate filesystems. Only the fixed public request and response were relayed in the retrieval step. The separate desktop observation JSON was collected after verification. Pre-existing build products were checked before reuse. The source used `--reuse` with its two verified prefix drivers and existing ordinary libraries without `--cargo`. Both new standalone drivers were compiled locally. The jobs requested nice +10, a 110% CPU ceiling and 2 GiB memory ceiling on each host.
