# Retention over the full declared interval, one renewal and ordinary Task settlement

**Identical physical service had two different financial outcomes.** On two fresh development networks the original 48 slots were read at every height of [20,100). One slot continued under a new obligation for [100,110). On one network the provider receipts and sponsor acceptances resulted in 49,231 test units of gross credit. On the other, all 49,231 returned to the sponsor at Task expiry. Both closed M12 journals still contain the same resource charges.

This study extends [the reservation-only observation](../cell_v10b_shard_accounts/README.md). It exercises the original public V10b APIs at `7f00287d4b0a1a6af9bc55d33b002afc1de5556c` using synthetic shards, development accounts and ordinary permanent-account-growth state. Every test network, account and database is local to the disposable fixture. Test units have no market value. No network endpoint is opened. A local service check, a Task payment, a provider retirement and authorization to use a model are separate events.

## What actually ran

Each network used five successive processes and a new temporary directory. The scripts kept the same source payloads and codeword identities as the prior observation. New physical contracts bind development accounts 1, 2, 4, 5, 6 and 7. Account 0 sponsors the Tasks. Development account 3 is the miner and is outside the seven-account balance comparison. The controller uses only the repository's public development transaction helpers.

| Height | Observed action |
|---|---|
| 1–12 | Four ordinary tag-2 Task reservations per block, 48 total. The sponsor locks 1,231 for each of 30 large slots and 615 for each of 18 small slots. Each provider has 8,000 of gross designated face. |
| 13 | Four tag-1 transfers of 4,096 each supply fee balances to the four initially absent provider accounts. Both networks perform this step. The transfers are separate from service credit. |
| 14–20 | Maintenance to the opening height. A fresh process invokes `retain_native_cell_shard` for all 48 original operations with exact 4 KiB-aligned storage reservations. Each returns a physical ACK. |
| 20–99 | After deleting the source and staging directory, the next process reads every active slot at each of the 80 observed heights and reconstructs all eight originals from those reads. The reconstruction uses the original content, binding and codeword checks. |
| 99 | An additional tag-2 Task is included for 1,231. The last original read of job 0, slot 0 also stages the exact shard for a new contract. |
| 100 | A new provider store at owner generation 8 acknowledges that one original shard for [100,110). The staging file is removed. The original owner retires all 48 old obligations. The local observer records positive resources only after the original service reads and retirement. |
| 100–109 | The replacement provides ten exact reads of the one renewed slot. |
| 110 | The owner retires the replacement and records its measured local resource outcome. Both arms now have the same resource journal shape and zero recorded payments. |
| 111–119 | In the paid arm each provider submits an ordinary tag-4 receipt for its exact effect subject, followed by the sponsor's tag-5 acceptance. The first eight blocks process six pairs each. The ninth processes the last pair. The lapse arm submits neither operation. |
| 120–125, 130 | On the lapse arm six refunds of 8,000 each and one refund of 1,231 appear in the actual sponsor balance at the configured deadlines. The paid arm has no additional refund. |
| 132 | The payment owner observes the recorded acceptance operations on the current branch. The controller closes the expired local budgets. A final clean process reopens the Node, M12 journal, six original stores and replacement. Both arms reobserve all retirements and the closed budgets. The paid arm also reobserves all 49 payments. |

The [actual retention owner](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/storage_service/shard.rs) rechecks the original effect and funding anchor at retirement. The [provider](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/src/cell/erasure/provider.rs) requires explicit retirement. There is no in-place change to a prior interval. The experiment issues a fresh Task, budget, claim, owner generation, operation and descriptor for the renewal. It needs another 8,192-byte arena during the handoff. Retirement does not demonstrate deletion of old payload bytes.

## Storage, time and authority

Each height of the first term produced 48 verified provider reads, 126,954 CRS1 input bytes, eight reconstructed chunks totaling 82,040 bytes, and 208,994 logical reconstruction bytes. The original service therefore made **3,840 slot reads and 640 reconstructions per chain**, with no original repair writes. The renewal supplied ten more 4,177-byte reads. It preserved one slot. It could not keep a four-of-six release readable on its own. No full release is claimed after height 99.

Original M12 storage charges are 319,488 retained bytes over 80 blocks, or 25,559,040 byte-blocks. The replacement adds 81,920 byte-blocks. The closed report therefore retains 25,640,960 byte-blocks in each arm. The maximum simultaneous reserved arena size across the handoff is 327,680 bytes. The per-height observations are successful application checks at distinct active heights under local maintenance. They do not establish continuous physical presence between samples, remote retrieval, independent operators or public elapsed-time service.

