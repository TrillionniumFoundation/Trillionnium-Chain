# Funding complete Cell repairs before the last dispatch height

A local sponsor can put several independently funded repair tasks in the
same development block. Matching the number of missing members to the
remaining funding slots increased complete service from **12/24 to 18/24**
in the serial and all-at-once comparisons. Checking the remaining height
before submitting transactions kept service identical for a given batch
width and eliminated late dispatches in this fixture.

This measures service per fixed set of scenarios. It does not estimate
transactions per second, network latency, or expected production demand.

## Contract and exact bound

A three-member release is interrupted after all four effect intents and
zero, one or two original member receipts. The sponsor starts at height
h after ordinary development blocks. It needs one new task for each
of m missing members. The next block can take at most q such tasks.
Height D = 11 is the last valid repair dispatch height. In this fixture
dispatch and completion take place at the funding height. All missing
bytes are available from the original publisher. No pre-funded tasks,
other writers, delayed deliveries or reorganization are included.

There are max(0, D − h) remaining blocks. They can accommodate at most
q × max(0, D − h) tasks. With positive m and q, a complete repair under
these assumptions is feasible exactly when

```text
h + ceil(m / q) <= D
```

Necessity follows by counting slots. For sufficiency, pack the next
blocks in order with q distinct tasks each until the last partial or
full block. Assign task i, starting with i = 0, to block
h + 1 + floor(i / q). Each repair has a separate operation, budget and
member binding. Under the stated availability assumptions every dispatch
finishes by D. This is a property of the chosen scheduling model. A
deployment can use the count to rule out an infeasible schedule under
the same restrictions, but a positive count alone cannot guarantee
funding, dispatch, delivery or finality.

For m = 0 a pending version with all objects present can be reconciled
without any new dispatch. The current service horizon must be checked
separately. The fixture retains a version on [1,12) and its member objects
on [1,16). A receipt after the last service height is historical evidence.

## Execution and controls

The pinned public base is `660e56ddb933c9a30740599d86ea932d07dc6f5e`.
The test reuses the [budget recovery fixture](../cell_budget_recovery/README.md).
The unchanged control prepares four funding tasks, the instrumented
process exits at visit 14, 16, 18 or 19, and a new driver links the
unchanged libraries. The retained runs reused the exact control and
instrumented binaries from the preceding experiment. See [source.py](source.py)
for the development transaction and contract extraction. The observation
points, loader limits, CPU limits, repair policy, development sponsor and
unqualified SQLite loader boundary are inherited from that fixture.

[schedule.rs](schedule.rs) advances the real local tip using maintenance
blocks. It finds each missing member by reconciling the controlled targets.
When needed, it verifies the publisher's bytes and uses consecutive
transaction sequence numbers for a single sender. The driver checks
the committed sender sequence after each block. It uses separate native
repairs, repeats each successful one to check stable charges, then
reconciles the original version. A refused repair must leave observed
budget and target state unchanged, even though its task has already
been included. The native preflight checks the half-open interval ending
at D + 1. See the [Node service](../../../trillionnium/crates/trnm-pon-node/src/store/storage_service/version.rs)
and [M12 event rule](../../../trillionnium/crates/trnm-service-settlement/src/native_budget.rs).

For each backend and each m in 1, 2, 3, the experiment tries every q
from 1 to m at h = 8, 9, 10, 11. Each of these 48 scenarios has two
independently initialized arms. The direct sponsor sends until complete
or until the first refused dispatch. The guarded sponsor stops before
funding if the current width cannot finish. These are experiments with
external sponsors. Neither policy changes the consensus protocol.

Four additional cases have all copies present at visit 19. Their publisher
is removed before the first reconciliation at height 11 or 12. In every
case the last check runs in a fresh process without the publisher.
Successful reconciliation requires a full 651-byte checked read.
The one-block service test separately calls the native
[service set](../../../trillionnium/crates/trnm-data-availability/src/cell/version_retention/inventory.rs)
at the observed height. All original and repair budget records remain
subject to the same native accounting rules. There is no payment.

## Results

| Across 48 matched cases per arm | Direct | Guarded |
| --- | ---: | ---: |
| Complete versions with current service | 28 | 28 |
| Held before sending | 0 | 20 |
| Native dispatch refusals | 20 | 0 |
| Blocks carrying new repair tasks | 70 | 40 |
| Funding transactions | 102 | 62 |
| Encoded funding transaction bytes | 24,378 | 14,818 |
| Completed individual repairs | 74 | 62 |
| Bytes repaired on still incomplete versions | 2,604 | 0 |

The 40 fewer funding transactions include 28 tasks dispatched too late
or left unused in those batches, and 12 tasks whose repairs completed
on versions that stayed incomplete. The 28 successful pairs agree on all
recorded fields except the policy name. The guarded arm still has 20
unresolved demands with original reservations. It has not reclaimed
those reservations or served those consumers. A held case is observed
at the starting height. The direct arm continues advancing to its last
attempt, so the expiration counts are not measured at a common time.

| Width comparison on the same 24 starting states | Service | Funding blocks | Transaction bytes |
| --- | ---: | ---: | ---: |
| Direct, one task per block | 12 | 40 | 9,560 |
| Direct, all missing tasks together | 18 | 24 | 11,472 |
| Guarded, one task per block | 12 | 20 | 4,780 |
| Guarded, all missing tasks together | 18 | 18 | 8,604 |

When m = 1 the comparison reuses the same observation. These subsets
overlap. The higher completion count costs more encoded transaction
bytes in both comparisons. Blocks exclude progress before sponsorship.
Transaction bytes exclude block headers, proof work and network framing.

All four already-copied controls reconciled and reopened with full reads.
Only the two at height 11 qualified for another block of service. Both at
height 12 reported expired, unretired duties. Across the complete design
there were 60 successful offline reads and 58 current service results.

## Reproduction

Use Python 3.11+ and a matching checkout with the adjacent recovery
experiment. The verifier reconstructs block allocations, interrupted
prefixes, subsequent budget events, copy and repair counters, and service
status from the retained observations. All 100 cases must be present.

```sh
python3 -B check.py
python3 -B test_window.py
```

A new run also requires Rust 1.95.0 and a matching local Cargo cache.
These commands build an isolated pair of libraries and three drivers.
Use a fresh output directory.

```sh
python3 -B replay.py --offline --out replay
python3 -B check.py replay
```
