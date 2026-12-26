# Storage service, actual development credits and transaction fees

The four example obligations pay **1,000** test units at the original denominations.
The provider pays **1,372** units to submit the four signed receipts. Its measured
account balance therefore falls by **372**. Reopening the journal and checking the
four historical payments again leaves that balance unchanged. The experiment
uses test units with no market value, local deterministic development identities
and fresh isolated databases. It sends nothing to another machine.

## What was exercised

The [funding experiment](../cell_funding_pipeline/README.md) ended with service
checks. This separate probe follows the four undamaged tasks through delivery,
resource accounting, actual development ledger transfers, confirmation and
a new process. The new economic terms are fixed before funding. It imports the
public fixture from that experiment, pins the signed transaction helper in the
[native funding tests](../../../trillionnium/crates/trnm-pon-node/src/store/funding/tests.rs)
and links the unmodified Node library. No production code, fees or eligibility
rules change. The [generated caller](settle.py) and [observation logic](observe.rs)
are external clients.

Each scenario starts from an empty directory. The first process funds three
physical member tasks and a separate whole-version obligation to the same
provider at height 1. It observes all four transactions on every tip through
height 7. Each needs six successors and twelve units of additional work in this
fixture. The owner has no earlier service duty. All four obligations cover
heights 7 through 15, with exclusive end 16. The second process independently
rechecks funding, retains the version and checks the whole one-block service
interval at each scheduled height. Each positive observation also copies to a
fresh cache, checks the manifest and compares all 651 bytes. A positive outcome
here means nine successful discrete reads of the agreed example under the
driver's declared rule. The physical files total 651 bytes. The logical charges
include the same bytes again for the whole-version responsibility, so the
recorded 11,718 logical byte-blocks cannot be counted as two physical replicas.

The four control runs deliberately skip the height 10 observation. The driver
records Unknown, keeps the full resource commitment and issues no receipt or
acceptance. Funds remain committed at the observation horizon. Neither expiry
nor a refund was exercised. This is a caller policy. Local successful reads
cannot establish independent remote custody, continuous service between
samples, full retention by a second provider or a chain-enforced audit of it.

For each complete run the first post-service block is height 16. A provider
receipt (tag 4) and sponsor acceptance (tag 5) alternate, in the original
claim order. The subject in each pair is the retained claim subject. The caller
checks that recording the future operations before inclusion returns an error
and leaves the journal unchanged. It then includes the actual signed transaction
bytes, with a scheduling width of 1, 2, 4 or 8 transactions per block. It checks
every included item at each tip until the last one confirms. Width controls the
caller's submissions. It does not change the block limit. Confirmation supplies
neither deterministic finality nor execution authority.

The existing owner observes each acceptance by source, operation, subject,
beneficiary and amount. Only then does the journal record it. Recording an
already executed payment moves no funds. A third process reopens the stores,
checks all native payments against the current branch and verifies that
recording each one again returns Done and the complete report remains equal.
No competing branch or post-payment loss of custody is introduced.

## A price floor under the stated assumptions

The [ledger](../../../config/pon/ledger-v1.json) and
[development configuration](../../../config/pon/devnet-v1.json) charge one unit
per encoded byte plus the tag-specific base fee. A reservation costs 239 + 180
and a receipt or acceptance costs 223 + 120. The sponsor pays 3,048 units in
fees for four reservations and four acceptances, in addition to the principal.
The provider pays 1,372. Tag sizes and balances are checked along the full
settlement path. The balances belong to accounts zero and one. The block
producer is a different development account.

Let p be a common price per member, v the whole-version price, r the fee per
receipt and C a nonnegative cost for performing all four duties in the same
units. A single provider covering all duties has net 3p + v − 4r − C. At
v = 400 and r = 343, a nonnegative net requires p ≥ ceil((972 + C) / 3).
With C = 0 the exact integer threshold is 324. A provider responsible for one
member alone needs p ≥ 343 before any service expense. At 324 each member
contributes −19 and the outer obligation contributes +57. Independent providers
cannot rely on that cross-subsidy. A one-unit denomination change in all three
members changes the combined net by exactly three units.

| Member price | Net after receipt fees | Net on one member only |
| ---: | ---: | ---: |
| 200 | −372 | −143 |
| 323 | −3 | −20 |
| 324 | 0 | −19 |
| 325 | 3 | −18 |
| 343 | 57 | 0 |
| 344 | 60 | 1 |
| 400 | 228 | 57 |

For unpriced service costs this is only a necessary floor. If the provider
bears C before seeing acceptance and always posts all four receipts, and the
expected fraction of gross payments retained is a, expected net is
a(3p + v) − 4r − C. This identity uses linearity of expectation. It needs no
independence between payment events. At a = 0 no finite principal covers
positive costs. This probe supplies no estimate of a or C. It does not justify
a protocol price, a profitable strategy or incentive compatibility.

## Counts and timing

Both authenticated and permanent account growth backends ran twenty fresh
scenarios each. At each of seven denominations both tested widths 1 and 8.
Prices 200 and 324 additionally tested widths 2 and 4. Each backend had two
gap controls at prices 200 and 400. These fixed comparisons have no sampling
interpretation. All 36 positive scenarios had four confirmed acceptances and
four successful readbacks. All four controls withheld settlement. There were
356 complete discrete service reads, 1,120 funding transaction observations in
the first process and 2,472 post-service transaction observations during the
settlement loop. The funding counts exclude the additional process-entry checks.

| Width | First height with all eight confirmed | Logical blocks after height 15 |
| ---: | ---: | ---: |
| 1 | 29 | 14 |
| 2 | 25 | 10 |
| 4 | 23 | 8 |
| 8 | 22 | 7 |

The fixed intervals, no competing traffic and constant required work yield
15 + ceil(8 / width) + 6. This measures neither queuing on a shared chain nor
elapsed service time. The driver intentionally waits for the entire group
before recording. It observes individual native payments on the same selected
branch. Recording later cannot supply groups with atomic settlement.

## Reproduction

From the repository root with Python 3.11 or newer, check the exact retained
[records](records/meta.json), independent fee arithmetic, observations and
[summary](summary.json). Keep assertions enabled.

```sh
bash scripts/project-preflight.sh
d=tests/experiments/cell_service_payment
python3 -B "$d"/verify.py
python3 -B "$d"/test_verify.py
```

To run new local development ledgers, use a Linux host with Rust 1.95.0 and
the locked offline Cargo dependencies. Choose an unused output directory.

```sh
work=$(mktemp -d)
python3 -B "$d"/settle.py "$work"/records
python3 -B "$d"/verify.py "$work"/records | cmp - "$d"/summary.json
```

The original observer reused a clean isolated library built with the same
stage, library and link helpers. Metadata records the generated source,
library and binary digests. Rebuilds can vary by path and toolchain. The
offline checks verify the recorded data and projected source inputs, without
recreating the original temporary databases or proving executable provenance.
