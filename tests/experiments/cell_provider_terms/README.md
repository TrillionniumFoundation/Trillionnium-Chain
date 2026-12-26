# Who can pay the next Cell receipt?

At the pooled zero-cost threshold of **324** per member, a version with three
member tasks and one whole-version task leaves exactly zero after receipt fees.
Only **one of the 15** possible assignments of those tasks to providers breaks
even for every provider. A single independent member provider loses 19 units.
At width eight the actual provider account ends the block unchanged, yet it
must be able to pay the first 343-unit receipt before receiving anything.

This is an offline analysis of public development records at
[52b07aa6](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/52b07aa6729da9f8094e43799d4a767fb3207ec6).
All amounts are integer test units. No signing, native replay, payment,
network activity, fee change or market-price assumption is involved.

## Evidence and scope

- The [payment observer](../cell_service_payment/observe.rs) used one beneficiary,
  a separately funded sponsor and an initial provider balance of 10,000,000.
  The [original verifier](../cell_service_payment/verify.py) checks 40 runs across
  two storage backends. The 36 complete runs contain 144 acceptances. All 144
  were read again after restart. Reopening adds zero payments. We checked 366
  post-service block-end snapshots and extracted each first confirmation.
- Four runs omitted the height 10 read. The client marked 16 claims Unknown,
  withheld every receipt and acceptance, and preserved the commitments.
  Each run charged 11,718 logical byte-blocks including the version obligation.
  Each held 1,000 or 1,600 units of principal. Neither a later refund nor an
  ultimate loss was observed. Provider receipt fees in this prefix are zero.
- The [funding verifier](../cell_funding_pipeline/account.py) checks a separate
  128-run service and repair experiment. It contains no beneficiary settlements.
  The [evaluation reference](../../../formal/pon-nakamoto-v1/service_work_settlement_v1.py)
  executes synthetic conditional allocations. Its results carry no native funds.
- Every split among multiple owners, lower opening balance, altered observation
  delay or stalled transaction schedule below is a mathematical comparison.
  Storage ownership, custody, signing, nonce validity and capacity under a split
  are unmeasured. The comparisons retain the same fee per task and global order.
  The version obligation is separate from the three member obligations. It
  provides no evidence of a second physical replica.

## Solvency per provider

Let provider j hold n member tasks and z whole-version tasks, with z either
zero or one. Let p be the common member denomination and C the provider's
unknown nonnegative integer cost in comparable units, excluding receipt fees.
Assume all four acceptances persist and each receipt is posted once. The sponsor
pays reservation and acceptance fees totaling 3,048 in addition to principal.
The provider's remaining margin is

    n(p − 343) + 57z − C.

A member provider requires p ≥ 343 + ceil((C − 57z)/n) when n > 0.
A version-only provider requires C ≤ 57 at any p. Take the maximum of the
member floors and enforce every version-only limit. No finite price suffices
for unbounded costs. [accounting.py](accounting.py) enumerates assignments up
to relabeling. The counts by number of owners are 1, 7, 6 and 1.

| Member units | All four together before C | One member before C | Assignments with all margins ≥ 0 before C | Pooled minimum at transaction order |
| ---: | ---: | ---: | ---: | ---: |
| 200 | −372 | −143 | 0/15 | 772 |
| 323 | −3 | −20 | 0/15 | 403 |
| 324 | 0 | −19 | 1/15 | 400 |
| 325 | 3 | −18 | 1/15 | 397 |
| 343 | 57 | 0 | 15/15 | 343 |
| 344 | 60 | 1 | 15/15 | 343 |
| 400 | 228 | 57 | 15/15 | 343 |

When settlement is uncertain, let a_i be expected retained credit divided
by task i's denomination v_i and b_i the probability of posting its one
receipt. A necessary nonnegative expected margin per provider is

    sum(v_i a_i) ≥ 343 sum(b_i) + E[C].

