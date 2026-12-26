# How often should a client ask for transaction confirmations?

On a fixed 64-block example with 240 transfers, a client can use **16 calls and
640 ancestor checks** if it allows three more blocks after eligibility. Querying
at every eligibility height takes **64 calls and 2,464 ancestor checks**. Both
plans submit each transaction exactly once. At 256 transactions per block, the
same three-block allowance saves zero calls because the request limit binds.

These are deterministic counts in a model. They do not measure native execution,
CPU time, memory, network throughput, real block spacing or production safety.

## Reproduce

From the project root, using Python 3.11 or later and only its standard library,
run the following commands.

```sh
d=tests/experiments/confirmation_schedule
python3 -B "$d/schedule.py" | cmp - "$d/record.json"
python3 -B "$d/test_schedule.py"
```

[The program](schedule.py) checks the complete file digests in
[the record](record.json) for the following public development inputs.

- [Development settings](../../../config/pon/devnet-v1.json) specify depth six,
  a work multiplier of six, ten seconds of target spacing and a 16-block
  retarget interval. Production activation is disabled.
- [Node confirmations](../../../trillionnium/crates/trnm-pon-node/src/store.rs)
  at lines 6921, 6964 and 7011–7054 limit one batch to 1–256 distinct pairs,
  walk to genesis and require both depth and additional work. A successful
  observation has a particular tip, generation and time. It grants neither
  deterministic finality nor execution authority.
- [Growth confirmations](../../../trillionnium/crates/trnm-pon-node/src/store/growth/confirmation.rs)
  at lines 128–175 and 204–224 also revisit the retained transition per distinct
  included body. Scanning the same number of links can have different CPU costs.

## What becomes eligible

Fix a locally verified branch and write A(h) for cumulative required work at
height h. For an included transaction at t, the earliest eligible height r is
the first h with h ≥ t + 6 and A(h) − A(t) ≥ 6 times (A(t) − A(t−1)).
If no such h has been observed, eligibility remains unknown. A change in work per
block can make six successors insufficient. The examples assume equal work at
every height so r = t + 6 and one release height corresponds to one body.

A client asks at q between r and r + W, inclusive. W is the allowed extra wait
in blocks. Each request contains at most C distinct transaction and block pairs.
The example uses C = 256 from the request check, independently of the block
transaction cap. Every call at q scans q ancestor links. Body checks count
distinct included blocks per call and are summed across calls.

Assume the branch stays selected, observations for the chosen tip are successful,
the local clock accepts the entire history, and the client can identify releases.
The client only chooses when to ask. All native validation, including the work
condition, is still required. If the branch changes or a call is deferred, the
client needs a new observation. This schedule gives no promise about detecting
a branch change before its next call. It does not authorize reuse of an earlier
observation as a current result.

## Unrestricted service at each height

First allow as many successful calls per height as needed. This is a capacity
assumption. A separate model below makes the available calls explicit.

**Closed form.** Suppose n consecutive populated blocks start at height one
and any W + 1 adjacent releases fit one call. Put g = W + 1 and m = ceil(n/g).
The minimum number of calls is m. An optimal schedule, listed in reverse, uses
heights n + 6 − jg for j from 0 to m−1. The minimum link count is

```text
m(n + 6) − g m(m − 1)/2
```

One call covers at most g consecutive releases. The last eligible height needs
a call at or after n + 6. The last j calls can cover at most jg releases, so
the preceding call cannot be earlier than n + 6 − jg. Extra calls have positive
cost. The listed schedule meets all lower bounds simultaneously.

**General capacity.** Sort transactions by eligibility. The offline plan packs
from the end. Each batch ends at the latest remaining release and takes up to C
of the latest remaining transactions within W heights of it. This minimizes the
link sum and the number of calls, even with gaps or split bodies.

To see this, two crossed assignments can exchange service times because their
release and deadline orders agree. Repeat until groups follow release order.
The last batch can move to the last release. Filling it with the largest feasible
suffix only removes items from earlier batches, whose service remains feasible.
Discard empty batches. Repeating on the remaining prefix yields the offline
plan without increasing either count. Equal link sums can have different body
costs. With release counts [2, 1], W = 1 and C = 2, backward packing checks three
bodies across two calls. Keeping each body together checks two for the same 15
links. The model makes no CPU optimality claim.

