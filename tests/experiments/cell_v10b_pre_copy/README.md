# When does an unfinished storage request resume?

Public candidate `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`, generation 7, 13 chunk bindings, six local provider stores. Four newly initialized, deterministic development histories exercised the same first Task, storage budget, operation, commitment, provider and 96-byte shard. The [earlier result](../cell_v10b_inflight_accounting/README.md) concerned a **verified physical target** awaiting its M12 completion. Here the process stops **before copying any payload** to this slot.

A reservation without an intent resumed once from the catalog. With an intent already recorded and the target still absent, **none of seven ordinary rechecks wrote the payload**. One separately funded native repair then made the exact target readable. The old Task completed via reconciliation and kept its original identity. Cancelling a reserved Task or waiting for its refund released monetary escrow independently of the M12 history. Neither action completed the physical target.

## Four observed histories

| Branch | Processes | Terminal height | Claims | M12 sequence | Storage pending | Sponsor balance |
|---|---:|---:|---:|---:|---:|---:|
| reserved | 6 | 20 | 87 | 348 | 0 | 9,860,430 |
| repair | 13 | 22 | 88 | 352 | 0 | 9,859,611 |
| lapse | 8 | 132 | 10 | 40 | 1 | 9,945,967 |
| cancel | 6 | 132 | 10 | 40 | 1 | 9,945,676 |

All four branches funded 87 Tasks at 20, with 85,537 test units in escrow. Nine catalog claims already had physical acknowledgements. Original fixture seeds were then removed. Each new process got empty scratch storage. Catalog members, plan, provider stores and descriptors, local funding chain, request identifiers and M12 journal remained available. Before each operational step the new process reopened them. The recorded start and prior end histories agree at all 29 boundaries. Working cache rebuilds from TCA3 used 314,347 logical bytes in 86 chunks and 85 manifests. Selected journal records cover the first storage and optional repair claims. Counts and sequence describe the whole journal.

1. **Reserve only.** The owner had reserved the provider extent and the full 615-unit storage amount with a 4,096-byte, 327,680-byte-block charge. M12 had no pending effect at sequence 38. Restaging from the catalog and submitting the identical request gave `New`, 96 initial-copy bytes and no repair bytes. A fresh process with no cache received `Done` at unchanged sequence 40.
2. **Intent recorded.** Three other runs stopped at sequence 39 with one pending effect. All three retried without staging. Repair and lapse each tried again with full staging, waited for an empty development block, then retried once without staging. These 3 + 2 + 2 checks all reported `NATIVE_CELL_OWNER: cell: chunk digest` with the journal unchanged. The independently inspected descriptor remained bound to an unavailable target. The observer knew copying had never started. A live operator who sees an unknown outcome cannot infer that fact from one failed read.
3. **Separately authorized repair.** At height 22 the sponsor created a distinct Task, nonce 92, for the configured repair owner. The 239-byte transaction reserved 400 units and cost 419 in fees, reducing the sponsor balance by 819. Native Repair reserved 5,000,000,000 ns, 96 download bytes, 96 upload bytes and one attempt. A new operation wrote 96 repair bytes and zero initial-copy bytes using the catalog source. Its empty-cache replay returned `Done`. The two observed CPU counters were 20,213,533 and 8,178,827 ns. The original storage effect was still pending at sequence 43. Its next ordinary empty-cache call returned `Pending` as the incoming replay classification, verified the actual slot and appended the original receipt once. A further call returned `Done` at sequence 44. The complete plan then added 77 slots. The 615 and 400 test units were **both still reserved** at the end, with zero observed debit or credit. No provider payment was submitted in this experiment.
4. **Refund controls.** In a separate history the actual sponsor cancelled the still-reserved first Task at height 21. The signed 191-byte transaction refunded 615, charged 291 and added 324 net to the sponsor. The other history used no cancellation. Its first Task still held 615 at height 124 and refunded them at 125. Both rows were absent from 126. Remaining Tasks followed their normal deadlines through 131. The checker reconstructs both branches' 111 successive heights from 22 through 132 and all sponsor changes. The final difference is exactly the cancellation fee. These observations use the development expiry capacity.

The last two refund histories both explicitly closed the first M12 budget at height 100 (`New`) and closed it again at 132 (`Done`). The closed budget still showed 615 historical units committed, 4,096 bytes charged and one pending intent. The original slot remained unreadable. In both histories the native retirement owner returned `BUDGET_COMPLETED_EFFECT_BINDING` at both heights. The experiment counted four such refusals. It did not measure a physical disk reclamation or interpret a historical charge as a live escrow balance.

## What an owner may do

