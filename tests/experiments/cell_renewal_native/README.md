# Two paid Cell terms on the same development ledger

Eight fresh local ledgers paid for **two separately funded versions** each.
Every run completed a read at each height from 7 through 24, recorded eight
beneficiary credits and checked them again in a new process at height 52.
There was a real handoff condition at height 16. After admission of the new
version, the complete service set still refused a query while the expired
old duty was present. Explicit retirement and reclamation preceded the
successful query at that same height. This establishes the scheduled reads.
It leaves continuous wall-clock service during handoff unverified.

## Setup

The [single-term fixture](../cell_service_payment/README.md) at
[52b07aa6](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/52b07aa6729da9f8094e43799d4a767fb3207ec6)
provides the development transaction helpers, settings, version constructor,
loader checks and both Node backends. [renewal.py](renewal.py) pins that
generated caller, adds a second set of synthetic payloads with distinct
content and advances the model generation from 2 to 3. It links
[renew.rs](renew.rs) as an external client against an unmodified Node library.
Only local test accounts and temporary databases are involved.

Each case uses one Node, one durable M12 journal, one M09 retention store,
a sponsor, a provider and a separate block producer. Both versions use the
same provider. Each has three fresh member obligations and a whole-version
obligation at 324, 324, 324 and 400 test units. No existing task, payment or
beneficiary is reassigned. The second version has distinct member manifests,
funding tasks, operations, subjects, budgets and claims. Both use the same
absolute local budget deadline of 40 and native task deadline of 50.
The active service intervals are [7, 16) and [16, 25). The model bytes,
loader and environment are small synthetic examples with no measured quality.

## Order of events

1. The sponsor includes four signed task reservations at height 1. At height
   7 the driver confirms depth six and successor work twelve before retaining
   the first release. It removes the source cache and checks the retained
   version using an empty destination cache at every scheduled height.
2. Four more reservations enter at 10, during the first service term.
   At 15, after nine successful reads, the first four resource outcomes are
   recorded. The client drops and reopens all stores in the same process.
   It checks the active tip, three balances and full journal. All four second
   reservations still show depth five, work ten of twelve and no confirmation.
3. At 16 the first settlement transactions start entering blocks. The second
   reservations now confirm. The client admits the second release, checks the
   expired-root refusal, retires the original version and its three members,
   and checks service for the new version at height 16. Occupied slot bytes
   go from 24,576 to 12,288. The
   [complete-set rule](../../../trillionnium/crates/trnm-data-availability/src/cell/version_retention/inventory.rs)
   checks all unretired duties, so a successful new admission alone cannot
   advance the complete set.
4. Reads continue through 24. Each successful service check selects exactly
   one version with three referenced objects, copies to a fresh cache,
   verifies the version using both loader contexts and checks all 651 bytes.
   At 25 the second settlement starts, the second contract has expired and
   retirement takes occupied slots to zero. Historical copies remain charged.
5. For each version the signed transactions alternate receipt and acceptance.
   The client checks the entire group at the first complete confirmation,
   then records four previously executed payments and reobserves each one.
   The active branch continues to 52 so even the last charged transaction at
   width one has reached producer reward maturity. A new process reopens the
   stores, checks the catalog anchor and observes all eight historical
   payments against the current tip. Re-recording returns Done. The journal
   stays at sequence 48 and all three balances remain unchanged.

The [records](records/meta.json) contain all 52 tip identifiers and balance
triples per case. The scheduled query at each height covers every included
transaction from inclusion through six successors, inclusive. An empty set
skips the call. Across 416 blocks, 192 signed transactions, 248 scheduled
batches and 1,344 transaction observations were recorded. Auxiliary admission,
post-reopen and group checks are outside those query counts. The 144 reads
verified 93,744 payload bytes. The 64 payment rereads add zero new credits.

## Settlement and funding

For a width w the two groups were first recorded at heights
15 + 8/w + 6 and 24 + 8/w + 6. The two backends matched. Within each
backend all widths used the same ordered transaction IDs and the same
height-15 checkpoint. Width limits settlement submissions by this client.

| Width | First group | Second group | Largest provider deficit at a block end |
| ---: | ---: | ---: | ---: |
| 1 | 29 | 38 | 400 |
| 2 | 25 | 34 | 57 |
| 4 | 23 | 32 | 38 |
| 8 | 22 | 31 | 0 |

All accounts opened at 10,000,000. By height 10, both sets of reservations
had reduced the sponsor balance by 6,096. Every case ended with the same
balances.

| Role | Change | Final balance |
| --- | ---: | ---: |
| Sponsor | −8,840 | 9,991,160 |
| Provider | 0 | 10,000,000 |
| Producer | +40,840 | 10,040,840 |

The sponsor spends 2,744 principal, 3,352 reservation fees and 2,744
acceptance fees. Provider receipts cost 2,744 in total, exactly the principal.
The producer's measured balance increase matches 8,840 of fees plus 32,000
of matured development subsidy. The remaining 20 subsidies have yet to mature
at this tip. The [executor](../../../trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs)
and [development schedule](../../../config/pon/devnet-v1.json) supply the
maturity rule. Each term also charges 11,718 logical byte-blocks, including
the version responsibility. Logical charges do not establish another replica.

This run covers the overlapping reservation and settlement case of the
[capital analysis](../cell_renewal_capital/README.md). External costs remain
unmeasured. There is no producer transfer back to the sponsor, no low-balance
test, no automatic successor policy, no independent provider, and no funded
third period. Block-end deficits omit within-block liquidity needs. The next
engineering test would interrupt the same-height handoff at each durable
transition and recheck independent service before making any uptime claim.
These receipts give no consensus finality, activation, remote custody,
production throughput, demand estimate, actual learning or FinalUse evidence.

## Reproduction

From the repository root use Python 3.11 or newer and keep sibling experiments
and the pinned public build inputs. [verify.py](verify.py) checks
[inputs.json](inputs.json), all record hashes, inclusions, confirmation
tuples, payment anchors, all three account histories and journal charges.
The [tests](test_verify.py) also check individual field changes on in-memory
copies.

```sh
bash scripts/project-preflight.sh
d=tests/experiments/cell_renewal_native
python3 -B "$d"/verify.py | cmp - "$d"/summary.json
python3 -B "$d"/test_verify.py -v
```

For a new isolated local run use Linux, Rust 1.95.0, a native toolchain for
bundled SQLite and the locked offline Cargo cache. The launcher uses the
[existing staging helper](../cell_budget_recovery/build.py), a fresh target
and one build job. The retained run staged and built the same control
library once, then linked the final caller and captured all eight cases.
No active target was shared. All temporary databases and build files were
removed after capture and verification.

```sh
work=$(mktemp -d)
RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true python3 -B "$d"/renewal.py "$work"/records
python3 -B "$d"/verify.py "$work"/records | cmp - "$d"/summary.json
```

The staged file list covers Cargo.toml and Cargo.lock, the crates, config
and the public PoN vector directory, excluding target and Git metadata.
Its 1,832 sorted entries are SHA-256 digests and relative filenames.
The source and staging digests matched the isolated build. Library and
binary digests can change with build paths. An offline record check does
not independently reproduce a compiled program or inspect deleted stores.
