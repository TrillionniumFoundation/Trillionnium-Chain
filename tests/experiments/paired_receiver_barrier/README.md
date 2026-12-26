# Verify each completed block on two independent stores

**Result.** When a caller needs both Legacy and AuthenticatedV1 to replay
the same already produced block and compare results before taking the
next one, it can dispatch to both independent local owners at once. All
16 matched pairs took less measured wall time this way. The median paired
serial-to-concurrent time ratio was **1.807**. Each run counted 2,560
confirmed transfers exactly once. Neither ledger skipped work.

This result concerns a local dual-store verification job. It cannot
accelerate a single owner's commits or establish a network throughput
gain. The supplied driver changes caller scheduling only. It uses the
original default-feature Node library and fixed development profile.

## Matched service

The [two-store model replay](../model_chain_replay/observer.rs) compares
two active states in one driver. [History prefetch](../history_prefetch/README.md)
overlaps reading a later packet with one recipient's ordered service.
Here **no future packet is dispatched** until both owners finish the
current height. The workload is the known 256-transfer development history,
with ordinary transfers and no model release. This isolates the scheduling
of duplicate verification that is already required by the comparison job.
The reference revision is [b98bbed6](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/b98bbed6efab39c99f9b512e1c8289cda5e5a771).

[observer.rs](observer.rs) first produces a complete archive, full active
state, tip, generation and native answers at each height. All 16 block IDs
and packet lengths match the earlier history. Ten populated blocks and
six empty successors occupy 1,306,688 encoded bytes. The source is closed
before timed trials. Each arm gets two fresh directories and two owner
threads, one worker per owner. Both receive the same immutable encoded
bytes. Neither sees the other owner's decoded packet, work result, state
cache, SQL connection or confirmation verdict.

At each height, each owner independently does the following.

