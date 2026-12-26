# Joint TCA3 and CRP1 retention across a two-version handoff

A single local development branch reached height 150. **All 174 ordinary Tasks settled.** Both original and renewed TCA3 catalogs and their complete six-slot CRP1 plans reopened with their M12 history. The same child and parent passed 92 cold TCV3 reads across 90 consecutive heights. The original chain, both archives and the independent M12 database were retained through all 12 processes. These are new observations on public candidate `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`.

The previous [per-slot experiment](../cell_v10b_joint_handoff/README.md) reached the same two-version content with eight source chunks. This run exercises the [native complete-version adapter](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/storage_service/version.rs) and [native complete-plan adapter](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan.rs). Their extra bindings and actual catalog copies change the accounting substantially.

## Result and scope

| Per term, same complete two-version input | Earlier six-slot path | Native TCA3 + CRP1 |
|---|---:|---:|
| Unique receiver chunks | 8 | 8 |
| Independently protected chunk bindings | 8 | 13 |
| Retained CSP1 slots | 48 | 78 |
| CRS1 input per cold lineage request, B | 126,954 | 203,244 |
| Aligned provider arena, B | 319,488 | 516,096 |
| Additional TCA3 member arena, B | 0 | 151,552 |
| Separate version service reservation, B | 0 | 131,312 |
| M12 retained-byte charges, B | 319,488 | 798,960 |
| Tasks per term | 48 | 87 |

The [plan builder](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/src/cell/erasure/retained_plan.rs) uses the complete manifest union. It deduplicates the one shared 34-byte runtime manifest. Each model has its own four-piece base, tokenizer and configuration manifest. The same payload digest under different manifest IDs still gives different chunk bindings. The resulting 13 bindings cover 131,278 source bytes. Their 78 physical slots consume **60.1% more CRS1 input** per request than the eight-content path. This cost remains even when the disposable receiver ultimately stores just 82,040 distinct payload bytes in eight chunks and seven manifests.

Each archive has two TCA3 version roots, seven physical members and 78 provider slots. A root costs a separate service reservation for its 65,656-byte complete release. The two service reservations do not create another copy of either model. The six providers each use 21 pages of 4,096 bytes. The catalog member arena uses 37 pages. During the paid overlap the physically reserved total is 1,335,296 bytes, and the total M12 charge is 1,597,920 retained bytes. Across 80 and 12 blocks the respective totals are **61,423,616 physical byte-blocks and 73,504,320 M12 byte-blocks**. Filesystem metadata and SQL pages are outside both amounts.

## Sequence of observations

| Height | Evidence |
|---|---|
| 1–20 | Fund 87 Tasks over 15 blocks and send four separate 4,096-unit fee floats at 16. The next process admits the original two TCA3 roots, seven member obligations and one 78-slot CRP1 plan for [20,100). |
| 20–97 | Remove seeds and staging. Reopen the original catalog and immutable plan, reconcile all 87 effects, then serve one complete request per height. Reserve all replacement Tasks at 80–94. |
| 98 | Use only the original plan's provider reads to reconstruct both versions into an empty receiver. Reopen it read-only, verify TCV3, and use this receiver as the input to a fresh TCA3 catalog for [98,110). Create a second plan. Admit its first 36 effects through the original per-slot API and cleanly stop. |
| 98 again | Delete all temporary receiver and staging CAS files. Reopen the replacement catalog with its saved CVA3 anchor and open CRP1 with its independent saved commitment. Replay both version effects without any input cache data. Restage all 78 slots from that TCA3 catalog. The aggregate call returns 36 Done and 42 New. Verify another cold TCV3 read under the same tip. |
| 99 | In a fresh process reconcile both whole plans and both catalogs without restaging anything. There are 156 Done slot receipts and two successful cold lineage reads. M12 remains at sequence 696 across this step. |
| 100–109 | Reopen the new service at 100 and 105. Retire the old plan, roots and member services at 100. Continue serving only the replacement while old payments begin. |
| 110–130 | Retire all replacement duties at 110. Old payments finish at 115, new payments occur at 116–130. Every acceptance is before its corresponding monetary Task deadline. |
| 131–150 | Advance through expiration. Reobserve historical payments and close 174 budgets. Reopen, repeat physical retirements, reobserve every payment and compare complete M12 reports and balances again. |

