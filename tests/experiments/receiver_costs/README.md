# What occupies the ordered history receiver?

**Batch already pending confirmation reads from one local owner.** In all
32 matched comparisons, replacing eight calls at the same tip with one
native call reduced query wall time, query process CPU and total path
process CPU. Query CPU ratios ranged from 3.04 to 4.46 across the four
cohort medians. Total elapsed time improved in 22 of 32 comparisons.
Adding an execution worker gave less consistent CPU results. A separate
native diagnostic found substantial commit time on this host.

The earlier [history prefetch](../history_prefetch/README.md) experiment
found the receiver busy for over 98% of the serial path. It already used
**one confirmation batch per eligible height**. The measured consolidation
benefit below applies to a caller that fragments the same requests. It
cannot be multiplied into that earlier result. [Confirmation scheduling](../confirmation_native_schedule/README.md)
investigated waiting across heights. Here all observations are made at the
original eligible height. The [M06 cost study](../m06_paired/README.md)
compared execution variants alone. This experiment measures intact Node
calls through activation and successful confirmation.

## Native scope and controls

The source reference is [26da592a](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/26da592aa5b442ddf2a4526380cb6352d114fff0).
A temporary development source produces each of two known histories. Ten
blocks contain 64 or 256 transfers each and six empty successors follow.
All block IDs and encoded lengths match the corresponding prior history.
The caller has the serialized packet and query pairs ready. Its development
clock advances ten seconds per height. It never opens a network service.

[observer.rs](observer.rs) opens a fresh legacy recipient for each run.
It times decoding, original admission, observed activation, native queries
and explicit checks through transaction ID, originating block, tip,
depth six, successor credit 12, required credit 12 and positive
confirmation. Finality, execution authority and reorganization remain false.
Results are concatenated in request order and compared byte for byte
as serialized native observation rows against a separate source ledger's
answers at the same tip and clock. The last timed section records this
extra comparison and cleanup. Every destination closes and reopens, with
full active state, tip and generation compared against the original.
Each run confirms 640 or 2,560 distinct transfers.

Eight rounds per size use four arms, each occupying every order position
twice. One or two workers are supplied to the ordinary Node constructor.
For each height from 7 through 16 the owner already has a single set of
requests from one inclusion block. The caller either makes eight calls
of 8 or 32 pairs or one call of 64 or 256. Every native query checks the
entire history and membership again. No answer, clock verdict or SQL
result is cached. No tip or submission deadline changes. The eight parts
are a local partition of one job, with no external per-call rights or
accounting. The counts reported by each native call are checked separately.

## Results

Times are summed over one 16-block path, then compared within each round.
The ratio is the time for eight calls per eligible height divided by the
time for one. Medians of paired ratios and ratios of medians differ.
Wall times include waiting inside each stage. Linux process CPU includes
worker threads. Path time sums the first five intervals and excludes the
extra source-oracle serialization, setup, state reopen and bookkeeping
between packets. [summary.json](summary.json) also gives results including
the extra oracle interval. The process CPU improvement holds with it included.

| Batch | Workers | Query CPU ratio | Path CPU ratio | Path wall ratio | Wall wins |
|---:|---:|---:|---:|---:|---:|
|64|1|3.572|1.192|0.947|4/8|
|64|2|4.460|1.273|1.122|6/8|
|256|1|3.042|1.157|1.240|6/8|
|256|2|3.074|1.157|1.322|6/8|

The following are separate marginal medians in milliseconds for paths
using one call at every eligible height. Their sums need not equal the
median total. Admission includes the original proof and header checks,
state execution, readback and durability. Process CPU is not an estimate
of isolated device time.

| Batch | Workers | Admission wall | Activation wall | Query wall | Path wall | Path CPU |
|---:|---:|---:|---:|---:|---:|---:|
|64|1|318.47|300.18|11.50|636.55|136.78|
|64|2|281.20|218.06|10.24|526.58|140.11|
|256|1|434.29|284.40|20.64|761.43|250.77|
|256|2|324.30|263.55|20.77|632.24|258.67|