**Online plan.** Admit releases before dispatch at each height. Send the oldest
C items whenever the queue fills. Otherwise send the pending items when the
oldest reaches its deadline. This needs no forecast. If L is the minimum link
sum and m is the minimum call count, the online plan makes m calls and uses
between L and L + mW links.

In an ordered optimal schedule, the first group can contain at most the first
C items released through the oldest deadline. The online rule takes this
largest prefix. Sending it at the chosen time adds at most W links to the first
call. Removing these items from later calls preserves their feasibility. Repeat
on the remaining suffix. The transformation uses no additional calls and adds
at most W per group, proving both claims.

## Fixed service capacity

With limited service, waiting for the oldest deadline may miss available slots.
Suppose a(s) unit requests become eligible at s and b(h) batches of C items can
complete at h. Service includes the W heights after the last release. Items
can be split across batches and have the same relative deadline W. For every
interval u through v of release heights, the exact feasibility test is

```text
sum a(s) over u..v  ≤  C times sum b(h) over u..v+W
```

Necessity follows from the available service window. For sufficiency, always
use capacity on the earliest deadlines first. If a deadline at v + W is missed,
trace back to the last height with zero backlog among jobs released through v.
Start at the next height u, or at the first release if the backlog never cleared.
Every service slot from u through v + W was used on those jobs and at least one
remained. That contradicts the corresponding interval inequality.

For constant capacity the minimum batches per height are the maximum over
intervals of ceil(sum a(s) / (C times (v − u + 1 + W))). At C = 256, a one-time
burst of 1,024 eligible requests fits one call per height when W = 3. Four
consecutive releases of 512 each still require two calls per height as the
smallest constant provision. These are hypothetical eligibility counts, not
transactions in a single block. A deployment needs an independently justified
lower bound for b(h) including other work, clock eligibility and service time.
No such bound is established here.

## Results and checks

The mixed example repeats 1, 2, 4, 8 transactions per populated block sixteen
times, then allows enough heights for every deadline. Each row covers the same
240 items and 64 distinct bodies. The mean and nearest-rank p95 measure time
from inclusion at exactly ten logical seconds per block. They exclude any
pre-inclusion delay and service time. The larger W = 3 window happens to align
with the repeating high-volume blocks, so its mean is lower than for W = 2.

| W | Calls | Offline links | Online links | Online mean, logical s | Online p95, logical s |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 64 | 2,464 | 2,464 | 60.000 | 60 |
| 1 | 32 | 1,248 | 1,248 | 63.333 | 70 |
| 2 | 22 | 847 | 891 | 70.208 | 80 |
| 3 | 16 | 640 | 640 | 67.333 | 90 |

Holding W = 3 and the number of populated blocks at 64, both plans give the
following counts for uniform traffic.

| Items per block | Calls | Link checks | Total body checks |
| ---: | ---: | ---: | ---: |
| 64 | 16 | 640 | 64 |
| 96 | 24 | 952 | 80 |
| 128 | 32 | 1,248 | 64 |
| 192 | 48 | 1,872 | 96 |
| 256 | 64 | 2,464 | 64 |

[Tests](test_schedule.py) recompute all three finite comparisons.

- For n = 1..14 and W = 0..3, 65,532 candidate height sets end at the last
  release. Of these 19,983 are feasible. Each of the 56 cases has a unique
  minimum link sum achieved by the closed-form schedule.
- For four heights, 0..2 arrivals at each, nonempty total, W = 0..3 and C = 1..4,
  an independent set-partition search checks 1,280 cases. The online plan matches
  minimum links in 816 and reaches the additive bound with positive W in 195.
  Backward packing uses more body checks than a tie-breaking optimum in 134.
- For three release heights, 0..2 arrivals at each, nonempty total, W = 0..3,
  C = 1..2 and 0..2 available calls per service height, the interval test,
  earliest-deadline simulation and direct assignment agree on 56,160 cases.
  Exactly 49,035 are feasible and 7,125 are infeasible.
