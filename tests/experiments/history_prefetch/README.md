# Bounded reads before ordered native verification

**Measured result.** Once a complete development history was already stored,
a two-block window gave paired median speed ratios of **1.031 and 1.037**
for 64 and 256 transfers per populated block. A four-block window gave
**1.016 and 1.024**. Every comparison had at least one slower repetition.
The serial receiver occupied over 98% of median elapsed time. The larger
window increased waiting, reserved bytes and work discarded at a stop.
These measurements do not justify a general four-block default.

## What changed

[architecture_delivery_compare.rs](../../../trillionnium/crates/trnm-pon-node/tests/architecture_delivery_compare.rs)
and its [formal checker](../../../formal/pon-nakamoto-v1/experiments/architecture_compare.py)
compare dissemination of serial batches, concurrent batches and signed
references. [Two-process replay](../two_process_pipeline/README.md) overlaps
new production and receiver work. Its [timing analysis](../pipeline_latency/README.md)
uses producer-observed timestamps. The present question concerns catch-up
from **already completed history**. A source reads whole packets while one
receiver performs the unchanged ordered work. No concurrent validation,
new fork choice or new consensus mechanism is assumed.

The [standalone observer](observer.rs) uses the default development Node
and two isolated SQLite stores. Source history is produced once per size
and closed before trials. A separate thread reopens it and calls
[Node.packet](../../../trillionnium/crates/trnm-pon-node/src/store.rs#L3693),
including storage decode, identity and header checks, then encodes the
packet. The consumer always decodes again and calls native admission,
observed activation and [confirmation](../../../trillionnium/crates/trnm-pon-node/src/store.rs#L6912)
in order. The only connection is a bounded in-process memory channel.
There are no sockets, public requests or host qualification changes.
No rejected public receiver is substituted or certified by this test.
The source reference is [870f3df0](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/870f3df006fa97167d82d6674020879355d81251).

Every trial starts with a fresh recipient, known block IDs, ten populated
blocks and six empty successors. IDs and lengths match the earlier
[two-node replay](../two_node_replay/observations/run-1.csv) for every height.
The observer requests the transactions of height $h-6$ at each $h$ from
7 through 16. It checks unique membership, the actual tip, depth 6,
attained and required work 12, positive confirmation and absence of
reorganization, execution authority and finality. After recipient reopen,
active tip, generation and full state must equal the original source.
The development clock advances ten seconds per height in all treatments.

A permit is required **before** reading a packet. It returns after receiver
activation and all checks required at that height. Width 1 completely
serializes the stages. Widths 2 and 4 permit reading future bodies, with
one source and one state owner throughout. The six rounds contain every
permutation of the three widths once. Both sizes use this design, giving
36 uninterrupted runs. Elapsed time starts after both databases open and
ends on the last confirmed observation before releasing the final permit.
It excludes original production, connection setup, reopening and final
state comparison. There is no claim of cold system caches or isolated CPUs.

## Observed elapsed time, queue and cost

Times below are milliseconds. Each row summarizes six runs. Ratios are
medians of serial time divided by the paired treatment time within each round.
Waiting is the median of each run's median from completed encoding to
receipt by the consumer. It includes handoff scheduling. Reserved bytes are
the largest total encoded lengths charged from source start through receiver
completion. They exclude SQLite state, decoding, allocations and metadata.

| Batch | Width | Median elapsed | Paired ratio | Faster | Waiting | Peak reserved bytes |
|---:|---:|---:|---:|---:|---:|---:|
|64|1|133.820|1|baseline|0.007|62,372|
|64|2|129.866|1.031|4/6|7.612|124,744|
|64|4|129.867|1.016|4/6|23.583|249,488|
|256|1|263.293|1|baseline|0.010|100,964|
|256|2|252.738|1.037|5/6|17.205|201,928|
|256|4|255.387|1.024|4/6|51.677|403,856|

Each complete history contains 640 or 2,560 confirmed transfers and
920,768 or 1,306,688 bytes. Median serial source read plus encode time
was 1.840 or 4.023 ms. Recipient admission alone took 92.843 or 196.971 ms,
activation 29.902 or 36.472 ms, and tracking plus checks 8.712 or 24.338 ms.
The paired ratios vary with service times. Holding those serial service
samples fixed and eliminating transport delay in the model below gives
only 1.0135 or 1.0151 at width 4. The observed differences cannot be
attributed entirely to overlap. The rates in [summary.json](summary.json)
divide confirmed counts by accelerated replay time. They cannot estimate
live production TPS, sustained network capacity or model improvement.

## Explicit interruption

Six additional runs stop credit issuance at height 7, complete already
issued reads and discard their encoded bodies. Recipient state is reopened
and compared with the source checkpoint. A new channel refetches from 8
through 16. The caller keeps prior transaction identifiers in memory.
Both final counts and reopened state still match. This tests an orderly
cut with a retained prefix. It does not demonstrate crash recovery or
branch replacement.

| Batch | Extra bytes at width 2 | Extra bytes at width 4 | Source work discarded at width 4 |
|---:|---:|---:|---:|
|64|62,372|187,116|0.553 ms|
|256|100,964|302,892|1.359 ms|

All these extra encodes actually finished by the cutoff. Width 1 wasted
none. If only the current grant can still complete and no further permits
are issued, an ordered stop leaves at most $w-1$ later packets charged,
or $(w-1)B$ bytes with a hard encoded size ceiling $B$. CPU and other
memory costs need separate bounds. There is one interruption per
configuration. Segment times exclude reopening and must not be added as
an end-to-end recovery estimate.

## Hypothetical transport sensitivity

[schedule.py](schedule.py) separately takes **only width-1** service
intervals from each round, freezing source read plus encode $s_i$ and
recipient decode through checks $r_i$. A single FIFO link serializes
payload in $x_i$ nanoseconds, rounding up from bits and an assumed rate.
Each direction takes an additional fixed $p$ nanoseconds. A zero-byte
credit returns after receiver completion. There is no acknowledgement
serialization, loss, session setup, contention or scheduling overhead
in this model. Source and receiver have independent resources.

Let $S_i,X_i,R_i$ denote the ends of reading, serialization and checking.
All initial times are zero. Omit the credit term for $i\le w$.

$$
S_i=\max(S_{i-1},R_{i-w}+p)+s_i,\quad
X_i=\max(S_i,X_{i-1})+x_i,\quad
R_i=\max(X_i+p,R_{i-1})+r_i.
$$

For identical services let $M=\max(s,x,r)$ and $Z=s+x+r+2p$.
The exact last observation at height $N$ is

$$
R_N=s+x+r+p+(N-1)M+
\left\lfloor\frac{N-1}{w}\right\rfloor\max(0,Z-wM).
$$

In the precedence graph each ordinary same-stage edge advances one
index and costs at most $M$. Each return from a receiver to the next
eligible source advances $w$ indices and adds a complete cycle $Z$
including the next trip through all stages. With $k$ such returns,
the other $N-1-kw$ steps can all be taken on the slowest stage, so
the upper bound is attained. Maximizing over $k$ gives the formula.
For positive $M$, widths at least $\lceil Z/M\rceil$ eliminate the
credit penalty in this homogeneous model. That threshold changes with
the bottleneck. Real traces use the recurrence directly.

The table gives paired median model ratios at width 4 versus 1. The
last two columns give the least count or byte allowance reaching 99%
of the corresponding 16-packet model rate on the **256-transfer** history.
Ranges span six service traces. There was no external network trial.

| Assumed payload link | One-way delay | 64 ratio | 256 ratio | Count at 256 | Bytes at 256 |
|---|---:|---:|---:|---:|---:|
|No link cost|0 ms|1.0135|1.0151|2|201,928|
|1 Mbps|20 ms|1.0978|1.0812|2|201,928|
|10 Mbps|20 ms|1.9435|1.7912|3|201,928|
|100 Mbps|20 ms|3.7366|3.2794|5–7|403,856|
|100 Mbps|100 ms|4.2313|4.1089|16|1,108,656–1,306,688|

At 1 Mbps the larger history needs 10.45 seconds just to serialize.
At 100 Mbps this falls to 0.105 seconds and credit return can dominate
at small widths. A finite ratio above four can arise because the end
point is the last receiver observation and omits its final return trip.
These are conditional completion ratios with no capacity calibration.

The byte version reserves known encoded lengths through credit return.
For packet $i$ it finds the longest contiguous suffix ending at $i$
that fits the budget. All earlier packets must already have returned
their credits because release order is FIFO. Replace $i-w$ by the last
excluded index in the recurrence. Starting later cannot improve any
subsequent endpoint. The schedule changes only at sums of contiguous
lengths, so trying those sums yields an exact smallest whole-byte budget
for the stated finite goal. Shorter empty successors allow more packets
in the same byte pool. An online receiver would need trustworthy size
bounds before granting memory, plus separate headroom for decoded state.
The byte policy itself is simulated. The measured observer uses counts.

## Replay and verification

The two [64](trace-64.json) and [256](trace-256.json) files are consecutive
standard output lines. [receipt.json](receipt.json) records their combined
digest, compiler, observer, transfer fixture and the seven original
default-feature library digests. Each trial records round, width, stage
trace and confirmed count. Nanosecond timestamps in each row mark source
start, packet read, completed encode, receipt, decode, admission, activation
and final checks. Discards have just the first three marks. Each resumed
segment restarts the timer.

From the repository root with Python 3.11 or newer, run

~~~sh
bash scripts/project-preflight.sh
python3 -B tests/experiments/history_prefetch/test_schedule.py
python3 -B tests/experiments/history_prefetch/verify.py
~~~

The tests compare 11,520 constant cases with the formula and 24,576
variable cases with an independent integer-clock dispatch simulation.
The verifier checks trace order, permits, reference identities and packet
lengths, completion counts, stage overlap and all reported aggregates.

Optional native replay on Linux with locked dependencies cached uses a
temporary target. The measured run instead linked exact prebuilt libraries
in isolation using the same helper as [business_liveness](../business_liveness/native.py).
The optional `--cached-deps` path requires those exact digests.

~~~sh
RUSTUP_TOOLCHAIN=1.95.0 python3 -B tests/experiments/history_prefetch/replay.py
~~~

No production host gate, chain-growth qualification or P0 decision changes.
