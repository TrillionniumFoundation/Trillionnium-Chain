# Paying or expiring a separate Repair Task after the same repaired version reopens

**Two new development histories reached height 132.** Both recovered the original 96-byte slot using a separately funded repair, read the same parent and child, retired the plan, closed 88 native budgets and settled 87 Storage Tasks. The sponsor in one history also accepted the Repair Task at height 116. The other history submitted neither a repair receipt transaction nor an acceptance. Native expiry returned its 400 units at 125.

The decisive distinction appears at 132. Both chains have **no Task rows left**, and both M12 ledgers show **85,937 committed units, zero open budgets and zero pending physical effects**. One ledger can still learn an executed 400-unit payment from retained block history. The other preserves the original reservation after an observed refund. Reading the current Task table or subtracting observed credits from historical commitments alone cannot establish an outstanding payment.

Public candidate `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`, local synthetic development accounts. The experiment uses the earlier [pre-copy pause](../cell_v10b_pre_copy/README.md). In each fresh history one process returns after recording the storage intent and before first publication. All subsequent operations use unmodified candidate libraries. No deployment, real payments or external endpoints are involved.

## Observations

| Per independent run | Repair accepted | Repair expires |
|---|---:|---:|
| Processes and normal exits | 22 | 22 |
| Cold checks of complete two-version lineage | 7 | 7 |
| Storage / Repair claims | 87 / 1 | 87 / 1 |
| Executed native Task settlements | 88 | 87 |
| Retired provider slots / catalog members / version roots | 78 / 7 / 2 | 78 / 7 / 2 |
| M12 sequence after closing at 100 | 528 | 528 |
| M12 sequence at first 132 restart | 615 | 615 |
| M12 sequence after observation and reopen | 616 | 615 |
| Original repair CPU ns | 25,562,482 | 21,815,163 |
| Historical monetary commitments | 85,937 | 85,937 |
| Observed gross debits and beneficiary credits, each | 85,937 | 85,537 |
| Refunded to sponsor | 0 | 400 |
| Remaining Task escrow | 0 | 0 |
| Total transaction fees | 98,436 | 97,750 |
| Final sponsor balance | 9,829,427 | 9,830,170 |

Each history regenerated the complete 13-process prefix in a new directory. The observer retained the chain, original catalog, original plan, six provider stores, M12 database, session identifiers and the first repair receipt. Every step ran in a new process with an empty scratch directory. Fixture seeds were removed after preparation. The two chains have identical active tips and account balances through height 115. Each also retained its own measured CPU charge, so local journals can differ without changing the blocks.

### Actual delivery and period limits

At 20 and 21 the original target was unavailable and ordinary pending reconciliation could not copy source bytes. At 22 a separate Task and Repair operation wrote 96 bytes, then the original pending effect completed with its unchanged receipt. The full CRP1 plan was checked and cold-read at 22 twice, at 23, 50 and 98, and at 99 twice. Each check read 78 slots, consumed 203,244 CRS1 input bytes, verified 13 chunk bindings, reconstructed 131,278 source bytes and reopened a fresh SQLite receiver read-only. The TCV3 lineage check covered two scans, 14 chunks and a 131,312-byte payload reservation. The reader retained public manifest and lineage metadata.

The scheduled interval is [20, 100). The first complete plan was observed at 22. At most 78 of the 80 scheduled heights could have had this exact 78-slot plan ready under the observed history. Only **five distinct heights** were positively sampled. A successful retirement or full payment cannot establish uninterrupted delivery. This limit concerns the complete-plan criterion. It says nothing about availability through a smaller decoding quorum or another source.

At 100 the unmodified retirement adapters processed the six-slot plan and TCA3 roots and members. As in the public [catalog control](../cell_v10b_catalog_handoff/README.md), the development driver recorded a Positive Storage outcome after retirement with the full contractual capacity and duration accounting. It is an explicit local service accounting choice. No independent uptime proof was supplied. For Repair the driver used the original successful native CPU counter, one validated 96-byte CRS1 input, one acknowledged 96-byte output and one attempt. These are logical per-attempt charges. They exclude replay CPU, disk traffic, staging and network overhead. The original cap was 5,000,000,000 ns, 96 bytes in each direction and one attempt. The new resource record was accepted once and replayed as `Done`.

### Chain, M12 and repeat observations

