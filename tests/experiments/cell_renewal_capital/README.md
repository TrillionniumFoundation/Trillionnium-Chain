# Can the next nine service heights be funded?

A provider breaking even does not fund its successor. At the 324-unit pooled
threshold the sponsor spends **4,420** per complete term. The example
10,000,000-unit opening covers at most **2,262** complete terms without fresh
income. Waiting for one term's final confirmation before funding the next
leaves **13 to 20 uncovered heights**. Overlap requires advance capital.

The figures below are in development test units and logical block heights.
They are accounting bounds, with **no new native execution, payment or model
update**. This study changes no rule and has no network dependency.

## What was observed

[verify.py](verify.py) rechecks the entire [one-term experiment](../cell_provider_terms/README.md)
and the underlying [signed service records](../cell_service_payment/README.md)
from [52b07aa6](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/52b07aa6729da9f8094e43799d4a767fb3207ec6).
It matches both account balances in 366 post-service snapshots from 36
settled runs, including the first confirmation height of each acceptance.
Two development backends share 18 price/width combinations. The four
missing-read runs remain outside the renewal projection. They give no
observation of later payment, refund or successful renewal.

The [caller](../cell_service_payment/settle.py) uses a sponsor, a single
provider and a separate block producer. Only sponsor and provider balances
were captured. The producer component below follows the
[executor](../../../trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs).
`block_reward_updates` records fees plus subsidy for the producer.
`mandatory` matures rewards before ordinary transactions at the configured
height. The [development profile](../../../config/pon/devnet-v1.json)
sets a 20-block delay. We isolate the fee component throughout. No one
uses subsidy, unrelated income or an unsolicited refund to cover a gap.
There is no automatic transfer of those fees to the sponsor.

The [custody continuation rules](../../../docs/development/specs/pon/CELL_CUSTODY_CONTINUATION_V1.md)
require a separately funded successor. The
[work supply reference](../../../formal/pon-nakamoto-v1/service_work_settlement_v1.py)
also returns HOLD for the empty set tested here. It verifies neither fresh
work nor demand. A cash-feasible calendar alone does not create contracts.

## The renewal calendar

Assume a new authorized four-task set every nine heights. Term k starts
funding at 1 + 9k and serves heights 7 through 15 shifted by 9k. Its first
successor must therefore fund at height 10, **five heights before** the
last read of the first term. Keep the predecessor's task order, signed sizes,
separate accounts and six-successor confirmation lag. The eight alternating
receipts and acceptances start at 16 + 9k. Width w controls those transactions
only. The four new reservations use independent capacity. All deadlines,
identities and contracts would need fresh authorization for every term.

The first term is fully observed at H = 15 + 8/w + 6. If the next funding
can first enter at H + 1, its service begins at H + 7. The missing count
from height 16 is H − 9. Provider opening requirements below are at the
324-unit threshold over repeating terms. Credits are usable in the first
block after the individual confirmation or after the whole group's last
confirmation. Expenses are due at inclusion.

| Width | H | Missing heights if serial | Pooled opening with individual reuse | Pooled opening with group reuse |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 29 | 20 | 1,429 | 2,401 |
| 2 | 25 | 16 | 1,372 | 1,715 |
| 4 | 23 | 14 | 1,372 | 1,372 |
| 8 | 22 | 13 | 1,372 | 1,372 |

The width-one minimum with individual reuse exceeds the isolated fee total
by 57. Some receipts in the second term precede release of the final
400-unit credit of the first term. Only the one-term funded service was
measured. The model assumes work and slot availability continue and each
task can be funded even with a predecessor still open. The literal tests
check the small calendar's transaction counts and end-of-height pending
counts. They do not certify admission, owner handoff, ledger storage bounds,
custody overlap, resource backing or future confirmation work.

## Who supplies the next principal?

Write G = 3p + 400. Each reservation costs 419, and each receipt and
acceptance costs 343. Complete service produces 4,420 fees per term, of
which 3,048 are paid by the sponsor. Consider a separate **voluntary** return
of R per term from the producer to the sponsor. Assume the same producer
receives all service fees and eventually recovers its own transfer fee.
After maturity and before physical costs the three net changes are

| Account | Change per term |
| --- | ---: |
| Sponsor | R − G − 3,048 |
| Pooled provider | G − 1,372 |
| Producer, fee component only | 4,420 − R |

They sum to zero. For indefinite repetition each must be nonnegative,
forcing G = 1,372, p = 324 and R = 4,420 under this fixed-price policy.
Any uncompensated positive operating cost in the same units, or even one
unit of fee income leaving this three-party set each term, makes that
closure impossible. A different customer or additional source would need
to cover the shortfall. Real costs and willingness to return revenue are
unknown. This limiting construction supplies no economic motive to do so.

With **no** return the sponsor always spends G + 3,048. At p = 200 it
can cover 2,470 full terms and the provider loses 372 per term. At 343
it can cover 2,233 while the provider retains 57 before costs.
[result.json](result.json) includes 16-term projections for all 18
measured combinations. The term counts are cash ceilings. The original
development accounts were reset in separate runs.

## Fixed versus rotating duties

For a stationary assignment the integer sweep in [capital.py](capital.py)
finds just one allocation meeting every account's constraint with the
single producer return. One provider takes all four tasks at 324. Any price
above 324 already exceeds the sponsor's fee-only envelope. Any lower price
leaves the providers collectively short.

