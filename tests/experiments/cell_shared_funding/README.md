# What a second funded Cell version can reuse

Changing only the 217-byte model file added one physical member and
217 initial-copy bytes. Changing only the 200-byte runtime added **three**
physical members and 651 initial-copy bytes. The unchanged model and
tokenizer payloads in that case had new manifest identities because the
loader context includes the environment closure. Independent retrieval
and custody accounting are needed to understand the cost of a release.

The fixture uses synthetic data and native local funding. No production
funds, external provider, network bandwidth or execution quality was tested.

## Design

The public source is `660e56ddb933c9a30740599d86ea932d07dc6f5e`.
Both development backends use the unchanged control libraries from the
[funded recovery experiment](../cell_budget_recovery/README.md). This
experiment needs no interruption hooks. The same unqualified SQLite
loader and development-build limitations apply. The attached controls
are matched to the previous uninterrupted first version.

Each of 16 separate trials has seven child processes. They prepare and
commit the initial version, submit the second version, retire the first
root at height 12, test object eligibility at height 16, retire the last
root and release its objects, and reopen the closed records. Each trial
uses one Node, one physical owner and one M12 journal across these restarts.
Task transactions extend a real local development tip. Each new member
uses a new funding task, claim, budget and operation. A shared member
preserves all of its original bindings. Each version has a different
root, even if all payloads stay the same.

The new model generation is 3, following generation 2. The mask toggles
file contents independently. Bit 0 changes the runtime, bit 1 the base
model and bit 2 the tokenizer. Each changed file retains its old length.
The first publisher is deleted before the second request. A temporary
publisher creates the candidate manifests. A fresh cache receives only
manifests missing from the first contract, checked by ID. The temporary
publisher is dropped and deleted before submission. The first physical
owner must therefore supply all reused members. The update is repeated
with an empty cache and requires the same receipt and stable counters.
Subsequent processes have neither publisher nor the update cache.

| Mask | Changed files | Changed payload bytes | New custody bytes | Additional tasks | Additional held units |
| ---: | --- | ---: | ---: | ---: | ---: |
| 0 | No changed files | 0 | 0 | 1 | 400 |
| 1 | Runtime | 200 | 651 | 4 | 1,000 |
| 2 | Model | 217 | 217 | 2 | 600 |
| 3 | Runtime and model | 417 | 651 | 4 | 1,000 |
| 4 | Tokenizer | 234 | 234 | 2 | 600 |
| 5 | Runtime and tokenizer | 434 | 651 | 4 | 1,000 |
| 6 | Model and tokenizer | 451 | 451 | 3 | 800 |
| 7 | All three | 651 | 651 | 4 | 1,000 |

The table applies separately to each backend. Both returned the same
second-version commitments, receipts, member IDs and replay classifications
for corresponding masks. Sixteen shared members returned Done and 32 new
members returned New in the 16 trials. A new old-byte manifest can be
served from a content cache on another path. This fixture deliberately
copies the entire new object into local custody and makes no inference
about actual network downloads.

## Accounting and protection

Let n be the number of new member IDs and x their total payload size.
The initial four claims hold 1,000 development units. The second version
adds one 400-unit root claim and n member claims of 200 units each. Each
new claim contributes four events. After the update the expected M12
sequence is 4 × (5 + n). The 651-byte version claim covers heights
[1,16) for the second version, just as each member does. The first root
covers [1,12). These are declared terms in the development fixture.
The height of admission is recorded separately.

| After both versions | Expected counter |
| --- | ---: |
| Occupied slot bytes | 4,096 × (3 + n) |
| Initial copy bytes | 651 + x |
| Logical storage bytes including both root claims | 1,953 + x |
| Reserved byte-blocks | 26,691 + 15x |
| Local monetary hold | 1,400 + 200n |

Across all trials the changed files totaled 5,208 bytes. The second
versions added 7,012 initial-copy bytes, 48 tasks and 12,800 held units.
No payment or refund occurred. Each trial read seven complete versions,
112 total, checking both loader contexts and every synthetic byte.
Repeated reads are consistency checks, not independent selections.

At height 12 the aggregate one-block service check is false until the
expired first root is explicitly retired. The second version then passes.
At height 16 the second version is expired and still referenced. Its bytes
remain readable. Every old-only member can be retired. All 16 attempts
across the series to retire a member still referenced by the second root
are refused by the native reachability rule. The second root and its three
members are retired in order in a new process. Recorded occupancy reaches
zero and stays there after reopening. Historical counts, holds and original
budget root remain. Zero occupied slots says nothing about the size of
the SQLite file or physical storage released to the operating system.

[replay.py](replay.py) checks the closed SQLite copies and independently
recomputes every event digest. [check.py](check.py) reconstructs all
accounting and status transitions from the retained summaries. Relevant
upstream code includes the [version service](../../../trillionnium/crates/trnm-pon-node/src/store/storage_service/version.rs),
the [physical owner](../../../trillionnium/crates/trnm-data-availability/src/cell/version_retention/owner.rs)
and its [service horizon](../../../trillionnium/crates/trnm-data-availability/src/cell/version_retention/inventory.rs).

## Reproduction

Use Python 3.11+ from this directory with the adjacent recovery code in
a matching checkout. To verify the stored evidence, run

```sh
python3 -B check.py
python3 -B test_shared.py
```

A fresh run with Rust 1.95.0 and a matching Cargo cache uses a new output
directory and an isolated development build.

```sh
python3 -B replay.py --offline --out replay
python3 -B check.py replay
```
