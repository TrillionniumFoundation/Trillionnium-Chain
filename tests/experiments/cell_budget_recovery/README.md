# Recovering a funded Cell version across owner restarts

The ordinary version request recovered in 34 of 50 interrupted executions.
The other 16 needed separate repair work even when the original source
returned. In this experiment a development sponsor supplied 36 additional
funding tasks and 7,744 bytes. All 50 completed a final fresh-process read
after the publisher was removed. Each run uses a new disposable store.

The denominator is an enumeration of **program boundaries**, with two runs
per boundary, one per backend. It provides no estimate of the probability
of an interruption or of its cost in a deployment.

## Scope

The baseline is `660e56ddb933c9a30740599d86ea932d07dc6f5e`. The test
combines the Node service, M09 TCA3 version and TCR1 object owners, and
the M12 native budget event journal. It uses the development authenticated
and permanent account growth backends. There is one physical owner. A
contract naming two required replicas does not demonstrate a second replica.

[build.py](build.py) checks the lockfile and three selected upstream source
digests. It copies the crates, configuration and vectors to a temporary
checkout. It adds [checkpoint.rs](checkpoint.rs) only to the temporary
copy of the [version service](../../../trillionnium/crates/trnm-pon-node/src/store/storage_service/version.rs).
The ten insertions follow complete expressions. Loops produce 25 visits.
Each interruption requires the requested event prefix, exit 91 and empty
stdout. The child exits without unwinding. The measurement avoids edits to
owner data or the active chain.

A second library is built from unchanged sources. All linked library
identities recorded for these two builds agree except for the Node library.
The unchanged library handles setup, all retries, funding, repairs and the
final offline read. [driver.rs](driver.rs) uses selected development helper
functions extracted from the upstream tests with public accessor changes.
It creates real local task transactions and extends the selected development
tip to height four. Both uninterrupted versions of the call must produce
identical result objects for each backend. The records retain one copy of
each matching control. Scripts check that the request pins remain unchanged.

The retained build used Rust 1.95.0, a locked offline test-profile library
with Node at optimization level zero, overflow checks and debug assertions
enabled. The environment reported an unqualified SQLite loader boundary.
The library and driver are diagnostic builds. No production qualification,
timing, crash within a SQLite transaction, power-loss recovery, fork choice,
payment, distributed authorization or model benefit follows from these runs.

## Observed paths per backend

| Last observed visit | Persisted work | Next step | Separately sponsored bytes |
| --- | --- | --- | ---: |
| 1–10 | Preflight, four pairs of open and reserve calls, version reservation | Retry with source, outer New | 0 |
| 11–14 | One through four effect intents | Repair all three objects | 651 |
| 15–16 | First copy, with or without its receipt | Repair last two objects | 417 |
| 17–18 | Second copy, with or without its receipt | Repair last object | 217 |
| 19–24 | All copies, possibly still missing confirmations | Reconcile without publisher, outer Pending | 0 |
| 25 | Outer receipt completed | Reopen without publisher, outer Done | 0 |

For visits 11–18 the first retry has no source. It can finish recording
the original intents. Both that retry and a further retry with the original
source restored return the incomplete-target diagnosis. The latter leaves
all observed counters unchanged. This follows from the replay selections
in the version service. Only new member effects under a new outer effect
can call the original source-bearing acknowledgment. A pending member
requires reconciliation. A pending outer effect only reconciles the target.
A repeated original request cannot supply a missing copy at this point.

For each missing member the test sponsor verifies the source and submits a
distinct development task for 200 units and a one-attempt repair claim
bound to the original version and member. The native repair returns New,
then Done with the same receipt and counters on repeat. The original
version request completes with Pending. The sponsor is explicit test logic.
This fixture has unique member sizes and controlled missing data. A generic
digest error cannot by itself establish a cause or authorize a repair.

Every last read reopens the Node, budget owner and version owner and calls
the original request with an empty source. It requires Done and stable
counters, populates a new cache, checks both loader contexts and verifies
every byte. The 52 stored rows including controls have the same version
receipt. Uninterrupted and ordinary recovered journals agree within each
backend. Repair histories are retained separately.

## Accounting checks

[journal.py](journal.py) copies each closed process's SQLite files and any
WAL or rollback journal to scratch for two snapshots. It checks SQLite
integrity, recomputes every M12 event root from the sequence, length and
payload, compares metadata and reads the catalog and object obligations.
The retained observations contain summaries and digests. Fresh replay is
needed to check raw databases. [verify.py](verify.py) separately constructs
the required event order and counters for each observation.

For a completed case with m new repair tasks, the event count is
16 + 4m. Each task contributes an open, a reserve, an intent and a
completion. The monetary hold is 1,000 + 200m local development units.
Each case retains 651 distinct payload bytes, in three slots totaling
12,288 bytes. Member and version claims charge separate logical work,
giving 1,302 storage bytes and 651 × (15 + 11) = 16,926 byte-blocks.
This is separate from repair download reservations.

Across the 50 interruptions the observed initial and repair counters sum
to 24,806 + 7,744 = 32,550 bytes, exactly 50 × 651. The aggregate
hold was 57,200 units. Beneficiary credits and observed native gross
debits stayed zero. No new sponsor is guaranteed to exist, hold the
bytes or arrive before the repair deadline.

## Reproduce from this directory

Use Python 3.11 or later in a matching checkout. The offline checks read
the pinned source files and retained observations.

```sh
python3 -B verify.py
python3 -B test_budget.py
```

A full checkout, Rust 1.95.0, cached Cargo dependencies and sufficient
temporary storage are needed for a fresh series. Use a new output path.
The two isolated builds are sequential. Binary digests can depend on the
toolchain and build paths.

```sh
python3 -B run.py --offline --out replay
python3 -B verify.py replay
```