A distinct possibility is **four new contracts per term with rotating
duties**. Assume four providers take one task each, without cash transfers
between them. A member earns −19 after fees and the version duty earns +57.
For a four-term cycle, a provider taking the version duty z times earns
76(z − 1). All four break even exactly when each takes it once. This
argument requires a fixed price, four completed terms, zero unpriced costs
and a solvent sponsor. A provider leaving early can still lose funds.

[rotate.py](rotate.py) labels the four providers by their first roles.
There are 24³ = 13,824 subsequent tables. Exactly 6 × 6³ = 1,296 give
everyone one version duty. Only 24 give everyone each distinct member
and the version exactly once. The following ranges are the **sum of four
separate minimum opening balances** over those 24 tables. Accounts cannot
borrow from one another.

| Width | Individual confirmations | Group confirmation |
| ---: | ---: | ---: |
| 1 | 2,858 | 2,858 |
| 2 | 1,486–2,858 | 2,630–2,858 |
| 4 | 1,486 | 1,486 |
| 8 | 1,486 | 1,486 |

At width two, moving each provider to the preceding role index modulo four
each term gives individual-confirmation openings of 362, 381, 400 and 343.
The whole-version task is a separate obligation. Equal task counts provide
no guarantee of equal physical cost, placement independence or lawful
access to the previous owner's bytes. The experiment never changes the
beneficiary of an existing claim.

## Conditional fee return and shutdown

This second comparison uses the **single pooled provider** at 324 and
individual confirmation reuse. It adds one hypothetical ordinary producer
transfer for every b completed terms, of 4,420b units. The
[ledger](../../../config/pon/ledger-v1.json) gives 159 envelope plus
40 payload bytes and a 100-unit base fee, so the sender prepays 299.
The transfer enters d ≥ 0 heights after the first block following the
batch's last confirmation. The sponsor waits six successors, then uses
the credit in the next block. The producer can use mature rewards from
any term at the beginning of their maturity block. Only the fee component
is available. No party receives credit merely for announcing renewal.

For each fixed width and batch size the comparison minimizes the sum of
the three opening balances over integer delays. Each balance must be
present in its own account. Two horizons yield different answers. The
rolling stream always starts another term. The finite stream admits 24
terms and settles all remaining flows without a 25th reservation.

| Width | Best rolling delay | Rolling total, b = 1 | Best finite delay | 24-term total, b = 1 |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 0 | 20,045 | 0 | 21,721 |
| 2 | 4 | 19,302 | 4 | 20,978 |
| 4 | 6 | 19,645 | 4 | 20,635 |
| 8 | 7 | 19,645 | 4 | 19,949 |

**A failed first comparison exposed the difference.** For width one and
immediate returns the rolling calculation gave 3,337 for the producer,
while an explicit 24-term ledger required 5,013. The 1,676 difference is
one later set of four reservation fees. In the rolling stream these fees
can mature before the current producer transfer. At shutdown those
reservations do not exist. Sponsor and provider openings in that example
remain 15,279 and 1,429. A regression now checks both horizons separately.

Batching reduces transfer bytes while increasing capital. At width two
the best rolling totals for b = 1, 2, 4 and 8 are 19,302, 23,423, 31,964
and 49,644 respectively. Each batch uses 12b + 1 transactions and
2,740b + 199 encoded bytes. These are transaction-body counts only.
They measure neither network throughput nor elapsed time.

## Why the bounds are exact for these calendars

For one account list signed changes x at relative heights a in a batch
of period L = 9b. An incoming credit enters the list only at its allowed
use height. At a shared height all newly usable credit is available
before the current debits. At height h each event has occurred

    max(0, 1 + floor((h − a) / L))

times, capped at the number of batches for a finite stream. Sum the
changes times their counts. The largest negative excursion in magnitude
is the minimum opening. Any smaller opening fails at that prefix.
For the rolling stream, after the last initial offset every period adds
exactly the batch net. Negative net needs unbounded capital. With a
nonnegative net every later phase has an earlier representative at or
before the last offset whose balance is no larger.

For a finite stream the producer's worst deficit occurs at the last
return. At earlier returns there are weakly fewer unmatured fees from
the completed batches, while fees from future batches can only help.
At the last return the shortfall equals all unmatured service fees plus
299 times the number of returns in the last 20 heights including itself.
That count is the smaller of the number of batches and ceil(20/L).
Once d reaches 13 all service fees have matured because a return at d = 0
already follows the last acceptance by seven heights. The remaining fee
float cannot shrink by delaying every return equally. In rolling mode
the comparable absolute lower bound is zero, reached for every tested
width and batch size. Delaying the return cannot improve sponsor float
and leaves provider float unchanged. The search stops once the producer
reaches its lower bound. Thus no later delay can improve the result.

## Recheck offline

From the checkout root with Python 3.11 or later and the sibling
experiments in place, run

```sh
bash scripts/project-preflight.sh
d=tests/experiments/cell_renewal_capital
python3 -B "$d"/verify.py | cmp - "$d"/result.json
python3 -B "$d"/test_capital.py -v
```

[test_capital.py](test_capital.py) builds an independent block-by-block
cash book. It compares 800 combinations of width, batch size, delay and
horizon, plus 240 shorter shutdown checks. It also checks every balanced
four-role table under both reuse policies and all four widths. No source
of continuing demand, paid successor, custody transfer, external revenue
or production-level viability is established.