The two provider generations use separate catalog stores, provider IDs scoped by store generation and distinct funding, budget and claim identities. Each catalog starts with its own generation-zero anchor, reaches **catalog epoch 4** after two reserve/ACK pairs and reaches 6 after two retirements. Provider generations 7 and 8 are distinct from those catalog epochs. During turnover the runs preserve both complete archives. This is a deliberate application handoff. It is not an in-place catalog mutation, automatic scheduler, replicated owner election or chain reorganization.

Seven full native plan calls returned the same charge of 13 codec attempts, 203,244 input bytes, 334,522 reconstruction bytes and zero cache reservations apiece. Those verification calls are separate from the 92 consumer reads. Every request rereads all 78 slots into a fresh CAS, runs 13 pinned repairs to cache, reopens read-only and checks the actual catalog service set and retained lineage. Each read reserves 262,556 codec cache bytes and two TCV2 scans of 14 total chunks and 131,312 payload bytes. No repairs were written back to the providers. The single complete restaging for the interrupted batch used a 314,347-logical-byte CAS including 86 chunk rows and 85 manifests. Restaging was not free just because 36 earlier effects remained Done.

Each catalog has 9,176 immutable duty bytes and a 148,795-byte CRP1 file. On expiry, before retirement both roots were still live in the inventory and flagged as expired. After root retirement the 151,552 occupied member bytes remained charged to retired versions. Retiring the seven members separately brought occupied bytes to zero. The original physical copy counter remained 131,278. These are logical ownership transitions, with no assertion of secure erasure.

## Development payment boundary

The provided [funding fixture](../cell_v10b_shard_accounts/fund.py) uses public development account 0 as sponsor and 1, 2, 4, 5, 6 and 7 for provider beneficiaries. Account 1 also owns each catalog. Account 3 mines the blocks. Each Task locks 1,231 test units for a payload over 4 KiB or 615 otherwise. Test units have no market value. A native reservation charges 419. Each matching tag-4 and tag-5 pair costs 343 per party, and each fee float transaction costs 299. The amount assigned to each term is 85,537. Actual gross credits total 171,074 and the seven-account fees total 193,466. Final sponsor balance is 9,678,758. A zero-remaining task row survives through its deadline in this profile, so height 130 still had 109 rows despite zero balance. Height 150 had no rows. The M12 reports preserve cumulative history at sequence 1,218.

The controller reports positive local resource outcomes after successful reads and retirement. The development payment commands do not independently establish that service history. No model-use grant, CPV4 proof, Hepta FinalUse, external oracle or real-world price is assumed.

## Recovery limits

The sufficient inputs here include the active Node store and M12 journal, both catalogs, immutable plan files, pinned CVA3 anchors and CRP1 commitments, physical provider directories with original descriptors, the application-side Task and receipt IDs, and a separately prepared owner roster and both TCV2 metadata files. An old service read genuinely seeds the new archive. The new catalog then supplies data to finish pending work after disposable caches are removed. The tested boundary is **between complete per-slot ACKs** with orderly process close. Recovery from a lost catalog, interrupted individual copy, rollback, lost owner pins or sudden power loss remains separate. No network endpoint is opened. These are fixed-height local reads under one operator, without a claim about distributed service latency or stability under sustained queue growth.

## Reproduce

All fixture dependencies are public siblings. Keep the directory layout of [the previous experiment](../cell_v10b_joint_handoff/README.md). From this directory use Python 3.11 or newer. Each text record is base64 of zlib-compressed JSON for one process. The independent checker reconstructs TCA3 version contracts, every catalog event commitment, both complete CRP1 byte strings, all CSP1 contracts, all 174 Task IDs and fees, all 150 balance transitions and every recorded load. It compares M12 state and historical transaction IDs against the recorded native observations. It does not re-execute consensus from raw blocks. No raw signed transactions, credentials or private databases are supplied.

```sh
python3 -B check_catalog.py
python3 -B check_catalog.py --candidate "$V"
```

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
nice -n 10 python3 -B catalog.py --candidate "$V" --deps "$deps" \
  --cargo "$W/libs.jsonl" --work "$W/driver" --temp "$W" --out "$W/out"
python3 -B check_catalog.py --candidate "$V" --deps "$deps" --work "$W/driver" \
  --records "$W/out"
```

The measured run reused the pinned offline Node libraries without `--cargo`. The driver uses one Node worker, nice 10, a requested 110% CPU quota and 2 GiB memory limit. The driver uses a fresh temporary directory per network. Initial pilot attempts required a tip type correction and an absolute path for the native plan file. The corrected rehearsal passed at height 20 before the full run. The optional `--smoke` flag stops after the first catalog, one complete cold replay and one TCV3 read. The checker accepts only the full run.
