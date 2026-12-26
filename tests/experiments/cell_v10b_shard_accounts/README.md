# Native Task accounting for 48 retained RS slots

**The same 48 retained objects committed 10,156,320 or 25,559,040 byte-blocks in M12, depending on the resource policy.** M09 allocated the same 319,488 arena bytes in both cases. Each development sponsor balance fell by 68,112 test units. Of those, 48,000 remained in Task escrow and 20,112 were actual initial transaction fees. Every beneficiary credit in the observed M12 journal stayed at zero.

This is a local functional observation at candidate `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. It uses the ordinary developmental growth backend and unmodified `Node::retain_native_cell_shard`. The test units have no market value. There is no provider revenue, future service, production pricing or free-service sustainability result.

## Which costs belong to which owner

The [economic design](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/docs/protocol/pon-nakamoto-v1/ECONOMICS.md) treats mining, release contributions and services separately. The [budget reference](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/docs/development/specs/pon/REWARD_BUDGETS_V1.md) is a non-activated five-lane reference. This experiment uses the actual six-lane [M12 journal](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-service-settlement/src/native_budget.rs) with only the Storage lane selected. The native task source is indivisible. Each claim names one original provider, separate funding operation and exact retention subject.

[The Node shard owner](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/storage_service/shard.rs) requires at least the physical CRS1 payload and its byte-block product. [M09](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/src/cell/retention.rs) separately rounds **each** physical obligation up to 4 KiB. These are different conserved quantities. An operator who budgets only the payload must still provide the aligned arena, descriptor files, databases, staging and I/O. The M12 report explicitly leaves physical capacity verification to its separate owner.

The [retention specification](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/docs/development/specs/pon/CELL_RETENTION_V1.md) requires separate evidence for a native payment. The [liability inventory](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/docs/development/INCENTIVE_LIABILITY_BOUNDARIES_20261112.md) also distinguishes ordinary Tasks from the opt-in funded-service profile. This study stops at physical acknowledgement and cold readback. There are no model allocation claims, mining credits attributed to storage, settlement, claims of independent custody, or release adoption.

## Inputs and direct native observation

[The previous control transfer](../cell_v10b_control_projection/README.md) moved the metadata for two generations and their coded storage. The new driver imports those TCV2 bytes, verifies the recorded control packets and regenerates the eight synthetic raw chunks. It checks the previous CRC1 and every physical CRS1 identity. The source material consists of seven child jobs plus one old-only job. Six fresh local stores receive one slot of each job. For an ordinary Task, the responsible owner and repair owner are now the public fixture's six development provider accounts. That change creates new store, descriptor, retention and effect identities. The 48 payload identities and lengths remain exactly the same.

There are three independent networks, created with different development namespaces. No journal or escrow is shared between alternatives. All use the same permanent-account-growth backend, 48 Tasks and the same six declared provider identities. The development signing helper comes from the candidate's public [shard-plan test](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/storage_service/version_shard_plan_tests.rs), adapted only to prepare ordinary signed transactions for a block batch through public APIs. No deployment material is used or stored.

1. A fresh Node starts with the development sponsor's 10,000,000 test units. The driver admits four Task reservations in each of the first twelve blocks, with deadlines 120 through 125 by slot. Eight additional maintenance blocks bring the actual funding anchor to height 20. The data record includes the sponsor balance before and after every block and the transaction sequence. It does not establish reorganization finality.
2. A new process checks the current owner, remaining face and deadline for every Task. It declares a common [20,100) storage window and an M12 deadline of 100. Each provider arena holds exactly thirteen pages and eight obligations. The driver stages one original job at a time under the candidate's cache limits. All 48 initial calls return `New`, physical ACK, matching operation and actual verified shard bytes. Each obligation charges its entire initial copy and zero repair bytes.
3. The controller deletes only its temporary source and staging directory. Another process opens the real node, journal and six providers with an empty source cache, reads their original descriptors and invokes the same owner again. Every call returns `Done`. All 48 identities, original byte debits, unspent escrow amounts, ledger rows and the 192-event journal root stay unchanged. The empty source cache stays empty. The trial ends at height 20.

| Trial | Storage claim bytes | Storage claim byte-blocks | Face per large / small slot | Total face | Lowest normalized face |
|---|---:|---:|---:|---:|---:|
| payload | 126,954 | 10,156,320 | 1,000 / 1,000 | 48,000 | 1,000 |
| arena | 319,488 | 25,559,040 | 1,000 / 1,000 | 48,000 | 1,000 |
| balanced | 319,488 | 25,559,040 | 1,231 / 615 | 48,000 | 1,230 |

All three runs ended with sponsor balance 9,931,888 and 48 unspent Task amounts of the declared faces. M12 records 48 distinct sources and 48 claims, no pending effects, no recorded native gross payment and no credit to a beneficiary. Each provider has exactly 8,000 units in designated escrow in all three cases. This preserves the per-provider total while changing how it is divided among obligations.

### Fee and capacity arithmetic

[The ledger profile](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/config/pon/ledger-v1.json) gives tag 2 a base fee of 180 and an 80-byte payload. The encoded transaction is 239 bytes. At one test unit per encoded byte the ordinary initial fee is 419. Per network the 48 transactions total 11,472 bytes and cost 20,112 units. Sponsor outlay at reservation equals that fee plus locked face, or 68,112 units. The fee is 29.53% of that initial debit. Future delivery, dispute, repair, cancellation, payment and refund actions are outside the observed cost.

The eight unique raw chunks total 82,040 bytes. Each of the five 16 KiB source chunks produces six 4,177-byte shards reserving 8,192 bytes each. Three smaller sources generate six shards each of 90, 88 or 96 bytes, each reserving 4,096. Thus 30 two-page slots and 18 one-page slots use 319,488 bytes, 2.517 times the coded payload and 3.894 times the unique raw data. This covers the preallocated payload arena only. The two per-job copy allowances for future repair confer no independent repair funding.

## A bounded integer allocation result

The explicit objective is to maximize the **minimum locked Task face per 8,192 reserved bytes over the same 80 blocks** under the observed 48,000-unit face cap. This normalizes for actual arena allocation. It does not choose a market price or predict payment. If the target floor is an integer *t*, each two-page Task requires at least *t* units and each one-page Task at least ceil(*t*/2). Independent indivisible integer reservations therefore require

```text
30 t + 18 ceil(t/2) ≤ 48,000
```

At 1,231 the required 48,018 exceeds the cap. At 1,230 it requires 47,970. Assigning the residual 30 units one each to the two-page Tasks gives the measured 1,231 / 615 schedule. Its floor is min(1,231, 2 × 615) = 1,230. The [checker](verify_costs.py) also enumerates every possible integer floor. The larger 23% floor reflects a choice of resource normalization. Equal per-slot operating costs, different I/O burdens, risk or unobserved service costs could justify a different objective. No observation here shows truthful reporting, long-run participation or incentive compatibility.

### Linking custody, availability and service without charging twice

The [earlier deletion-free omission sweep](../cell_v10b_retained_shards/README.md) retained six slots for each child job and *s* for the old-only job. The actual availability columns below come from that sweep. The fee column is a conditional projection of the same per-slot reservation rule. Only the last row has a new linked Node execution here.

| Old slots | Both readable with two omissions | CRS1 bytes | Active arena reservations B | Initial fees at one Task per slot |
|---:|---:|---:|---:|---:|
| 0 | 0/15 | 101,892 | 270,336 | 17,598 |
| 4 | 1/15 | 118,600 | 303,104 | 19,274 |
| 5 | 5/15 | 122,777 | 311,296 | 19,693 |
| 6 | 15/15 | 126,954 | 319,488 | 20,112 |

Relative to keeping only the current child, full two-omission coverage adds 25,062 coded bytes, 49,152 reserved bytes and six Task setup fees totaling 2,514 units. Each old slot costs one more obligation. The active reservations can differ from preallocated capacity. Co-located slots can disappear together and no monetary reservation changes that fact. Grouping several slots under a parent task would change the assumptions and requires its own binding and admission path.

The checker separately reconciles all five compressed-reuse control transfers. Each prior complete pair used 90,393 response bytes, 2,794 derived request bytes and 15,834 prepositioned bytes including control pins. That prior 109,021-byte delivery bill used the earlier synthetic placement identities. The new development identities can change compressibility. The funding run did not repeat the TCP trial or price those bytes. It only confirms identical original raw and coded payloads. Storage carries retained bytes and byte-blocks. Access traffic, source CPU, network availability, verification and the cost of waiting for receipts have no unit conversion in this study.

## Check and reproduce

Keep the adjacent control-projection, loopback and retention studies and their dependencies. For split directories use `CELL_CONTROL`, `CELL_LOOPBACK` and `CELL_EXPERIMENTS` as absolute paths to the control study, loopback study and retained-shards parent directory. Run from this directory with Python 3.11 or newer.

```sh
python3 -B verify_costs.py
python3 -B verify_costs.py --candidate "$V"
```

The second command checks the candidate's M09 tree, selected Node, M12 and fee owners and the configured fee terms. The first requires only the public studies and Python. Each trial in `records/*.txt` is a base64-encoded zlib-compressed JSON object containing all three processes. Each slot record contains job, slot, operation, store, shard ID, physical effect, payload, reservation, preallocated arena, initial copy, repair debit, claimed bytes, byte-blocks, remaining Task amount and replay state. The checker independently rebuilds Task IDs, CSP1 commitments and effects, compares the 48-slot matrix and verifies all 20 block debits and both M12 reports. No raw signed transactions or private keys are included.

For an independent run, set V to a fresh checkout of the pinned candidate. Use Linux, Rust 1.95.0, offline locked dependencies, an isolated Cargo target and an ordinary writable temporary filesystem.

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
nice -n 10 python3 -B fund.py --candidate "$V" --deps "$deps" \
  --cargo "$W/libs.jsonl" --work "$W/build" --out "$W/out"
python3 -B verify_costs.py --candidate "$V" --deps "$deps" --work "$W/build" \
  --records "$W/out"
```

The recorded observation used existing compatible offline Node libraries, without `--cargo`. The M09 rlib matches the Node dependency graph and differs from the standalone loopback build. The source pin is the same. The observer used opt-level 1, one worker, nice 10, a requested 110% CPU quota, a 2 GiB memory limit and isolated /tmp directories. An early rehearsal stopped after funding because the harness supplied a path without an explicit parent directory. The corrected harness gives each native owner its own named relative path. A one-job rehearsal and two-policy run preceded this final three-network observation. Only the final runs are included.