With one call, two workers shortened wall time in six of eight pairs for
each size. For 256 transfers the second worker decreased process CPU in
only one pair. The native [execution path](../../../trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs#L3218)
can prepare transactions in a bounded worker group but consumes results
in canonical order. Four rotating development senders repeatedly touch the
same accounts. These data support measuring worker counts under the actual
CPU quota and storage load. They do not support a universal worker setting.

## Why one call saves work

[Node.confirmations](../../../trillionnium/crates/trnm-pon-node/src/store.rs#L6912)
requires 1–256 distinct pairs under one owner epoch, checks each included
body and traverses active ancestry. At height $h$, with $q$ calls over
disjoint requests for a single body, the observed counts for this fixture are

- $q$ bodies and $qh$ ancestry checks
- $q$ committed header-link queries and $350qh$ header and trace bytes
  returned to Rust, excluding body bytes and storage page traffic.

Heights 7–16 sum to 115. The original requests therefore need 80 body
checks and 920 ancestry steps in the split arm versus 10 and 115 in
the combined arm. With $m$ distinct due pairs at one instant, at least
$\lceil m/256\rceil$ calls are needed under this API. One call attains
that count here. Every requested pair still undergoes membership and
observation checks.

[Read counters](../../../trillionnium/crates/trnm-pon-node/src/store.rs#L3876)
also record 30 header-link queries and 84,000 projection bytes for
admission, plus 16 and 47,600 for activation. Over all three intervals,
consolidation reduces observed header-link queries from 126 to 56 and
projection bytes from 453,600 to 171,850. These identities hold for
all 64 runs. They are specific to this short history. A longer traversal
may need more SQL statements.

The admissible implementation is a single owner gathering a ready ordered
list before the call. It must already be authorized to request every pair
as one result. Keep the 256 bound, uniqueness checks, exact observation
time, per-pair output order and native failure semantics. Independent
requests with distinct deadlines, partial success, cancellation,
authorization, resource budgets or billing cannot be collapsed using this
result. There is no claim of savings for an already combined workload.

## Native commit observations

A separate [diagnostic tail](diagnostic_tail.rs.in) runs the same receiver
and checks with one batch at every eligible height, three times per size,
worker count and backend. It snapshots [native history diagnostics](../../../trillionnium/crates/trnm-pon-node/src/store/native_authenticated/history_arithmetic.rs#L491)
outside the timed path. AuthenticatedV1 recorded **16 successful admission
persistence commits and 16 successful shared atomic commits** on each
direct-extension history. In these twelve runs the sum of those two
native call intervals accounted for **32.86% to 81.35%** of the path wall
time, with a median of **68.20%**. These are original Transaction::commit
intervals. The experiment cannot separate physical sync, OS scheduling and
other waiting inside the calls. It gives no per-statement disk benchmark.

The legacy observer only instruments reorganization commit sites. It
recorded no reorganization steps on these direct paths. Its ordinary
commit share is **unknown**, represented as null. The AuthenticatedV1
percentage cannot be transferred to the legacy matched runs. These
diagnostic cohorts ran separately and in fixed order. Their durations
are unsuitable for worker or backend rankings.

All nested stage measurements are already inside their parent intervals.
For a given diagnostic record with unchanged serial commit durations,
the two disjoint commit intervals alone lower-bound path time. With
fraction $f$, even removing all other cost would give a ratio at most
$1/f$ for that record. This conditional limit says nothing about another
host or another durability contract. The original
[admission commit](../../../trillionnium/crates/trnm-pon-node/src/store.rs#L5420)
and [activation path](../../../trillionnium/crates/trnm-pon-node/src/store.rs#L6099)
remain separate. Combining them would require a distinct proof for durable
admission, error recovery, intermediate visibility and restart. The next
measurement should add opt-in per-site commit counters to direct legacy
extensions and repeat matched runs under controlled storage contention
before considering any change to state transitions.

## Verification

The four trace files, in batch then part order, are consecutive lines of
the paired observer's standard output. Each trial gives round, workers,
calls per eligible height and results. Each height has six pairs of wall
and CPU nanoseconds for decode, admission, activation, query, checks and
oracle comparison. Then come three pairs of header-link queries and
projected bytes for admission, activation and query, followed by the
native ancestry and body counts. [diagnostics.jsonl](diagnostics.jsonl)
contains before and after snapshots of stage and commit call counts and
wall nanoseconds, the twelve timing totals, and confirmed count.

[reproduce.py](reproduce.py) verifies the public transfer fixture, original
process clock, caller digests, locked inputs and both receipts. The measured
runs linked the seven read-only libraries from the history experiment
and the exact clock library from the previous native scheduling experiment.
The diagnostic caller shares the Rust prefix up to the workload loop.
No project library, settings, production gate or SQL mode was changed.

Run from the repository root with Python 3.11 or newer.

~~~sh
bash scripts/project-preflight.sh
python3 -B tests/experiments/receiver_costs/test_costs.py
python3 -B tests/experiments/receiver_costs/verify.py
~~~

Optional Linux reruns with Rust 1.95.0 and cached locked dependencies
use a temporary target. Passing `--cached-deps` selects the original
prebuilt library digests. The optional `--out` accepts a new output file.

~~~sh
RUSTUP_TOOLCHAIN=1.95.0 python3 -B tests/experiments/receiver_costs/reproduce.py
RUSTUP_TOOLCHAIN=1.95.0 python3 -B tests/experiments/receiver_costs/reproduce.py --diagnostic
~~~

No network, real account or production throughput claim is involved.