This follows by adding each account's cash flows. It requires no independent
outcomes. The fixture supplies no estimates for a_i, b_i or C. If the provider
must post every receipt, the pooled 324 case requires all credit to be
retained and C to vanish. If Unknown precedes posting, the fee for that receipt
has yet to be incurred. A withheld claim cannot finance another receipt.
Expected margin alone cannot establish timely funding or incentive compatibility.

## Fee liquidity and time

The [executor](../../../trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs)
debits the encoded fee in `apply_authenticated_application` before dispatch.
`apply_task_command` processes the receipt at tag 4 and the later sponsor
acceptance at tag 5. Only the latter credits the provider here. Both occupy
223 bytes with a 120-unit base fee, so each payer spends 343. The
[caller](../cell_service_payment/observe.rs) alternates R0 A0 R1 A1 R2 A2 R3 A3
starting at height 16, at width w transactions per height. The inclusion height
of zero-based transaction t is 16 + floor(t/w). In the records each transaction
first satisfies depth and successor work six heights later.

For every account take the largest nonnegative value of cumulative receipt
fees including the current fee minus credits available just before that fee.
This is the exact minimum opening float for a given calendar under the stated
credit policy. A smaller opening fails at that prefix. The maximum covers
every prefix by construction. Add C to the float if that cost is prepaid
from the same balance. With later expenses, include each debit at its own
time. Capital held in another provider's account cannot be pooled implicitly.

At p = 324 the first two numeric columns after width come from the records.
All remaining columns are calculated requirements to keep this schedule.

| Width | Last confirmation height | Max block-end deficit | Ordered | Prior block | Confirmed |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 29 | 400 | 400 | 400 | 1,372 |
| 2 | 25 | 57 | 400 | 400 | 1,372 |
| 4 | 23 | 38 | 400 | 724 | 1,372 |
| 8 | 22 | 0 | 400 | 1,372 | 1,372 |

- **Ordered** allows every earlier acceptance in signed order to fund the next
  receipt. **Prior block** uses only earlier blocks. Both allow unconfirmed funds.
- **Confirmed** waits for the individual first confirmation and d additional
  heights, then uses the credit starting in the next block. No receipt in a
  packed run comes after the first confirmed acceptance. The full fee float
  per provider is 343(n + z) for every width. Four separate providers each
  need 343 even with ordered reuse. These are accounting conditions. Admission
  of a low-balance account by a live node was never measured.
- The caller actually records historical payments as a group after observing
  all eight transactions. Individual confirmed reuse is a hypothetical client
  policy. Waiting for the whole group before any reuse always requires all fees.
  Confirmation here conveys no finality or execution permission.

## Allowing pauses under individual confirmed reuse

For a chosen opening, place each transaction at the earliest height with
capacity, respecting order. A receipt must also wait until the provider can
pay. An acceptance at h releases its credit at h + 7 + d. There is a short
proof of optimality. The ordinal of each receipt determines its cumulative
fees and the earliest prefix of prior acceptance credits sufficient to cover
them. Every feasible schedule respects the previous transaction's height,
one height after the transaction w slots earlier, and the required prefix's
release height. Greedy placement takes the maximum of these lower bounds.
Induction on the transaction index proves that no other schedule finishes
earlier. A missing prefix makes the opening infeasible. Without a deadline,
waiting can therefore reduce the minimum to the ordered prefix requirement.

For one provider at p = 324 the ordered 400 units suffice if enough time is
available. At d = 0 the last observation is at height 47 for width one and
43 for larger widths. The original observer bounds its loop at height 35.
Using 35 as a comparison horizon gives the following exact minimum openings.
Each entry shows **units / last observed height**. Delays are in heights.

| Additional delay d | Width 1 | Width 2 | Width 4 | Width 8 |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 724 / 33 | 724 / 30 | 724 / 29 | 724 / 29 |
| 1 | 724 / 35 | 724 / 32 | 724 / 31 | 724 / 31 |
| 3 | 1372 / 32 | 1048 / 35 | 724 / 35 | 724 / 35 |
| 6 | 1372 / 35 | 1372 / 31 | 1372 / 29 | 1372 / 28 |