| Durable state | Ordinary next action | Limit |
|---|---|---|
| Reservation before intent | Restore the validated source and reenter the same owner | Requires a valid original window, policy, claim and target binding |
| Pending, write possibly in progress | Wait for the original operation and reconcile the exact target | A single observation cannot distinguish delay from permanent absence |
| Pending, verified target | Repeat the original call with no new source | Previous [ACK experiment](../cell_v10b_inflight_accounting/README.md) and this repaired slot both completed |
| Pending, confirmed missing after orderly stop | If separately approved and within the window, reserve a distinct Repair Task, repair, then reconcile the original | Requires a trusted source, funded separate claim, repair authority, resources and time |
| Reserved sponsorship no longer wanted | Owner may cancel a reserved Task, or allow native expiry | Financial refund alone leaves the recorded physical intent pending |
| Closed with no completed effect | Keep the evidence for operator review | No tested automatic retirement or retroactive completion in these histories |

There is a precise limit on automatic retry in this storage entry point. The [native owner](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/storage_service/shard.rs#L140-L182) only calls `publish` for `New`. `Pending` and `Done` select [target-only reconciliation](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/src/cell/erasure/provider.rs#L362-L382), whose inputs exclude the source cache. With an unchanged missing target, no other writer and the same recorded intent, repeated successful entry into that branch cannot publish. This follows from the control flow even with full source restoration. The [separate repair entry point](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/storage_service/shard.rs#L196-L321) has its own attempt and resource reservation. The [retirement adapter](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/storage_service/shard.rs#L324-L355) requires a completed original effect.

The [M12 close transition](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-service-settlement/src/native_budget.rs#L1751-L1769) records unknown work at its full physical reservation and preserves the pending intent. The [Task owner cancellation](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs#L1808-L1816) and [deadline processing](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs#L2873-L2891) affect chain balances through separate logic. The experiment leaves any wider owner policy for adjudication and release unresolved.

## Full read criterion and scope

Both successful plans passed twice, once at completion and once after restarting with a fresh receiver and empty stage. Each cold read checked all 78 CRS1 slots, 203,244 input bytes, 13 reconstruction attempts, 131,278 source bytes, 334,522 reconstruction and 262,556 cache budget bytes. Reopening the receiver read-only showed eight chunks, seven manifests and 84,661 logical bytes. TCV3 lineage validation covered the same child and parent with two scans and a 14-chunk, 131,312-byte payload reservation. These are local API and accounting quantities. The retained reader also used the public fixture manifests and version, environment and lineage metadata.

Four of 33 process starts used a disposable candidate copy with [two explicit test-only early returns](pause.patch). Only the required pause was selected in each run. All resumes, ordinary transactions and reads used unchanged candidate libraries. The two cuts stop at defined API boundaries and permit normal unwinding and clean close. The trial does not cover abrupt power loss, concurrent owners, WAN service, automatic repair scheduling, production authorization, CPV4 or FinalUse. All assets and balances are public synthetic development fixtures. No source checkout, deployed software or real account was changed. A separate repair-branch pilot is excluded. Phase timings are unsuitable for performance comparisons.

## Review and repeat

Use Python 3.11+ and keep the published sibling experiments together, including `cell_v10b_inflight_accounting`, `cell_v10b_catalog_handoff` and their public helper directories. Run from this folder.

```sh
python3 -B verify.py
```

The checker labels the separate historical control before printing fresh results. It verifies driver digests, all archived phase records, cross-process states, exact identities, target accounting, journal changes, complete plans, receiver observations and branch-specific funding arithmetic. Each text record is compact sorted JSON compressed with zlib then Base64 encoded. Metadata contains exit status, elapsed microseconds and SHA-256 checksums. The default check relies on the recorded host observations. Optional local paths additionally check the actual linked libraries, binaries and source files.

For a new native run set `V` to an absolute path to the pinned, separate Linux checkout. Use local Rust 1.95.0, GNU patch, cached locked dependencies and space for two local targets. Use an empty work directory.

```sh
set -eu
W="$(mktemp -d)"
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=1
(
  cd "$V"
  bash scripts/project-preflight.sh --audit
  cd trillionnium
  nice -n 10 cargo build --locked --offline -j1 -p trnm-pon-node --lib \
    --target-dir "$W/target" --message-format=json-render-diagnostics > "$W/libs.jsonl"
)
nice -n 10 python3 -B prepare.py --candidate "$V" --work "$W/build"
nice -n 10 python3 -B observe.py --candidate "$V" --deps "$W/target/debug/deps" \
  --cargo "$W/libs.jsonl" --cut "$W/build" --work "$W/driver" --temp "$W" --out "$W/out"
nice -n 10 python3 -B cancel.py --candidate "$V" --deps "$W/target/debug/deps" \
  --cargo "$W/libs.jsonl" --work "$W/driver" --temp "$W" --out "$W/out"
python3 -B verify.py --candidate "$V" --deps "$W/target/debug/deps" \
  --cargo "$W/libs.jsonl" --cut "$W/build" --work "$W/driver" --records "$W/out"
```

The recorded local run reused existing ordinary locked libraries without `--cargo`. The isolated copy was built offline from 1,733 verified public files and the single two-hunk patch, with one Cargo job and no incremental build. The full run used `--reuse` after a separate pilot on a fresh directory. The cancellation supplement used the same ordinary libraries. The environment requested nice +10, a 110% CPU ceiling and a 2 GiB memory ceiling. Binaries and timings can differ between builds.
