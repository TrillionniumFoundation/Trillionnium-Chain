# Native confirmations across changing work

**Six successors are sometimes insufficient for confirmation.** On one of
three development histories, 12 of 64 transfers needed another one to six
blocks. Ten other transfers already met the work requirement at depth five.
The installed native policy required both checks in all cases. Neither check
grants finality or execution authority.

## What ran

Each [caller](observer.rs) builds 80 blocks using the unmodified default
development Node and public fixture, including one ordinary transfer at each
of heights 1 through 64. It checks the expected target, obtains required
work from the native implementation, admits and activates the packet, and
checks cumulative work. It closes and reopens the owner at heights 16, 32,
48, 64 and 80, checking the full active state before continuing. It asks
for every still pending transaction at every tip starting at the inclusion
height, stopping at the first affirmative answer. All returned identities,
work, depths, tip and clock values, ancestry and checked bodies, policy and
absence of reorganization, finality and execution authority are checked
inside the caller. See the [original store](../../../trillionnium/crates/trnm-pon-node/src/store.rs)
around lines 6970–7050 and [profile](../../../config/pon/devnet-v1.json).

The first four columns below give the history, **logical seconds per block**
in successive groups of 16, changes in observed credit per block in the form
height → units, and observations per owner. The last columns give counts
out of 64 distinct inclusions per history, plus elapsed logical time from
inclusion to first confirmation. Each clock ran on Legacy and AuthenticatedV1
separately. Their retained outputs, including every tip, matched byte for byte.

| Clock | Spacing | Credit from height | Observations | Enough work at depth 5 | Insufficient work at depth 6 | p95 / max seconds |
|---|---|---|---:|---:|---:|---:|
| even | 10 throughout | 1 → 2 | 448 | 0 | 0 | 60 / 60 |
| pulse | 5,20,5,20,10 | 1 → 2, 16 → 4, 32 → 2, 48 → 4, 64 → 2 | 490 | 10 | 12 | 130 / 130 |
| graded | 8,6,15,20,10 | 1 → 2, 32 → 4, 48 → 2 | 469 | 5 | 6 | 160 / 235 |

These are three selected, single-branch examples. The two owners exercise
storage parity. There are no independent network or participant samples.
The six processes made 480 blocks, 384 inclusions and 2,814 returned
transaction observations, including repeated queries. The p95 is rank 61
of 64. No physical timing or production throughput is inferred. Work is
the native required credit, not a measure of useful model improvement.

## Why chronological order can delay a result

For pulse, the transfer at height 31 needs 24 units. Its next 12 blocks
contribute two units each. The transfer at 32 needs only 12 units. It
confirms at 38, **five heights before** the older transfer at 43. The
earlier [scheduling study](../confirmation_schedule) sorts by release.
Using inclusion order as a substitute can therefore give the wrong order.

Let A(h) denote observed cumulative credit on a locally validated branch
and w(j) the credit of the inclusion block. The earliest possible affirmative
result for inclusion j is the first observed h such that

    h ≥ j + 6   and   A(h) ≥ A(j) + 6 w(j).

The second test excludes the credit of the inclusion block from the new
work. The threshold uses the inclusion's own unit. A client that already
knows each validated increment can compute possible release times online.
[The implementation](verify.py) waits for the depth condition and then
inserts the row into a min-heap ordered by absolute credit threshold.
At each tip it drains exactly the thresholds at most A(h). Every inserted
row already meets depth. Every waiting row outside the heap has insufficient
depth. The minimum key bounds all remaining keys, so every eligible row
is drained and no other row is. Induction gives the first possible height
without consulting future blocks. With n inclusions and H heights the cost
is O(H + n log(n+1)) time and O(n) stored rows. A one-pass heap, a
separate prefix search and direct finite enumeration are tested together
on 19,680 input and rule combinations. A truncated history leaves unresolved
items pending. All three modeled schedules below still require real Node
confirmation. A branch change invalidates the schedule and requires fresh
state.

## Conditional request counts

These are computed from the traces. The recorded native calls deliberately
queried every pending transaction from inclusion. In the following comparison
all requests at one tip fit one successful batch. A link is one ancestor
checked by the batch. One transfer per block makes each queried row a
distinct body within a batch.

| Clock | Poll from depth six, calls / rows / links | First possible, same units | In order, same units | Rows delayed by inclusion order |
|---|---:|---:|---:|---:|
| even | 64 / 64 / 2464 | 64 / 64 / 2464 | 64 / 64 / 2464 | 0 |
| pulse | 69 / 106 / 2829 | 61 / 64 / 2383 | 57 / 64 / 2193 | 6 |
| graded | 64 / 85 / 2464 | 61 / 64 / 2314 | 58 / 64 / 2146 | 5 |

For mandatory inclusion order, the earliest schedule is the prefix maximum
of the recorded release heights. Every earlier release must already have
been served, and all ready rows fit when the prefix advances. Peak rows
per batch reach seven under this constraint, versus two at first eligibility.
Order reduces some scan counts at the expense of delay. The table excludes
the cost of learning the validated prefix, service contention, timeouts and
network traffic. A real selection must check the complete path.

## Reproduce

From the project root with Python 3.11 or later, verify the retained input
digests, both backend observations, exact logical chronology, policy and
[summary](summary.json).

```sh
set -eo pipefail
d=tests/experiments/confirmation_work_windows
python3 -B "$d/test_work.py"
python3 -B "$d/verify.py" | cmp - "$d/summary.json"
```

For fresh runs, provide Linux, Rust 1.95.0, the installed offline Cargo
dependencies and a short temporary directory. [The runner](native.py)
imports the build function from the pinned previous study. It compiles
the observer as a separate program with assertions. The native crates
and their lock remain unchanged.

```sh
w=$(mktemp -d)
python3 -B "$d/native.py" --out "$w/runs"
python3 -B "$d/verify.py" --observations "$w/runs" | cmp - "$d/summary.json"
```

Each outer row is height, elapsed logical seconds, credit, cumulative credit,
tip and observations. Each observation records inclusion height, observed
additional credit, required additional credit and the native confirmation
bit. The retained [receipt](observations/receipts.json) binds original
stdout and the build inputs it lists. Repeating the native run is required
to repeat the in-process checks. Build paths and library hashes can differ.
