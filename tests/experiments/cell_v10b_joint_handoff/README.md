# Overlapping local retention terms with complete lineage reads and Task accounting

Three isolated development chains each reached height 140. Each chain produced **92 complete cold retained-set reads at 90 consecutive active heights**, including two reads at each of heights 98 and 99 from the two separately funded provider generations. Each read included both the child and its declared parent. After height 99, the new store alone served every request through height 109. No raw payload seed or previous receiver cache was available for these reads.

This extends [the one-slot renewal](../cell_v10b_shard_term/README.md) at the same public candidate `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. The earlier experiment renewed one original slot. The new experiment independently opens every required Task and retention effect for a complete two-version service. No production key, public endpoint, remote peer, real transfer or model authorization is involved. All monetary values are development test units with no market value.

## Same chain height, different observations

The test keeps one active development tip fixed during each group of sequential reads. A process finishes before the next one opens the databases. Observing both generations at the same height establishes an overlap under this schedule. It does not establish atomicity, concurrent process availability or uptime between observations.

| Heights | Operation |
|---|---|
| 1–20 | Reserve 48 Tasks over 12 blocks. At 13 transfer four 4,096-unit fee floats, then continue to 20. In a new process admit the 48 original physical effects for [20,100). Delete all payload seeds and staging files. |
| 20–97 | Request one complete lineage per height. Each request opens a new, empty receiver and discards it after verification. Include four new sponsor reservations per block starting at 82. The final new reservation lands at 93 for six providers or 89 for four. |
| 98 | With every Task funded, first reopen the original effects. Admit the replacement effects for just the first four of eight chunk jobs. Close everything and delete staging. A different process replays all existing effects with an empty input cache and adds only the missing four jobs. Each fresh slot comes from the corresponding old provider read. Serve both complete rosters from separate empty receivers. |
| 99 | Delete staging again. In a fresh process reopen and replay both generations with no input data. Confirm all 96 or 80 ACKs, unchanged M12 journal and two complete lineage reads at this tip. |
| 100–109 | Retire all 48 original operations at 100. Serve only the new roster. Old Tasks settle at 101–108 while the replacements still serve data. Reopen between 103 and 104 and again at 109 to compare both layers during settlement. |
| 110–140 | Retire the replacements at 110. The two paid cases settle new Tasks at 111–118. The mixed case omits every new receipt and acceptance. Its four groups of new Task balances return at 130–133. Close all expired local budgets at 140, reopen, repeat retirements and reobserve payments. |

The 11 process actions on each chain are `fund`, `store`, `old`, `partial`, `resume`, `both`, `switch`, `new`, `last`, `finish` and `reopen`. These are clean process exits. There is no simulated power loss, forced crash or reserved-but-unacknowledged slot in this run. At the partial cut every already admitted slot returned an ACK. The two exits at height 98 separate funded Tasks, admitted effects and complete data. On the six-provider chain, for example, the first two exits show 96 Task rows and 96,000 remaining test units, with only 48 and then 72 physical claims recorded. The replacement becomes complete only after admitting the remaining 24.

## What was measured

The first term always had eight jobs with six slots each. The new term was [98,110). Three independent networks used the following replacement policies.

| Per-chain result | Six paid | Four paid | Four lapse |
|---|---:|---:|---:|
| New-term slots | 48 | 32 | 32 |
| Total Tasks, initial ACKs and final retirements, each | 96 | 80 | 80 |
| Replayed physical ACKs with an empty input cache | 408 | 336 | 336 |
| Peak aligned physical arena reservations, B | 638,976 | 532,480 | 532,480 |
| Cumulative physical reservation, byte-blocks | 29,392,896 | 28,114,944 | 28,114,944 |
| Source payload bytes copied to replacements | 126,954 | 84,636 | 84,636 |
| Slots read for the 92 requests alone | 4,416 | 4,224 | 4,224 |
| CRS1 bytes admitted for requests alone | 11,679,768 | 11,171,952 | 11,171,952 |
| Gross historical beneficiary credit | 96,000 | 80,000 | 48,000 |
| Expired Task balance returned to sponsor | 0 | 0 | 32,000 |
| Total fees of the seven tracked accounts | 107,276 | 89,596 | 67,644 |
| Sponsor closing balance | 9,813,268 | 9,841,460 | 9,884,436 |

The total across all chains is 276 full retained-set reads, 256 distinct new retention effects and 224 paid Tasks. The two four-provider runs delivered the same workload and consumed the same storage budget. In the lapse case the 32,000-unit new term had no native beneficiary payment. The closed journal still committed 80,000 units because reservation history and payment history are different quantities.

### Content, capacity and durability

* The [original synthetic lineage](../cell_v10b_retained_shards/fixture.py) contains a 65,536-byte model file plus 120 bytes of other files per version. The parent contributes a distinct first piece. Shared content is stored once using the child's source bindings for jobs 0–6 and the parent's divergent first piece for job 7. The union of the two releases has seven unique manifests and eight distinct source pieces totaling 82,040 bytes. Metadata and content pins are independently generated and remain present after payload deletion.
* Each read uses the public provider read API and `repair_chunk_to_cache` with the exact job binding, codeword and pinned TCV2. It then closes the receiver, opens it read-only and calls `verify_content_lineage_cached` against the two exact versions, the selected TCV3 lineage and the epoch-specific retained owner window through the end of that term. Each read verifies two full scans with 14 chunks and 131,312 payload bytes, including repeated content. The CAS reports 84,661 logical bytes. This route exercises byte-level loader validation. There is no tensor inference, CPV4, CURRENT selection or Hepta FinalUse here.
* For width `w`, the eight jobs require `21,159 × w` CRS1 input bytes. Both widths charge 208,994 reconstruction bytes and 164,080 cache bytes per request. Four input slots suffice to reconstruct and verify the two absent shards per job in memory. These computed shards are never installed as durable capacity. Each original and new target reports zero repair writes. The four-slot renewal has no remaining erasure margin. A six-slot renewal holds two extra slots per job. No fault injection was performed.
* One provider holds five 8,192-byte and three 4,096-byte reservations. The byte-block calculation is `53,248 × (6 × 80 + w × 12)`. Both generations count in full during the overlap. Filesystem allocation, SQL I/O, process memory and wall-clock bandwidth are outside these logical budgets. Request counters exclude setup, handoff and ACK reconciliation. Physical retirement is a status transition, with no claim of secure deletion.

### Funding and durable inputs

The sponsor is dev account 0. Accounts 1, 2, 4, 5, 6 and 7 are the original parties. Account 3 mines the chain outside the seven-account balance comparison. Each large Task locks 1,231 and each small Task locks 615. Task creation costs 419, a float transfer costs 299 and each successful payment costs 343 to the provider and 343 to the sponsor for the ordinary tag-4 and tag-5 transactions. Gross historical credit is measured before fee spending. Neither storage profitability nor a return in real currency follows. At each final tip the seven remaining balances plus their fees equal 30,000,000.

At the height-104 cold boundary all 48 old effects have retired. The first 24 old Tasks have settled 29,544. The remaining Task balance is 66,456 or 50,456. The active new term then completes a fresh read at 104. Height 109 reopens with all 48 old payments observed. The native observer rechecks every historical operation and amount on the current branch at 140, where every Task row is gone. A payment observation records the observation tip. Its transaction inclusion height is checked separately. The local controller reports positive resources only for successful service and retirement. The ordinary funding protocol does not independently prove the whole per-height service history.

This recovery retained the Node branch database, M12 event database, both generations of physical provider directories including their descriptors, and the application roster, raw TCV2 metadata, pinned manifests, job IDs, Task IDs, operation IDs, subjects and accepted transaction IDs. Prior payload seeds and receiver/staging CAS files were unnecessary after original admission. The experiment establishes one sufficient state bundle. It neither proves that every retained item is necessary nor recovers missing owner metadata. The controller's JSON sidecars use normal clean writes. This is not a crash-atomic multi-store checkpoint.

The [per-slot native adapter](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/storage_service/shard.rs) checks actual Task funding and each M12 policy and reconciles prior acknowledgements. The application joins these calls to the [read-only lineage validator](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/src/cell/version_content_closure_v3.rs). The separate [complete CRP1 plan adapter](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan.rs) requires a durable TCA3 catalog, immutable plan and six exact slots per canonical chunk. None of the three runs measures that aggregate path. Four-slot decodability cannot stand in for CRP1 admission. The schedule fixes one or two sequential requests per height. It is not a throughput or ongoing queue-stability result.

## Check or reproduce

Keep the sibling experiment directories in their repository layout, including [the existing funding harness](../cell_v10b_shard_accounts/fund.py) and its public fixture dependencies. From this directory, with Python 3.11 or newer, run the following commands. The optional second command also checks the owner sources at an absolute candidate checkout `V`.

```sh
python3 -B check_joint.py
python3 -B check_joint.py --candidate "$V"
```

Each `records/*.txt` is base64 of zlib-compressed JSON. Sections contain all 11 phases. The `sync` and `ledger.budgets` arrays use lossless, zero-based row references into `store.effects` and `partial.journals`. [The checker](check_joint.py) expands them and independently computes Task identities, CSP1 provider, operation and effect pins, budgets, receipts and per-height accounting. It checks recorded transaction IDs against native observations. It does not independently execute raw blocks or validate transaction signatures. Records omit private materials, raw signed transactions and databases.

The `loads` row contains epoch, height, active tip, requested slot count, recovered bytes, reconstructed extra slot count, codec attempts, admitted input, reconstruction and cache bytes, receiver chunks, manifests and logical bytes, then the native lineage observation. The final vector contains epoch, height, retained-set commitment, lineage commitment, scans, chunks and payload bytes. Monetary checkpoints contain height, tip, seven balances, existing Task count, remaining escrow, M12 sequence, claim count and cumulative totals for committed units, historical beneficiary credit, gross debit, pending effects, retained bytes and byte-blocks.

For an independent Linux run use Rust 1.95.0, cached locked dependencies, a separate absolute candidate checkout and a temporary working directory.

```sh
set -eu
W="$(mktemp -d)"
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=1
(
  cd "$V"
  bash scripts/project-preflight.sh --audit
  cd trillionnium
  cargo build --locked --offline -j1 -p trnm-pon-node --lib \
    --target-dir "$W/target" --message-format=json-render-diagnostics > "$W/libs.jsonl"
)
deps="$W/target/debug/deps"
nice -n 10 python3 -B joint.py --candidate "$V" --deps "$deps" \
  --cargo "$W/libs.jsonl" --work "$W/driver" --temp "$W" --out "$W/out"
python3 -B check_joint.py --candidate "$V" --deps "$deps" --work "$W/driver" \
  --records "$W/out"
```

The measured run reused the pinned offline Node libraries without `--cargo`. The driver uses one Node worker, nice 10, a requested 110% CPU quota and 2 GiB memory limit. The driver uses a fresh temporary directory per network. Two initial small fixture attempts failed at creation of the next provider directory. The corrected driver supplies the explicit parent path `./` and completed the two-job rehearsal before the full runs. The optional `--smoke` rehearses just two jobs without complete TCV3 verification. The checker accepts only full records. All three full trials are included.
