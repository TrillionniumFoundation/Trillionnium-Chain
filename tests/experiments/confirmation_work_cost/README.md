# What does learning the next eligible height cost?

**Reuse locally validated increments when they are already available.**
On the two development histories with changing work this reduced the CPU
time spent scheduling, reading and checking confirmation results in 32 of
32 paired comparisons, with identical first confirmation heights. Repeating
the full local stats query at every relevant height cost more than polling
in all 48 comparisons, including the constant-work control.

## Paired measurements

Each entry below is a median of 16 within-process percentage ratios to
polling after depth six. The counts compare each client individually
with the same polling
control. The table reports the number with lower CPU for each mode.
The [complete results](summary.json) separate Legacy and AuthenticatedV1,
each with eight processes per clock, and include elapsed time and absolute
differences. Smaller percentages mean less time.

| Logical clock | Client | CPU % | Wall % | Lower CPU | Latest extra wait in heights |
|---|---|---:|---:|---:|---:|
| even | Heap | 100.9 | 100.0 | 5/16 | 0 |
| even | FIFO | 101.1 | 101.1 | 4/16 | 0 |
| even | Stats then heap | 201.9 | 202.0 | 0/16 | 0 |
| pulse | Heap | 82.6 | 82.4 | 16/16 | 0 |
| pulse | FIFO | 76.4 | 76.1 | 16/16 | 5 |
| pulse | Stats then heap | 179.7 | 179.3 | 0/16 | 0 |
| graded | Heap | 93.4 | 93.4 | 16/16 | 0 |
| graded | FIFO | 86.2 | 86.2 | 16/16 | 5 |
| graded | Stats then heap | 195.4 | 195.3 | 0/16 | 0 |

The [previous traces](../confirmation_work_windows/README.md) give the
full eligibility formula and predicted link counts. Here the four clients
actually call the original Node. All 48 runs reproduce the 80 exact tip
identities of their clock. Every earlier predicted call, row and link total
and individual first observation height matches. On pulse, switching from
polling to heap reduces native calls from 69 to 61, queried rows from 106
to 64 and links from 2,829 to 2,383. FIFO does 57 calls and 2,193 links,
and delays six results. No schedules advance finality or permit execution.

## Design

Each process uses one isolated development SQLite owner. All four clients
run on the same active tip in sequence before any next block is made. The
order is a cyclic relabeling of 0, 1, 3, 2 by trial rotation plus height
minus one. At each height and within each clock and owner group, every
client occupies each position twice and each ordered pair of different
clients occurs twice in adjacent positions. The order balances positions
and immediate predecessors. It cannot remove shared process, temperature
or page-cache effects. No process was excluded.

* Poll starts with the sixth successor and retains unsuccessful rows for
  the next tip. It does not need future work or a work lookup.
* Heap tracks cumulative credit from the increments of the already
  validated blocks. After six successors an item enters a minimum heap.
  Ask immediately for all items whose thresholds have been met.
* FIFO uses the same available credit but stops at the first unmet
  threshold in inclusion order.
* Stats then heap additionally calls public Rust method Node::stats and
  uses its reported cumulative work, checking the height and tip before
  scheduling. It performs 70, 75 and 70 full reads on even, pulse and
  graded respectively, including early heights to learn each increment.
  The original [method](../../../trillionnium/crates/trnm-pon-node/src/store.rs)
  at line 7233 reads the active state and several counters. This is distinct
  from the narrower crate-private metadata API. No remote head lookup was
  timed.

The [observer](observer.rs) times each scheduling step including queue and
query construction, returned row checks, bookkeeping and optional stats.
Times are summed over 80 steps per client. Timers include the short
completed check at later heights. They exclude the common block creation,
finding and checking the required work, admission, activation, five owner
reopens, and the source of inclusion identities. The process CPU clock
also includes concurrent work in this process. Elapsed step intervals
exclude time waiting among clients. The calling threads have access to
the same verified local history. They do not see future blocks. A reader
that first needs to build or download such a history must charge that
cost separately. The four client totals are paired observations, not four
times as much useful service.

**Decision boundary.** For an extra prefix acquisition cost C over the
same interval, reusing the heap saves CPU only if C is smaller than the
polling CPU minus the heap CPU. The observed differences are recorded per
group as median_saved_ns. A new measurement must include the client's
actual acquisition method. No consistent saving was observed under
constant work. This is a local query optimization, not a measured gain
in chain TPS, economic security or model quality.

## Recheck and repeat

Run in the project root with Python 3.11 or newer.

```sh
set -eo pipefail
d=tests/experiments/confirmation_work_cost
python3 -B "$d/test_paired.py"
python3 -B "$d/verify.py" | cmp - "$d/summary.json"
```

The [checker](verify.py) first rechecks the earlier native trace. From
that trace it reconstructs every process's full list of tips. Each trial
entry supplies owner, clock, rotation, a digest of the tips and four rows
in the order above. A row is calls, queried bodies, checked links, full
stats calls, process CPU ns, elapsed ns and the observed heights in
inclusion order. The checker reconstructs the original Rust stdout from
these rows and verifies all [receipt](observations/receipts.json) digests.

To remeasure, use Linux, a short temporary path, Rust 1.95.0 and offline
Cargo dependencies. The runner uses the earlier observer build function
without editing production crates. The archived binaries linked the same
library digests as the earlier traces. A new build can have different
hashes. Do not compare fresh durations byte for byte.

```sh
w=$(mktemp -d)
python3 -B "$d/native.py" --out "$w/runs"
python3 -B "$d/verify.py" --observations "$w/runs" > "$w/measured.json"
```