The controller reports `NativeResourceOutcomeV1::Positive` under its declared criterion of complete observed local reads and exact retirement. This is a local measurement boundary. The native Task commands do not independently prove the sampling history. The [M12 payment observer](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-service-settlement/src/native_budget.rs) separately checks actual payments and permits historical observation after the local budget deadline. Each actual paid transaction occurred before its **Task** deadline. The observation anchor of height 132 is later than the acceptance heights 111–119.

The receipt subject is the immutable storage effect. This experiment has no CPV4 grant, Hepta FinalUse invocation or chain selection of a model. It performs actual RS reconstruction under the [original custody interface](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/src/cell/erasure/custody.rs). It does not repeat the separate typed execution fixture, test an expired model authorization, or infer execution rights from storage payment. No external proof was supplied.

## Reconciled balances

The [development ledger](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/config/pon/ledger-v1.json) charges a base amount plus one unit per byte in this profile. A 239-byte reservation costs 419. A 199-byte transfer costs 299. A 223-byte receipt or acceptance costs 343. The service processes use committed account sequences. The independent verifier checks the actual sponsor and provider balances at each financial step.

| Item per chain, test units | Receipt and acceptance | Natural expiry |
|---|---:|---:|
| Total reserved across the two intervals | 49,231 | 49,231 |
| Reservation fees, 49 × 419 | 20,531 | 20,531 |
| Initial float transfers to four providers | 16,384 | 16,384 |
| Float transfer fees, 4 × 299 | 1,196 | 1,196 |
| Provider receipt fees | 16,807 | 0 |
| Sponsor acceptance fees | 16,807 | 0 |
| Total fees, excluding float and escrow | 55,341 | 21,727 |
| Gross observed service credit | 49,231 | 0 |
| Refund to sponsor | 0 | 49,231 |
| Sponsor final balance | 9,895,851 | 9,961,889 |
| Six providers' net change after initial float | +32,424 | 0 |

At height 110 the sponsor has 9,912,658 in either arm. Its ending balance is lower by 16,807 for paid acceptances or higher by 49,231 through refunds. Provider 0 in slot order gains 6,144 after its nine receipt fees. The other five each gain 5,256 after eight receipt fees. In both arms the seven tracked ending balances plus their transaction fees equal the original 30,000,000. This subset comparison excludes the miner's separate reward accounting. The credit after receipt fees excludes storage, CPU, capital, repair, availability, electricity, provisioning and communication costs. Profitability remains unknown.

M12 sequences are 192 at original placement, 245 after both terms and resource recording, then 343 for paid close or 294 for unpaid close. All 49 corresponding active Task rows are absent on reopen. Every local budget is closed, with zero pending effects. M12 still reports 49,231 committed units in each branch. That historical field cannot be read as an outstanding escrow balance or a second source of payment. The original [liability inventory](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/docs/development/INCENTIVE_LIABILITY_BOUNDARIES_20261112.md) distinguishes ordinary payer acceptance from an independently adjudicated service. Neither arm demonstrates unconditional payment for valuable work or incentive compatibility.

## Reproduction

Keep the sibling shard-accounts, control-projection, shard-loopback and retained-shards studies and their dependencies together. With split trees set `CELL_ACCOUNTS`, `CELL_CONTROL`, `CELL_LOOPBACK` and `CELL_EXPERIMENTS` to the absolute paths of the accounting, control and loopback directories and the parent of retained-shards respectively.

From this directory the first command verifies the supplied records with Python 3.11 or newer. The second additionally checks the matching candidate checkout at V and the generated Rust inputs.

```sh
python3 -B check_term.py
python3 -B check_term.py --candidate "$V"
```

[The verifier](check_term.py) independently reconstructs Task IDs, physical contracts and effects, all aligned amounts and fees, height samples, expiry movements, current-branch observations, closure and retirement reports. The application records transaction IDs and Node readback observations. It omits transaction signatures, credentials, account secrets and mutable databases. The offline checks do not replay all branch validation from raw blocks. Each file in `records/*.txt` is a base64-encoded zlib-compressed JSON object. The initial files contain funding and ACKs, the service files hold both terms, and the final files contain settlement or expiry and cold reopen. The term vector is height, verified slots, input bytes, reconstructed raw bytes, attempts, reserved input bytes, reconstruction bytes and active tip.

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
nice -n 10 python3 -B term.py --candidate "$V" --deps "$deps" \
  --cargo "$W/libs.jsonl" --work "$W/driver" --temp "$W" --out "$W/out"
python3 -B check_term.py --candidate "$V" --deps "$deps" --work "$W/driver" \
  --records "$W/out"
```

The measured run reused the pinned offline Node libraries without `--cargo`. The driver uses one Node worker, nice 10, a requested 110% CPU quota and 2 GiB memory limit. An initial include of the previous fixture retained its inner documentation comment and failed compilation. The corrected helper copies the code after that comment. A one-job rehearsal preceded the complete runs. The supplied data contain both final arms, with no selected successful subset.
