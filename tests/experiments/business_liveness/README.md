# From a queued transfer to an observed confirmation

**Conditional result.** In a four-group development fixture, a guarantee of
one large budget in every two heights puts the last inclusion by height 6.
Adding a smaller budget guaranteed at every height tightens the worst case
to **height 4**. A native run attains 4 and reaches the final transaction's
first positive confirmation at 10. One height in this run advances the chain
with zero transactions while six valid transfers are waiting.

The P0 [business liveness entry](../../../formal/pon-nakamoto-v1/joint_consensus_qualification.py#L162)
still has `derived_from_chain_growth = False` and `failure_bound = None`.
This experiment supplies a deterministic implication under explicit service
assumptions. It supplies no evidence for a production probability of those
assumptions holding. The verifier reads the original entry without modifying it.

## Measured histories

All cases use the **same eight** public development transfers in the same
order, 199 encoded bytes each, admitted before height 1. Number pairs are
record and raw-byte budgets at one call to the local pool. The last column
counts serialized packet bytes for one handoff from height 1 through the last
first confirmation, including empty successors. It omits transport framing,
receipt traffic, retries and fanout.

| Case | Group sizes | Per-height budget | Included counts through last inclusion | Last inclusion | Last first confirmation | Packet bytes |
|---|---|---|---|---:|---:|---:|
| single | eight singles | (4, 4096) | 4, 4 | 2 | 8 | 397,672 |
| count | 2, 3, 1, 2 | (4, 4096) | 2, 4, 2 | 3 | 9 | 447,180 |
| bytes | 2, 3, 1, 2 | (8, 597) | 2, 3, 3 | 3 | 9 | 447,180 |
| vary | 2, 3, 1, 2 | (4, 4096), (4, 398) alternating | 2, 0, 4, 2 | 4 | 10 | 496,688 |

At height 2 of **vary**, the next queued group needs 597 bytes. The later
199-byte group stays behind it. None of the 398 bytes of transaction budget
are used. A serialized empty packet is still 49,508 bytes in this fixture.
Using the same four-record limit, moving from singles to groups costs one
extra height here. Local grouping can be required by an application.
There is no recommendation to split dependent groups.

[observer.rs](observer.rs) ran eight histories, each case once per producer
backend (legacy and AuthenticatedV1), with the other backend observing.
Each uses two disposable stores, a direct in-memory packet handoff, default
Node features, the development profile, and a synthetic timestamp of
genesis plus ten seconds per height. The proof search budget is 4,096
attempts. These are 72 produced blocks over eight separate histories.
Identical cases give equal group identifiers, transaction identifiers, tips
and confirmation rows for both producer orders.

The driver uses the public [transfer constructor](../two_node_replay/replay.rs),
enables the native pool, submits complete bundles, checks Queued receipts,
requests the real batch and revalidates before making a block. It checks
each selected group identifier in order and verifies exact transaction bytes
against the packet. Both stores admit and activate each block. The observer
checks full active state equality and calls the real confirmation API on
**all transactions included so far at every tip**, including negative
observations. Both stores reopen and repeat the last comparison. Every
observation has finalization, execution authority and reorganization flags
false. The sample covers ordinary transfers below the first retarget.
It gives no measurements for model publication, economic service, network
timing, sustained throughput, or a live mining owner.

[observed.json](observed.json) contains the native process's standard output.
Each row has a height, budget, selected group count, wire size, tip and an
ordered observation vector. Its five integer fields are inclusion height,
depth, attained successor work, required work, and confirmation bit.
[receipt.json](receipt.json) records the actual observer, transfer source,
compiler, default-feature library digests and exit. The build reused the
seven exact artifacts recorded by [model_chain_replay](../model_chain_replay/observations/receipts.json)
in a separate temporary link. The branch reference for the source checks is
[09913009](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/09913009b5d02380a0118c324d56fd2728c6f3ee).
Artifact identity is checked by content. The fixture did not build a new Node library.

## The native boundary

- [store/mempool.rs](../../../trillionnium/crates/trnm-pon-node/src/store/mempool.rs)
  lines 25–47, 618–625, 817–834, 1023–1043 and 1387–1517 define bounded
  local retention, ordered groups and members, current-parent reconciliation,
  complete queued prefix selection and validation. The opt-in pool excludes
  the growth profile. The two packing dimensions exclude wire framing and
  other block limits. Preview admissions alone do not establish inclusion.
  The group is local policy and has no independent consensus guarantee.
- [mining.rs](../../../trillionnium/crates/trnm-pon-node/src/mining.rs)
  lines 732–739 and 944–963 use the controlled pool APIs and revalidate after
  search. The experiment explicitly drives public Node calls on a stable
  parent. Alternating call budgets are experimental inputs. This is no claim
  that the continuous miner changes its configuration by height or always
  completes a search. The theorem counts only successful retained service.
- [store.rs](../../../trillionnium/crates/trnm-pon-node/src/store.rs)
  lines 6912–7054 restrict batches to 1–256 distinct pairs, reconstruct
  memberships, check history, cumulative work and clock eligibility, and
  require both depth and successor work. [pon_executor.rs](../../../trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs)
  line 1700 checks inclusive expiry. [Development limits](../../../config/pon/devnet-v1.json)
  set depth and work multiplier to six. The supported settings, amount
  checks, signatures, sequence, execution and consensus logic are unchanged.

## 1. Inclusion after pool admission

Fix a retained active path starting at height $h_0$. Let an eligible,
ordered prefix through the target contain $n>0$ complete groups with
positive integer demands $g_i=(r_i,b_i)$. For a prefix already served
through $k$, let $F_C(k)$ be the largest endpoint $j$ for which the
componentwise sum from $k+1$ to $j$ fits budget $C$. The empty extension
is allowed. The following premises are needed.

1. No additional group moves ahead, the remaining order is stable, and
   every waiting group stays queued and valid. No earlier status transition
   changes the prefix. Earlier groups already applied on this path leave the
   rest feasible including nonce, balances, expiry and state limits.
2. A service opportunity yields a retained active block with at least the
   entire maximal prefix fitting the promised capacity. The producer has
   the group data, successfully binds a current parent and completes all
   validation and production. All other block resources suffice. Other
   heights can leave the prefix unchanged. Progress is monotone.
3. The guarantees below extend through the necessary windows even when
   the transaction completes partway through the last window. A zero
   service floor models no obligation at a height. It is never passed as
   a batch limit to the native API.

The maximal endpoint is nondecreasing in each component of $C$ and in $k$.
Dropping earlier groups only frees capacity, and once $k$ is beyond the
previous endpoint the result is immediate. Induction then shows that greedy
prefix packing dominates every ordered schedule that can voluntarily take
less under the same capacities. It also lets us replace actual larger
capacities by their lower bounds. This argument would not cover reordering,
changing group composition or different future eligibility.

Let $C_1$ be a high floor guaranteed at least $q$ times in every sliding
window of $J$ heights, $1\le q\le J$. Iterate $F_{C_1}$ from zero
to completion in $L$ steps. If some group cannot fit, the floor gives
no finite bound. Otherwise write $L-1=a q+r$, $0\le r<q$. A bound
using just the high floors is

$$
 H_1=aJ+(J-q)+r+1 .
$$

Every full window contributes at least $q$ opportunities. In the next
one at most $J-q$ heights may lack one. Repeating $J-q$ idle heights
then $q$ high ones attains this bound when no other service is required.

Now suppose every height also guarantees $C_0\le C_1$. Keep one integer
for each suffix of $J-1$ floor bits, the **least completed prefix** of
any unfinished path with that suffix. Start with all ones and prefix zero.
Appending a bit is legal when the new length-$J$ window has at least $q$
ones. Apply $F_{C_0}$ or $F_{C_1}$, drop completed paths and take the
minimum by new suffix. The first height at which no unfinished paths remain
is $H$. The initial ones enforce exactly that a short prefix can extend
to a valid first window. Every retained path can continue with all ones.
Future choices depend only on the suffix. Monotonicity in the prefix means
the least progress representative suffices for every continuation.
Thus $H\le H_1$ is exact for this two-floor abstraction whenever the
promised capacities themselves can be used. Joint protocol constraints
can rule out some histories, so tightness need not carry over to a network.

This finite implementation supports $J\le12$. Its state count is at most
$2^{J-1}$ and it stops by $H_1$. With $q=0$ only the low floor applies.
If that cannot serve the head it gives no finite guarantee. In **vary**,
$J=2,q=1,C_0=(4,398), C_1=(4,4096)$ gives $L=3,H_1=6,H=4$.
The native run is a witness for the latter value. A sufficient expiry
condition is $h_0+H\le\min_i\mathrm{expiry}_i$. Earlier actual inclusion
can permit a shorter expiry. No condition on expiry guarantees remaining
account or application eligibility.

## 2. Work and depth after inclusion

Assume positive integer successor credits in $[m,U]$, every successive
window of $J_w$ successors has at least $Q$ credit, and
$J_w m\le Q\le J_w U$. For $d=aJ_w+r$, $0\le r<J_w$, the exact
credit floor in this abstract process is

$$
 A(d)=aQ+\max(rm, Q-(J_w-r)U).
$$

Sum disjoint full windows. The next $r$ terms have their own floor, and
the remaining terms can contribute at most $(J_w-r)U$. This step assumes
extension through that last window. A repeating period with every term
initially $m$, then allocating $Q-J_wm$ extra units from its end backwards
up to $U$, attains the formula for all prefix lengths. Every sliding
window has sum $Q$.

With inclusion credit at most $W$, depth requirement $K$, and multiplier
$M$, take the first $d\ge K$ with $A(d)\ge MW$. The positive floor
gives a finite search ceiling $\max(K,\lceil MW/m\rceil)$.
The retained branch reaches both conditions by relative height $N=H+d$.
This argument uses the credit of successors only. The fixture checks
$m=U=W=2$, $K=M=6$ directly against all observed work deltas and
thresholds through its cutoff. An illustrative independent arithmetic case
with $m=2,U=W=4,J_w=3,Q=8$ gives $d=9$ versus 12 using only $m$.
No claim is made that the latter sequence is generated by a particular
retarget rule. A native application requires a bound on actual eligible
work, representable arithmetic and the correct active ancestry.

## 3. A finite time bound under explicit service curves

Measure times from pool admission. Assume the complete retained block
at relative height $i$ is released by $t_i\le T+iS$ in order.
There is a single initially empty FIFO transmit stage with service at most
$X$ per packet. Additional path delay is at most $P$, clock eligibility
is reached within $E$ of release, and an initially empty ordered receiver
validates and activates each packet in at most $Y$. These bounds include
all dependencies and resource contention relevant to their stages.
After eligibility, a successful observation including scheduling and all
ancestry work takes at most $O$ more. Membership, current clocks and
retention still have to hold throughout. This model permits transmission
and activation to overlap across different blocks.

Let $x_i,z_i$ be completion times for transmission and activation.
From zero initial queues,

$$
 x_i\le\max(x_{i-1},t_i)+X,\qquad
 z_i\le\max(z_{i-1},x_i+P,t_i+E)+Y .
$$

The first recurrence gives $x_i\le T+S+X+(i-1)\max(S,X)$.
Unroll the second. For the byte path the largest term is the maximum over
$1\le j\le N$ of $x_j+P+(N-j+1)Y$. For the clock path replace
$x_j+P$ by $t_j+E$. Each is affine in $j$ after substitution and has
a maximum at an endpoint. The resulting upper bound to one successful
observation is

$$
 T+S+Y+O+
 \max\{X+P+(N-1)\max(S,X,Y),\ E+(N-1)\max(S,Y)\}.
$$

Equality is possible for releases on their upper bounds and maximal
stage durations. This is a finite-horizon result with a production
**upper** time curve. The complementary [delivery experiment](../delivery_service_bound/README.md)
uses a lower interarrival envelope for uniform delay estimates.
A ten-second target or synthetic clock gives neither service guarantee.
[Confirmation scheduling](../confirmation_schedule/README.md) concerns
when to request already eligible observations. Neither a polling interval
nor the sample's direct calls calibrate $O$ in production.

## Verification

From the repository root, use Python 3.11 or newer with the standard library.

~~~sh
bash scripts/project-preflight.sh
python3 -B tests/experiments/business_liveness/test_bounds.py
python3 -B tests/experiments/business_liveness/verify.py
~~~

[enumerate_small.py](enumerate_small.py) makes the following independent
finite comparisons. [summary.json](summary.json) records the counts.

- 25,272 endpoints compare greedy progress with every feasible shorter
  prefix choice, including deferral, on three changing two-resource budgets.
  Demands use abstract integer units.
- 936 two-floor cases cover 39,264 complete legal binary histories for one
  to three groups and windows of one to three heights. The smaller floor
  tightens 189 bounds. The high-only bound is attained for every zero-low case.
- 9,184 admissible six-term work vectors, counted under their respective
  constraints, check 378 minima and 1,458 threshold cases. The threshold
  sweep uses synthetic integer amounts and does not change any Node rule.
- 463,739 combinations of service and release vectors cover 96 receiver
  cases, including simultaneous releases and clock waits. The checker uses
  the recurrences directly.

To run the optional fresh native comparison on Linux with Rust 1.95.0
and cached locked dependencies, use the command below. The shared build
helper builds the unchanged default-feature library in a fresh isolated
temporary target. Passing an optional directory via `--cached-deps`
instead selects exactly the original artifacts read-only by digest. Both
paths compare all decoded output with the retained sample.

~~~sh
RUSTUP_TOOLCHAIN=1.95.0 python3 -B tests/experiments/business_liveness/native.py
~~~

A second isolated link using the cached selection function reproduced the
same binary digest, process receipt and byte-for-byte standard output.
Only the first set of eight histories is counted. The Python verifier independently
recalculates group packing, confirmation rows, byte counts and bounds.
It cannot establish the provenance of a process by itself. A fresh library
build is optional and was not measured here.

## Remaining evidence for P0

A network claim still needs evidence for admission access, propagation to
producers, actual successful service opportunities per window, continuing
eligibility and stable retention, a wall-clock production envelope,
validated delivery, actual work floors across retargets, and successful
observation under load. These premises may be dependent. Even if individual
failure bounds become available they must cover the same population, horizon
and adaptive selection of the target. A union bound for those events would
need no independence. None of those probabilities is supplied by the eight
histories, the finite domain or the conditional proof.