- **100** — The actual resource outcomes took sequence 352 to 440. Explicit closure of every budget advanced it to 528. Both the original and repair monetary sources still had their full balances.
- **101** — The provider and sponsor executed six ordinary receipt and acceptance pairs including the original 615-unit Task. A normal process stop left all six absent from M12. A fresh process recorded them, immediately rechecked them and repeated each record as `Done`. No payment was resubmitted.
- **102 through 115** — All 81 remaining Storage payments were executed and recorded. Total Storage gross and credits were each 85,537. Both histories reached sequence 615.
- **116** — The paid history executed the repair provider receipt and matching sponsor acceptance on the separate Task. No M12 record was made yet. The expiry history produced an ordinary empty block. Both journals retained the same amount of outstanding historical commitment to the repair at this point.
- **117 through 132** — The observer checked both funding rows every height. The accepted repair showed `settled` and zero. The control stayed `reserved` with 400 through 124 and became `expired` with zero at 125 alongside the exact sponsor credit. Both selected rows disappeared at 126. All 88 were absent at 132.
- **132** — With its retained Task identity, effect and accepted transaction ID, the paid history recorded the prior chain payment through the original M12 owner. Both its historical observation anchor and fresh readback anchor were 132. Execution was at 116. The original Storage payment's historical observation was 101 and its readback anchor was 132. Every payment was checked again. A final process rechecked the selected receipts and all 88 closures. The complete journal and balances stayed unchanged.

The [Task executor](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs#L1817-L1846) requires the provider and sponsor actions before the Task deadline. [M12 recording](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-service-settlement/src/native_budget.rs#L1227-L1304) observes ordinary executed payments. The [journal transition](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-service-settlement/src/native_budget.rs#L1711-L1749) permits observing history after deadline. The [native owner](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/funding/payment.rs) uses retained ancestry and transition replay with limits, including a 4,096-ancestor bound. The trial kept all local history and did not measure the boundary at longer depths.

### Accounting decision

For each stage the offline checker partitions the 400 test units into live escrow, executed but awaiting M12, M12-observed payment, confirmed return and insufficient evidence. An absent source without any matching evidence remains in the last category. The expired history has a 400-unit historical difference and zero spendable Task funds. The classification performs no clearing, releases no claim and grants no permission to resend. It cannot adjudicate an off-chain service dispute.

Each run pays 88 × 419 for funding, 4 × 299 for ordinary development transfers and 686 per settlement. For the paid repair, the provider receives 400 and pays 343 for the receipt, giving 57 net before storage and operating costs. The sponsor spends 743 more than the refund control, while total fees rise 686. All reported quantities are development units. No profit, market price, autonomous repair policy, production authorization, CPV4, FinalUse, WAN service or crash durability follows from this run.

## Verification

Keep the published sibling directories together, including `cell_v10b_pre_copy`, `cell_v10b_inflight_accounting`, `cell_v10b_catalog_handoff` and their earlier helpers. From this folder with Python 3.11+ run

```sh
python3 -B verify.py
```

The verifier first labels and checks the separate historical catalog control. For the new histories it reassembles unchanged prefix fields from the pinned public reference and verifies each complete new receipt digest. The remaining records contain the continuation observations. Each text archive is Base64-encoded zlib-compressed compact JSON. Metadata preserves process roles, elapsed microseconds, successful exits and SHA-256 identities. The checker reconciles every height's balances and supply, all payment observations, terminal rows, branch tips and authorized lifecycle transitions. The default review relies on recorded observations. Native reruns independently exercise the source.

For a fresh Linux run set `V` to the absolute pinned checkout. Use GNU patch, Rust 1.95.0 and locally cached locked dependencies. Allocate writable scratch space for two independent Cargo targets and ephemeral stores.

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
nice -n 10 python3 -B ../cell_v10b_pre_copy/prepare.py --candidate "$V" --work "$W/cut"
nice -n 10 python3 -B close.py --candidate "$V" --cut "$W/cut" --common "$W/common" \
  --deps "$W/target/debug/deps" --cargo "$W/libs.jsonl" \
  --work "$W/driver" --temp "$W" --out "$W/out"
python3 -B verify.py --candidate "$V" --cut "$W/cut" --common "$W/common" \
  --deps "$W/target/debug/deps" --cargo "$W/libs.jsonl" --work "$W/driver" --records "$W/out"
```

The recorded run reused the existing verified pre-copy binaries and locked ordinary libraries. It separately compiled the continuation driver with the same options in `close.py`, then used `--reuse` without `--cargo`. A temporary volume reported a quota error on the initial source write. The fresh build and both trials used a separate writable directory. No earlier artifact was removed. Execution requested nice +10, one native worker, a 110% CPU ceiling and 2 GiB memory ceiling. No measured timing is a throughput claim.