1. Decode and [admit](../../../trillionnium/crates/trnm-pon-node/src/store.rs#L4473)
   the full packet, verifying the expected block ID.
2. [Activate](../../../trillionnium/crates/trnm-pon-node/src/store.rs#L6858)
   under the fixed development clock of genesis plus ten seconds per height.
3. At heights 7 through 16 issue the same single
   [confirmation batch](../../../trillionnium/crates/trnm-pon-node/src/store.rs#L6903)
   of 256 pairs for the block six heights earlier. Check the complete
   serialized answer against the reference. Individually check membership,
   tip, height, observed time, depth six, work delta and threshold 12,
   uniqueness and positive confirmation. Every observed finality, execution
   authority and reorganization flag remains false.
4. Compare the entire [active state](../../../trillionnium/crates/trnm-pon-node/src/store.rs#L3609),
   tip and generation against the same reference before acknowledging.

The serial arm dispatches the second job only after receiving the first
answer. The concurrent arm dispatches both before waiting for either
answer. Both arms wait for both successes before processing a later height.
At heights 7 and 16, both owners also close and reopen and repeat the
active-state and full confirmation comparison. Original AuthenticatedV1
diagnostics counted seven then nine admission commits and seven then nine
activation commits in each run. No SQL timing changes were applied to
Legacy. All recovery checks finished before further dispatch.

## Measurements

The 32 runs cover eight rounds, with each of the four treatments appearing
in each execution position twice. Rows below give the sum of the 16 timed
height intervals per run, then the median of eight runs. First indicates
which owner got the first command. CPU covers the process, including both
threads. The timed path includes waiting for both checks and source-byte
comparisons, excluding initial production, owner startup, ordered restart
checks and teardown. Sleeping or waiting in storage counts toward wall time.
There are no external sockets, public receiver calls or host policy changes.

| First | Schedule | Wall ms | Process CPU ms | Overlap ms | To first confirmation ms | Confirmed per wall second |
|---|---|---:|---:|---:|---:|---:|
|Legacy|Serial|771.56|700.54|0|352.75|3,318|
|Legacy|Concurrent|470.71|709.38|356.66|223.72|5,439|
|AuthenticatedV1|Serial|909.89|815.81|0|405.13|2,814|
|AuthenticatedV1|Concurrent|466.16|679.49|315.16|210.79|5,569|

The paired ratios have medians of 1.748 and 1.985 respectively. In each
of the 16 pairs the concurrent run reached the first confirmation sooner
and had a smaller worst height interval. Process CPU rose in four pairs.
The median paired concurrent-to-serial CPU ratio was 0.907. There was no
CPU isolation. The last column is a replay rate with a fixed, completed
history and synthetic block times. It does not represent sustained TPS.
The two dispatch orders in each round share a host and workload. These
observations provide no population confidence interval.

## Distinguishing overlap from changes in service time

For a height let $a,b$ be the observed service intervals' lengths,
$o$ the size of their intersection, and $d$ time in the dispatch interval
outside both. Elapsed time is $a+b-o+d$. Consequently the change in
total wall time is exactly the observed concurrent overlap plus the
serial minus concurrent sum of service durations plus the difference
in outside time. [verify.py](verify.py) checks this equality for every pair.

| Component across the 16 pairs | Seconds |
|---|---:|
| Concurrent intersection | 7.24635 |
| Change in sum of owner service times | 1.28683 |
| Change in time outside both intervals | 0.01723 |
| Total reduction | 8.55041 |

The intersection accounts arithmetically for 84.75% of the reduction.
That is an accounting identity, with no attribution to a specific CPU
or disk cause. It includes simultaneous waiting. The two owner service
times can change when dispatch changes.

If the per-height durations were frozen, starting together with zero
overhead would cost $\max(a,b)$ per height. Any same-height two-owner
barrier has at least this cost. The best ratio from overlapping those
fixed durations is therefore

$$
\frac{\sum_i(a_i+b_i)}{\sum_i\max(a_i,b_i)}\le 2.
$$

For the serial traces the median frozen-duration ratios are 1.601 and
1.664. Six observed paired ratios exceed two, including a maximum of
3.100. Those runs necessarily include other duration changes. They
cannot be reported as an intrinsic parallel speedup. The greater of the
two service times still limits progress at every height. AuthenticatedV1
was the longer owner at a median of 15 or 16 of 16 concurrent heights,
depending on dispatch order.

## Applicability and recovery limits

This is useful only if both independent stores already have to verify
the same completed packet. The two calls must be independently authorized
and resources reserved for both. The driver permits at most one height
in service per owner. Replaying a single job twice solely for speed would
add work. Neither store borrows the other's validation or active state.
There is no atomic commit across the pair. Visibility to an outside reader
of an individual store can differ during processing. Use this schedule
only where the caller exposes the result after both checks. A failed
owner must prevent the caller from reporting joint success. Recovery of
a partially completed pair or a power loss was not tested. The measured
reopens are orderly and successful.

## Reproduce

[receipt.json](receipt.json) binds the compiler, caller and helper digests,
eight read-only dependency artifacts and four standard output lines.
The trace files are ordered from 1 to 4. Each trial has an arm, 16 rows,
two AuthenticatedV1 commit snapshots expressed as deltas and a confirmed
count. A row holds dispatch wall time, process CPU and two timestamp
vectors for Legacy then AuthenticatedV1. Each vector records start,
decode, admission, activation, confirmation checks and state comparison,
relative to that height's dispatch start. All times are nanoseconds.

From the repository root with Python 3.11 or newer, run

~~~sh
bash scripts/project-preflight.sh
python3 -B tests/experiments/paired_receiver_barrier/test_pairs.py
python3 -B tests/experiments/paired_receiver_barrier/verify.py
~~~

The optional native Linux run accepts the original read-only dependency
directory by digest via `--cached-deps`. The recorded run used those
cached libraries. A fresh build with offline locked dependencies uses
a separate temporary target. An optional new file via `--out` receives
the four fresh timing records. Timings will vary.

~~~sh
RUSTUP_TOOLCHAIN=1.95.0 python3 -B tests/experiments/paired_receiver_barrier/receiver_replay.py
~~~

No production acceptance or consensus rule is changed.