The [generated fixture](../cell_service_payment/settle.py) sets a task deadline
of 50 and a local policy deadline of 40. Both native commands must enter
before 50. The [journal](../../../trillionnium/crates/trnm-service-settlement/src/native_budget.rs)
allows a later observation of historical payment. The model separates the
inclusion test from the observer limit of 35. Neither 35 nor 40 is a consensus
confirmation horizon. A delayed schedule assumes uninterrupted capacity,
timely sponsor participation and the same six-height confirmation lag even
beyond the observed range. No new chain or work progression was executed.
A later application decision, reorganization, extra expense, congestion or a
slower work threshold can invalidate the timing prediction. None of these
heights is an elapsed-time guarantee.

## How much of the funding experiment can fit the service term?

The repair study admits service at heights 7 through 14 in respectively
8, 38, 12, 10, 6, 4, 2 and 12 cases. Another 36 remain held. **Only 8/128**
are ready in time to start at height 7, all with no missing member.
The other 84 successful dispatches start later. Checks in the funding runs
cover horizons of at most six. No case demonstrates the payment fixture's
nine successive reads and payment end to end. Of 212 extra tasks, 108 were
assigned to repairs and 104 remained unused. No repair income is imputed.

The funding width q and settlement width w describe separate transactions
and experiments. For this sensitivity calculation let s denote prepaid spare
tasks, m missing members and L = 6 + d the lag from inclusion until the client
uses confirmation. Keep the same workload and exclusive service end 16.
If m ≤ s, readiness is ceil((4 + m)/q) + L. Otherwise it is
ceil(4/q) + L + ceil((m − s)/q) + L. The second wave begins strictly after
the first result is known. A successful two-block term needs readiness by
14. Coverage of heights 7 through 15 needs readiness by 7.

| Additional lag per wave | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ready by 14 | 92 | 80 | 78 | 74 | 68 | 58 | 46 | 8 | 0 |
| Ready by 7 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

Only d = 0 is matched to the funding observations. The remaining columns
are deterministic slot calculations. No case count estimates a probability.
Multiplying 92/128 by 36/40 would mix unrelated denominators.

## NoUpdate and Unknown

The [work specification](../../../docs/development/specs/pon/SERVICE_WORK_SETTLEMENT_V1.md)
distinguishes a completed evaluation from missing evidence. Re-running its
synthetic demo gives 7 base units and 0 bonus for both NoUpdate examples,
7 and 11 for MeasuredImprovement, and 0 and 0 with retained reservations
for Unknown. The invalid control also gives 0 and 0 without retention.
All have zero additional consensus credit and no external payment. The demo
units have no established conversion to storage receipts.

The native budget's `payment_observation_allowed` accepts NoGain only for
completed Task contribution or evaluation claims and serving Quota claims
with a recorded effect receipt. The [funding tests](../../../trillionnium/crates/trnm-pon-node/src/store/funding/tests.rs)
contain a separate controlled NoGain task example. The positive Storage
observations here use Positive. A local evaluation decision alone cannot
authorize payment or establish a training update.

## Reproduce from the checkout

Use Python 3.11 or newer with the standard library and all sibling inputs.
[terms.py](terms.py) checks pinned inputs, runs both original verifiers and
the conditional demo, then reconstructs [result.json](result.json). The
[tests](test_terms.py) exercise all 15 partitions and 7 denominations.
The independent batch check compares 3,360 schedules at the two opening
extremes over four widths and four lags. It considers all valid cuts of
the seven gaps, giving 1, 34, 108 and 128 groupings by width. Separate
checks scan all 1,373 pooled integer openings at 324 for each width and
lag, and reconstruct the two funding waves from individual slots.

```sh
bash scripts/project-preflight.sh
d=tests/experiments/cell_provider_terms
python3 -B "$d"/terms.py | cmp - "$d"/result.json
python3 -B "$d"/test_terms.py -v
```
